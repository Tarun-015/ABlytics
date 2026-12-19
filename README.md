# 🧪 ABlytics

**Experiment Analytics, Without the Guesswork.**

ABlytics is an A/B test analysis app. It compares two variants, computes the
metrics that matter, tests whether the difference is statistically
significant, and gives a verdict with a recommendation. Data can be entered
by hand or pulled from **Google Analytics 4 (GA4)**.

[![CI](https://github.com/Tarun-015/ABlytics/actions/workflows/ci.yml/badge.svg)](https://github.com/Tarun-015/ABlytics/actions/workflows/ci.yml)

**Live app:** https://ablytics-tarun.streamlit.app

---

## 🚀 Features

### Three analysis modes

| Mode | Data source | Use it when |
|---|---|---|
| **Manual A/B** | Numbers you type in | You already have aggregated results, or want to try the engine |
| **Historical Comparison** | GA4, two date ranges | You want a before/after comparison. Not a randomized experiment, so treat the verdict with care |
| **True A/B Experiment** | GA4, split by a variant dimension | Users were randomly assigned to Control/Treatment and GA4 records which group each was in |

### Metrics

| Metric | Calculation | Significance tested | Manual | GA4 |
|---|---|:-:|:-:|:-:|
| Conversion Rate | conversions ÷ visitors | ✅ | ✅ | ✅ |
| CTR | clicks ÷ impressions | ✅ | ✅ | — |
| Bounce Rate | bounces ÷ sessions (lower is better) | ✅ | ✅ | ✅ |
| New User Rate | new users ÷ users | ✅ | ✅ | ✅ |
| Revenue Per Session | revenue ÷ sessions | descriptive only | ✅ | ✅ |
| Average Session Duration | seconds | descriptive only | ✅ | ✅ |
| Funnel Completion Rate | last step ÷ first step | ✅ | ✅ | — |
| Drop-off Rate | worst single-step drop-off (lower is better) | descriptive only | ✅ | — |

Revenue and session duration are shown as descriptive comparisons only. A
valid test for them needs per-session values, not the single totals
available here, and ABlytics says so rather than running an invalid test.

### Statistics

- **Two-proportion z-test** (pooled standard error, two-sided)
- **Confidence interval** for the difference between variants (Wald, unpooled), with a small-sample warning
- **Effect size**: Cohen's h, labelled negligible / small / medium / large
- **Bonferroni correction** when several metrics are tested at once
- **Sample-size calculator** when nothing is significant, to tell "no effect" apart from "test too small"
- **Post-hoc power**, clearly labelled as descriptive only
- **Overall verdict**: *Variant B wins*, *Variant A wins*, *Mixed results*, *No significant difference*, or *Inconclusive*

### Dashboard and exports

Experiment summary, verdict banner, metric cards, comparison table, funnel
breakdown, per-metric statistics and a recommendation. Results export as
**CSV** (comparison table), **JSON** (full results) or **PDF** (summary report).

### Saved analyses

Completed analyses are listed on the home page under *Recent analyses*,
where you can reopen or delete them (see [Saved analyses](#-saved-analyses)).

---

## 🏗️ Architecture

Every mode converts its data into one shared `StandardDataset`, so all three
use the same validation, metrics and statistics code.

```text
              Streamlit UI (app.py → views/)
                          │
     ┌────────────────────┼────────────────────┐
 Manual A/B        Historical (GA4)      True A/B (GA4)
     │                    │                    │
     │             ga4/ auth → fetch → parse   │
     └────────────────────┼────────────────────┘
                          ▼
                   StandardDataset            core/schema.py
                          ▼
                     Validation               validation/validator.py
                          ▼
                   Analysis Engine            engine/analysis_engine.py
         ┌────────────────┼────────────────┐
      Metrics         Comparison         Funnel        analytics/
         └────────────────┼────────────────┘
                          ▼
                Statistical Analysis          stats_engine/
                          ▼
            Dashboard + Exports + History     visualization/, exports/, database/
```

**Validation** rejects impossible input before any statistics run: a rate
above 100% (for example more bounces than sessions), negative values, funnel
counts that increase from one step to the next, and GA4 modes run before the
data has been fetched.

### Data model (`core/schema.py`)

```python
VariantData(visitors, conversions, impressions, clicks, sessions, bounces,
            revenue, users, new_users, session_duration, key_events)

FunnelStep(name, count_a, count_b)

StandardDataset(source, selected_metrics, variant_a, variant_b,
                funnel_steps, project_name, variant_a_label,
                variant_b_label, meta)
```

Each metric is defined once in `config/constants.py` (`METRIC_SPECS`). The
input form, validation and metric calculation all read from that table, so
adding a metric there adds it everywhere.

---

## 📁 Project Structure

```text
ABlytics/
├── app.py                    # entry point: page routing, Google sign-in callback
├── requirements.txt
├── pytest.ini
├── .streamlit/
│   ├── config.toml           # light theme to match assets/style.css
│   └── secrets.toml.example  # template for GA4 and database settings
├── .github/workflows/ci.yml  # tests on Python 3.11–3.13
│
├── views/                    # pages: home, configuration, dashboard, analytics, documentation
├── experiments/              # mode-specific forms: manual.py, historical.py, true_ab.py
├── components/               # navbar, hero, cards, Google connection, property selector …
├── config/                   # METRIC_SPECS and app settings
├── core/                     # StandardDataset schema
├── validation/               # input validation
├── engine/                   # analysis pipeline orchestration
├── analytics/                # metrics, comparison, funnel
├── stats_engine/             # z-test, CI, effect size, power, multiple testing, verdict
├── visualization/            # dashboard panels
├── exports/                  # CSV, JSON and PDF export
├── database/                 # saved analyses (SQLAlchemy)
├── ga4/                      # auth, Admin API client, Data API fetcher, parser
├── scripts/                  # manual checks against a live GA4 property
├── tests/                    # pytest suite
└── assets/style.css
```

The page modules live in `views/` and not `pages/` on purpose: Streamlit
treats a `pages/` folder as a multipage app and would add a sidebar of blank
pages.

---

## 💻 Local Setup

Requires **Python 3.11+**.

```bash
git clone https://github.com/Tarun-015/ABlytics.git
cd ABlytics
python -m venv venv
```

Activate the virtual environment:

```bash
# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# macOS / Linux
source venv/bin/activate
```

Install and run:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. Manual A/B works immediately; the
GA4 modes need one of the setups below.

---

## 🔌 Connecting Google Analytics

The Historical and True A/B modes read from GA4. Set up **one** of these;
the app detects which one is configured.

| Setup | Best for | What to configure |
|---|---|---|
| **Web sign-in** | The deployed app, where each visitor uses their own Google account | `[google_oauth]` in Streamlit secrets |
| **Service account** | The deployed app, always reading your own GA4 properties | `[gcp_service_account]` in Streamlit secrets |
| **Desktop OAuth** | Running on your own machine | `credentials.json` in the project root |

In every case, first enable the **Google Analytics Data API** and the
**Google Analytics Admin API** in your Google Cloud project.

Secrets go in Streamlit Cloud under **your app → Settings → Secrets**, or
locally in `.streamlit/secrets.toml` (git-ignored). Copy
`.streamlit/secrets.toml.example` as a starting point.

### Option A: Web sign-in

1. Google Cloud Console → **APIs & Services → Credentials → Create OAuth client ID**, type **Web application**.
2. Under **Authorized redirect URIs** add your app URL exactly, for example `https://ablytics-tarun.streamlit.app`.
3. Add the secrets:

   ```toml
   [google_oauth]
   client_id = "…apps.googleusercontent.com"
   client_secret = "…"
   redirect_uri = "https://ablytics-tarun.streamlit.app"
   ```

Visitors then see **Sign in with Google** in the GA4 modes. The sign-in
opens in a new tab and continues there, returning them to the mode they
chose. Tokens stay in that browser session and are never written to disk.

> **Google's consent screen.** `analytics.readonly` is a sensitive scope.
> While the consent screen is in *Testing*, only the test users you add can
> sign in, and their sign-ins expire after 7 days. Letting anyone sign in
> requires Google's app verification.

### Option B: Service account

1. Google Cloud Console → **IAM & Admin → Service Accounts** → create one, then create a **JSON key**.
2. In GA4: **Admin → Property access management** → add the service account's `client_email` as a **Viewer**.
3. Paste the key's fields under `[gcp_service_account]` in secrets (see the template).

There is no sign-in step. Everyone using the app sees the properties the
service account can access.

### Option C: Desktop OAuth (local only)

Create an OAuth client of type **Desktop app**, download it as
`credentials.json` into the project root and run the app. A browser opens
for consent the first time, and `token.json` caches the result. This can't
work on a hosted server, which has no browser to open.

### How GA4 data is mapped

| ABlytics field | GA4 metric |
|---|---|
| users / visitors | `totalUsers` |
| conversions | `userKeyEventRate × totalUsers` (users with at least one key event) |
| new_users | `newUsers` |
| sessions | `sessions` |
| bounces | `bounceRate × sessions` |
| revenue | `totalRevenue` |
| session_duration | `averageSessionDuration` |
| key_events (display only) | `keyEvents` |

Conversion Rate counts **converting users**, not key events. One user can
trigger many key events, which would let the rate exceed 100% and make the
z-test invalid. Properties that only accept the pre-2024 metric names
(`conversions`, `userConversionRate`) are handled automatically.

For **True A/B**, the variant dimension must be the GA4 Data API name:
`customEvent:<parameter>` for an event-scoped custom dimension or
`customUser:<property>` for a user-scoped one. The Variant A and B values
must match what GA4 records exactly. If a value isn't found, the app lists
the values it did find.

CTR and the funnel metrics are Manual-only: GA4 doesn't supply click or
impression counts, or per-variant funnels, in these reports.

---

## 🗂️ Saved analyses

Each completed analysis (its configuration and inputs) is saved and shown on
the home page under **Recent analyses**, with **Open** and **Delete**.
Opening one recomputes the results with the current statistics engine.

| Where the app runs | History |
|---|---|
| `localhost` | On automatically |
| A deployment such as Streamlit Cloud | Off by default, because one shared database would show every visitor everyone else's experiments |

To turn it on for a deployment, set `save_history = true` under `[database]`
in secrets, or the environment variable `ABLYTICS_SAVE_HISTORY=1` (`0` turns
it off anywhere).

By default history is stored in a local SQLite file, `ablytics.db`.
Streamlit Community Cloud deletes local files whenever the app restarts; for
lasting history set `ABLYTICS_DATABASE_URL` to a hosted database (for example
Postgres, with its driver added to `requirements.txt`).

---

## 🧪 Tests and CI

```bash
pytest
```

| Test file | Covers |
|---|---|
| `tests/test_statistics.py` | z-test, confidence interval, effect size, power and Bonferroni, checked against scipy/statsmodels |
| `tests/test_validation.py` | Rejection of impossible inputs; GA4 modes require fetched data |
| `tests/test_ga4_parser.py` | GA4 → `VariantData` mapping, legacy metric names, converting-user rate |
| `tests/test_auth.py` | Auth-mode detection, signed OAuth state, sign-in URL |
| `tests/test_app_smoke.py` | Headless runs of the real app: every page, all three modes, Back/New Analysis, Google sign-in callback, saved history |

The tests need no Google credentials: GA4 is simulated. GitHub Actions
(`.github/workflows/ci.yml`) runs them on Python 3.11, 3.12 and 3.13 for
every push and pull request, then checks that the Streamlit server starts.

The scripts in `scripts/` call a real GA4 property and are run by hand,
for example `python -m scripts.ga4_check_properties`. They are not part of the
test suite.

---

## 🔐 Security

- Never commit `credentials.json`, `token.json`, `.env` or `.streamlit/secrets.toml`; all are in `.gitignore`.
- On deployments, keep credentials in the platform's secret manager.
- Web sign-in tokens are kept only in the user's session. The OAuth `state` parameter is signed with the client secret, so forged sign-in responses are rejected.
- ABlytics requests read-only Analytics access (`analytics.readonly`).

---

## ⚠️ Limitations

- **Historical Comparison is not an experiment.** Seasonality, campaigns and other changes between the two periods can cause any difference it finds.
- **Revenue and session duration** have no significance test: that needs per-session data.
- **Confidence intervals use the Wald method**, which is less reliable with small samples or rates near 0% or 100%. The app warns in those cases.
- **Bonferroni correction** is conservative; with many metrics it can miss real effects.

---

## 🛣️ Roadmap

- Per-session revenue data for a t-test on revenue
- Wilson or Newcombe confidence intervals
- Day-by-day GA4 trend charts
- CSV upload as a fourth data source
- Per-user saved history on shared deployments
- Sequential testing for experiments that are monitored while running

---

## 🛠️ Technology Stack

Python · Streamlit · SciPy · statsmodels · pandas · SQLAlchemy · ReportLab ·
Google Analytics Data and Admin APIs · Google OAuth 2.0 · pytest · GitHub Actions

---

## 🎯 Design Principles

1. **One data contract.** Every mode produces a `StandardDataset`.
2. **Separation of concerns.** UI, data fetching, validation, metrics, statistics and visualization are separate layers.
3. **No fake results.** Missing or impossible data is reported, not analysed; untestable metrics are labelled as descriptive.
4. **One analysis engine.** All sources share the same metrics and statistics.
5. **Extensible.** A new source only needs to map its data into `StandardDataset`.

---

## 👨‍💻 Author

**Tarun Chaudhary**, Data Science & Analytics

_Last updated: December 2026._
