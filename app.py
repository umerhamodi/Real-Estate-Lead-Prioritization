"""Local web dashboard for the synthetic real-estate lead scoring demo."""
import argparse
import csv
import io
import json
import math
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from lead_priority import sample, train, score, evaluate, fit_threshold, review_queue

ROOT = Path(__file__).resolve().parent
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/dashboard.js": ("dashboard.js", "text/javascript")}

@lru_cache(maxsize=1)
def datasets():
    weights = train(sample(700, 101, "train"))
    return score(sample(250, 202, "val"), weights), score(sample(300, 303, "test"), weights)

@lru_cache(maxsize=96)
def optimize(budget):
    validation, _ = datasets()
    return fit_threshold(validation, limit=budget / 100)

def parameters(query):
    params = parse_qs(query, keep_blank_values=True)
    try:
        budget = int(params.get("budget", ["25"])[0])
        raw = params.get("threshold", ["pso"])[0]
        manual = None if raw == "pso" else float(raw)
    except ValueError:
        raise ValueError("Use a whole-number budget and a numeric threshold.") from None
    if not 5 <= budget <= 100 or (manual is not None and not (math.isfinite(manual) and 0 <= manual <= 1)):
        raise ValueError("Budget must be 5–100%; threshold must be 0–1.")
    return budget, manual

def dashboard(budget, manual):
    optimized = optimize(budget)
    threshold = optimized if manual is None else manual
    _, test = datasets()
    return {
        "budget_percent": budget,
        "threshold": threshold, "optimized_threshold": optimized, "mode": "PSO" if manual is None else "Manual",
        "test_records": len(test),
        "fixed": evaluate(test, .5, limit=budget / 100),
        "optimized": evaluate(test, optimized, limit=budget / 100),
        "selected": evaluate(test, threshold, limit=budget / 100),
        "queue": [{"id": r["lead_id"], "score": round(p, 6), "views": r["property_views"],
                   "visits": r["return_visits"], "budget_match": bool(r["budget_match"]),
                   "recent_inquiry": bool(r["recent_inquiry"])}
                  for p, r in review_queue(test, threshold, limit=budget / 100)[:8]],
    }

class Handler(BaseHTTPRequestHandler):
    def send_payload(self, status, data, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def json_payload(self, status, data):
        self.send_payload(status, json.dumps(data, allow_nan=False).encode(), "application/json")

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ASSETS:
            name, mimetype = ASSETS[url.path]
            self.send_payload(200, (ROOT / "web" / name).read_bytes(), mimetype)
        elif url.path == "/api/health":
            self.json_payload(200, {"status": "ok", "mode": "synthetic"})
        elif url.path in {"/api/dashboard", "/api/queue.csv"}:
            try:
                budget, manual = parameters(url.query)
            except ValueError as exc:
                self.json_payload(400, {"error": str(exc)})
                return
            if url.path == "/api/dashboard":
                self.json_payload(200, dashboard(budget, manual))
            else:
                _, test = datasets()
                threshold = optimize(budget) if manual is None else manual
                selected = review_queue(test, threshold, limit=budget / 100)
                buffer = io.StringIO(newline="")
                writer = csv.writer(buffer)
                writer.writerow(("lead_id", "model_score", "action"))
                writer.writerows((r["lead_id"], f"{p:.6f}", "review_manually") for p, r in selected)
                self.send_payload(200, buffer.getvalue().encode(), "text/csv", "synthetic_lead_review_queue.csv")
        else:
            self.json_payload(404, {"error": "Not found"})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print(f"Open http://localhost:{args.port}")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()

