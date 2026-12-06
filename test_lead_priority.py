import csv
import json
import tempfile
import unittest
from pathlib import Path
from lead_priority import (FEATURES, evaluate, export_queue, fit_threshold, review_queue, sample, score, train, vector)

class PriorityTests(unittest.TestCase):
    def test_split_ids_and_reproducibility(self):
        a = sample(35, 101, "train")
        b = sample(35, 202, "val")
        self.assertEqual(a, sample(35, 101, "train"))
        self.assertFalse({r["lead_id"] for r in a} & {r["lead_id"] for r in b})
        self.assertEqual(train(a, epochs=15), train(a, epochs=15))

    def test_capacity_and_rank(self):
        ranked = [(0.8 - i * 0.05, {"lead_id": str(i), "converted": 1}) for i in range(8)]
        self.assertEqual([r["lead_id"] for p,r in review_queue(ranked, .4)], ["0","1"])
        self.assertEqual(evaluate(ranked, .95)["reviewed"], 0)

    def test_pso_retains_fixed_baseline_candidate(self):
        rows = sample(80, 303, "val")
        scored = score(rows, train(sample(130, 101, "train"), epochs=80))
        threshold = fit_threshold(scored)
        self.assertTrue(0 <= threshold <= 1)
        self.assertGreaterEqual(evaluate(scored, threshold)["simulated_net_value"],
                                evaluate(scored, .5)["simulated_net_value"])

    def test_out_of_range_feature_rejected(self):
        row = dict(zip(FEATURES, (100,1,1,1)))
        with self.assertRaises(ValueError):
            vector(row)

    def test_queue_uses_only_local_synthetic_ids(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            model, output = work / "model.json", work / "queue.csv"
            model.write_text(json.dumps({"features": FEATURES, "weights": [0,1,1,1,1],
                                        "threshold": 0.2, "capacity_fraction": .25}))
            source = Path(__file__).with_name("sample_leads.csv")
            self.assertEqual(export_queue(source, model, output), 2)
            with output.open(newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(r["lead_id"].startswith("demo-") and r["action"] == "review_manually" for r in rows))

