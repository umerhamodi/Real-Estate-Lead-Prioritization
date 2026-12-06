"""Offline, synthetic CRM lead prioritization with logistic regression and PSO."""
import argparse
import csv
import json
import math
import random
from pathlib import Path

FEATURES = ("property_views", "return_visits", "budget_match", "recent_inquiry")
SCALES = (25, 10, 1, 1)
LIMIT = 0.25

def sigmoid(x):
    return 1 / (1 + math.exp(-max(-50, min(50, x))))

def sample(size, seed, prefix):
    rng = random.Random(seed)
    samples = []
    for i in range(size):
        views = rng.randrange(26)
        visits = rng.randrange(11)
        match = rng.randrange(2)
        recent = rng.randrange(2)
        logit = -4.3 + .09 * views + .16 * visits + .9 * match + 1.15 * recent
        outcome = int(rng.random() < sigmoid(logit))
        samples.append({"lead_id": f"{prefix}-{i:04d}", **dict(zip(FEATURES, (views, visits, match, recent))), "converted": outcome})
    return samples

def vector(row):
    values = [float(row[key]) for key in FEATURES]
    if not all(math.isfinite(v) and 0 <= v <= m for v, m in zip(values, SCALES)):
        raise ValueError("Feature outside supported range")
    if any(v not in (0, 1) for v in values[2:]):
        raise ValueError("Boolean feature must be 0 or 1")
    return (1.0, *(v / m for v, m in zip(values, SCALES)))

def train(rows, epochs=450, lr=.75):
    data = [(vector(row), row["converted"]) for row in rows]
    w = [0.0] * (len(FEATURES) + 1)
    for _ in range(epochs):
        gradients = [0.0] * len(w)
        for x, y in data:
            error = sigmoid(sum(a * b for a, b in zip(x, w))) - y
            for j, value in enumerate(x):
                gradients[j] += error * value
        for j, g in enumerate(gradients):
            w[j] -= lr * (g / len(data) + (.003 * w[j] if j else 0))
    return w

def score(rows, weights):
    return sorted(((sigmoid(sum(w * x for w, x in zip(weights, vector(r)))), r) for r in rows),
                  key=lambda p: (-p[0], p[1]["lead_id"]))

def review_queue(scored, threshold, limit=LIMIT):
    capacity = int(len(scored) * limit)
    return [(p, r) for p, r in scored if p >= threshold][:capacity]

def evaluate(scored, threshold, limit=LIMIT):
    chosen = review_queue(scored, threshold, limit)
    tp = sum(r["converted"] for _, r in chosen)
    total_positive = sum(r["converted"] for _, r in scored)
    return {"reviewed": len(chosen), "conversions_in_queue": tp,
            "precision": round(tp / len(chosen), 4) if chosen else None,
            "recall": round(tp / total_positive, 4) if total_positive else None,
            "simulated_net_value": 100 * tp - 35 * len(chosen)}

def fit_threshold(scored, seed=21, particles=18, steps=32, limit=LIMIT):
    """One-dimensional PSO on the validation data only."""
    rng = random.Random(seed)
    pos = [0.5] + [rng.random() for _ in range(particles - 1)]
    vel = [rng.uniform(-.15, .15) for _ in pos]
    best = pos[:]
    def value(t):
        result = evaluate(scored, t, limit)
        return result["simulated_net_value"], -result["reviewed"]
    best_value = [value(x) for x in best]
    for _ in range(steps):
        g = best[max(range(particles), key=lambda i: best_value[i])]
        for i in range(particles):
            vel[i] = .65 * vel[i] + 1.4 * rng.random() * (best[i] - pos[i]) + 1.4 * rng.random() * (g - pos[i])
            pos[i] = min(1., max(0., pos[i] + vel[i]))
            v = value(pos[i])
            if v > best_value[i]:
                best[i], best_value[i] = pos[i], v
    return best[max(range(particles), key=lambda i: best_value[i])]

def demo(output):
    fit, val, test = sample(700, 101, "train"), sample(250, 202, "val"), sample(300, 303, "test")
    weights = train(fit)
    validation_scores = score(val, weights)
    test_scores = score(test, weights)
    threshold = fit_threshold(validation_scores)
    model = {"features": FEATURES, "weights": weights, "threshold": threshold, "capacity_fraction": LIMIT}
    report = {"data": "synthetic only", "train_rows": len(fit), "validation_rows": len(val),
              "test_rows": len(test), "pso_threshold": round(threshold, 5),
              "validation": {"fixed_0.50": evaluate(validation_scores, .5), "pso": evaluate(validation_scores, threshold)},
              "held_out_test": {"fixed_0.50": evaluate(test_scores, .5), "pso": evaluate(test_scores, threshold)}}
    output.mkdir(parents=True, exist_ok=True)
    for name, payload in (("model.json", model), ("demo_report.json", report)):
        (output / name).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))

def export_queue(input_path, model_path, output_path):
    model = json.loads(model_path.read_text(encoding="utf-8"))
    if tuple(model["features"]) != FEATURES or len(model["weights"]) != len(FEATURES) + 1:
        raise ValueError("Incompatible model features")
    rows, lead_ids = [], set()
    with input_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not {"lead_id", *FEATURES}.issubset(reader.fieldnames or []):
            raise ValueError("Missing lead_id or required features")
        for row in reader:
            lead_id = row["lead_id"].strip()
            if not lead_id or not all(c.isascii() and (c.isalnum() or c in "_-") for c in lead_id) or lead_id in lead_ids:
                raise ValueError("Each lead_id must be unique and contain only ASCII letters, digits, hyphens or underscores")
            lead_ids.add(lead_id)
            rows.append({**row, "lead_id": lead_id})
    chosen = review_queue(score(rows, model["weights"]), model["threshold"], model["capacity_fraction"])
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(("lead_id", "model_score", "action"))
        for probability, row in chosen:
            writer.writerow((row["lead_id"], f"{probability:.6f}", "review_manually"))
    return len(chosen)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    train_command = commands.add_parser("demo")
    train_command.add_argument("--output", type=Path, default=Path("demo_output"))
    queue = commands.add_parser("queue")
    queue.add_argument("input", type=Path)
    queue.add_argument("--model", type=Path, default=Path("demo_output/model.json"))
    queue.add_argument("--output", type=Path, default=Path("review_queue.csv"))
    args = parser.parse_args()
    if args.command == "demo":
        demo(args.output)
    else:
        print(f"Wrote {export_queue(args.input, args.model, args.output)} synthetic rows for manual review.")

if __name__ == "__main__":
    main()

