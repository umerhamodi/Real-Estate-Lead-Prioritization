import csv
import io
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

from app import Handler

class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def fetch(self, path):
        with urlopen(self.base + path, timeout=10) as response:
            return response.read(), response.headers

    def test_home_and_assets(self):
        body, headers = self.fetch("/")
        self.assertIn(b"Lead Prioritization Studio", body)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"/api/dashboard", self.fetch("/dashboard.js")[0])
        self.assertIn(b".metric-grid", self.fetch("/style.css")[0])

    def test_default_and_manual_policy(self):
        optimized = json.loads(self.fetch("/api/dashboard")[0])
        self.assertEqual(optimized["mode"], "PSO")
        self.assertEqual(optimized["test_records"], 300)
        self.assertEqual(optimized["selected"], optimized["optimized"])
        self.assertEqual(optimized["selected"]["reviewed"], 75)
        manual = json.loads(self.fetch("/api/dashboard?budget=5&threshold=0")[0])
        self.assertEqual(manual["mode"], "Manual")
        self.assertEqual(manual["selected"]["reviewed"], 15)

    def test_csv_matches_selected_policy_and_excludes_labels(self):
        query = "?budget=10&threshold=0"
        data = json.loads(self.fetch("/api/dashboard" + query)[0])
        raw, headers = self.fetch("/api/queue.csv" + query)
        reader = csv.DictReader(io.StringIO(raw.decode()))
        rows = list(reader)
        self.assertEqual(len(rows), data["selected"]["reviewed"])
        self.assertEqual(reader.fieldnames, ["lead_id", "model_score", "action"])
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertTrue(all(row["action"] == "review_manually" for row in rows))

    def test_rejects_invalid_params_and_unknown_route(self):
        for path, code in (("/api/dashboard?budget=0", 400),
                           ("/api/dashboard?threshold=NaN", 400), ("/private.txt", 404)):
            with self.subTest(path=path), self.assertRaises(HTTPError) as ctx:
                self.fetch(path)
            self.assertEqual(ctx.exception.code, code)

