# Lead Prioritization Studio

An offline real-estate analytics dashboard that turns modeled lead scores into a
capacity-constrained **manual review** queue. All input records and outcomes are
synthetic; nothing connects to a CRM, sends messages, or measures real-world uplift.

![Desktop dashboard with budget controls, KPI cards and queue preview](docs/dashboard-desktop.png)

[Mobile screenshot](docs/dashboard-mobile.png)

## Run locally or in Codespaces

Requires Python 3.10+ and no runtime dependencies.

```bash
python app.py --port 8000
```

Open [http://localhost:8000](http://localhost:8000). In Codespaces, open the forwarded
port 8000 from the **Ports** tab. Keep the port private for development. The app uses
Python's built-in HTTP server, which is intended for local and development demos.

```bash
python -m unittest discover -v
```

## Why this project exists

A small property sales team may receive more inquiries than it can review in a day.
The dashboard makes the trade-off visible: a tighter review budget or higher score
cutoff may improve precision, but it can miss more potential conversions. The
workflow ranks eligible leads, lets the team choose a cutoff, and exports only a
review list; a person would decide what to do with it.

## How it works

1. A seeded generator creates independent synthetic splits: 700 for training,
   250 for validation, and 300 for final evaluation.
2. Logistic regression scores four normalized inputs: property views, returning
   visits, budget match, and recent inquiry. The model implementation uses only the
   Python standard library.
3. Particle swarm optimization (PSO) tunes the score cutoff **on validation only**
   for the chosen budget. The page compares PSO against a fixed 0.50 cutoff on the
   held-out records, with the same capacity limit for both policies.
4. The server filters and ranks leads, applies the hard budget cap (floor of the
   requested percentage), and exports opaque synthetic IDs and scores only.
   Observed conversion labels never appear in the queue.

### Metrics and limits

- **Queue precision:** converted leads among all records chosen for review.
- **Conversion coverage:** converted records selected as a share of all converted
  records in the synthetic test set.
- **Simulated net value:** 100 points per selected conversion minus 35 points per
  review. These assumption-based points are not currency or actual business lift.

At the default 25% budget in this reproducible fixture, the fixed policy reviews
20 leads (17 conversions, 85.0% precision), while PSO reviews 75 (46 conversions,
61.3% precision). In this particular synthetic test, PSO produces more simulated
points while requiring more reviews and lowering precision. The two policies have
the same capacity, but they don't have to use all of it. PSO is an algorithm demo,
not evidence that it is needed or superior; exact cutoff search is a sensible
baseline for a one-dimensional threshold.

There are no names, phone numbers, real contacts, credentials, or automated outreach.
To attempt real deployment, use authorized consent-appropriate historical data, time
splits, calibration and subgroup checks, and human oversight. Test outreach impact
separately from the model's ability to rank leads.

## Reproduce the CLI report and review CSV

```bash
python lead_priority.py demo
python lead_priority.py queue sample_leads.csv
```

## Developer browser check

For actual desktop and mobile screenshots of the running dashboard, install the optional Playwright development dependency, start the application, then
run the browser check:

```bash
python -m pip install playwright
python -m playwright install chromium
python docs/render_previews.py
```

The script saves `docs/dashboard-desktop.png` and `docs/dashboard-mobile.png`.
This check also exercises desktop and mobile rendering, the threshold and capacity
controls, resetting to PSO, and downloading a budget-capped queue. For a system
browser, pass its path with `--chromium`.

## Run and test directly on GitHub

- Open **Code → Codespaces → Create codespace**. The dashboard starts on forwarded port **8000** when the editor attaches. Open **Ports → 8000** if the dashboard doesn't open automatically. Keep forwarded ports private. If startup fails, run `python app.py --host 0.0.0.0 --port 8000` in the Codespace terminal.
- Open **Actions → Project tests → Run workflow** to run Python/HTTP tests and JavaScript syntax checks on GitHub. Manual runs require write access and the workflow file on the default branch. Pushes and pull requests trigger tests automatically.
- This repo can run independently. If it is private, visitors need collaborator access before they can open the code or start a Codespace. GitHub Codespaces usage is subject to the account's allowance and settings.
