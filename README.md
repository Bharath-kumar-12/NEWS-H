# News-H — Executive Signal Intelligence

![License: MIT](https://img.shields.io/badge/License-MIT-6366f1.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-38bdf8.svg)
![Flask](https://img.shields.io/badge/Backend-Flask%20%2B%20CORS-10b981.svg)
![UI](https://img.shields.io/badge/UI-Claymorphism%20Multi--Page-8b5cf6.svg)

**News-H** is a full-stack real-time news intelligence and trend forecasting dashboard built with **Flask**, **`feedparser`**, **`matplotlib`**, **React 18**, and an optional **Groq AI** engine. It fetches live Google News RSS feeds, extracts structured sentiment/urgency/entity signals, computes momentum and conviction forecasts, renders dynamic donut charts, and presents everything across a **7-page Claymorphism multi-landing interface**.

---

## Dashboard Gallery

### 1. Home Landing Page (`#/`)
Executive welcome page with portal cards to every section and a centered **Query Studio** search bar + **Other Queries** quick chips (kept out of the top navbar).

![News-H Home Page](docs/screenshots/01-home.png)

### 2. All Dashboard (`#/dashboard`)
Unified command center combining **Market Vector**, **Signal Composition Pie Chart**, **Key Signals & Risk Matrix**, and an independently scrollable **Live Matched Feed**.

![News-H All Dashboard](docs/screenshots/02-all-dashboard.png)

### 3. Market Vector (`#/vector`)
Dedicated directional forecast (`RISING` / `STABLE` / `DECLINING`) with **Conviction Index**, **Momentum**, **Reliability**, **Velocity**, **Sentiment**, and **Urgency Avg**.

![News-H Market Vector](docs/screenshots/03-market-vector.png)

### 4. Key Signals & Risks (`#/signals`)
Dedicated breakdown of structural growth drivers, downside counter-signals, and active topic clusters.

![News-H Key Signals](docs/screenshots/04-key-signals.png)

### 5. Signal Pie Chart (`#/chart`)
Full-size sculpted **Signal Composition Matrix** donut chart rendered live by Matplotlib, paired with 4-bucket percentage cards and clickable `#HotEntities`.

![News-H Pie Chart](docs/screenshots/05-pie-chart.png)

### 6. Live Matched Feed (`#/feed`)
Dedicated scrollable Google News RSS stream featuring a custom pastel Claymorphism scrollbar, sentiment filter pills (`ALL`, `BULLISH`, `NEUTRAL`, `CAUTION`), and inline headline search.

![News-H Live Feed](docs/screenshots/06-live-feed.png)

### 7. Credits (`#/credits`)
Dedicated final page attributing **Bharath Kumar D**, along with the project stack and RSS source attribution.

![News-H Credits](docs/screenshots/07-credits.png)

---

## What Was Added & Enhanced

### Backend (`main.py` & `content.py`)
- **Graceful Dual-Engine Pipeline:** Lazy-initializes the **Groq** LLM client only when `GROQ_API_KEY` is configured and automatically falls back to a fast, deterministic **heuristic NLP signal engine** (sentiment polarity, urgency scoring `1–5`, clean named-entity extraction, topic clustering, and AI relevance) so the app never crashes without an API key or offline.
- **Live RSS-Driven Forecasting:** Replaced hardcoded mock values in `run_predictive_pipeline` with real analytics derived from live Google News RSS feeds (`volume_velocity`, `sentiment_shift`, `avg_urgency`, `momentum_score`, grounded `key_drivers`, `risk_factors`, and `topic_clusters`).
- **Dynamic Thread-Safe Charting:** Uses Matplotlib's `Agg` backend and object-oriented `Figure`/`FigureCanvasAgg` API (zero global `pyplot` state leaks). Colors, labels, and thick white wedge dividers match the Claymorphism UI, and slices under `6.5%` move their percentages to the outer label to prevent clipping.
- **In-Memory TTL Caching & Error Handling:** Thread-safe 180-second TTL cache for RSS fetches and analysis results, strict integer parameter validation (`400`), and JSON error handlers (`404`, `500`).
- **New Combined API & UI Route:** Added `GET /api/dashboard` (trends + chart + articles + metadata in one round-trip), `GET /api/health`, and `GET /ui` to serve `news.html` directly from Flask.

### Frontend (`news.html`)
- **7-Page Hash-Routed Multi-Landing Experience:** `Home`, `All Dashboard`, `Market Vector`, `Key Signals`, `Pie Chart`, `Live Feed`, and `Credits` (last page) with sticky top pill navigation and bottom Previous/Next page stepper.
- **Search Bar Outside the Top Bar:** The top navbar holds only the **News-H** brand, live sector pill, and page tabs. The **Query Studio** search bar, `3D`/`7D`/`14D`/`30D` horizon toggles, recent history chips, and **Other Queries** live in the center of **Home** and below the content on analysis pages.
- **Claymorphism Visual System:** Soft pastel-cloud backdrop with floating sculpted clay blobs, layered outer/inner shadows (`--clay-shadow-card`), recessed inputs, pastel color-coded KPI tiles, **`Fredoka`** display headings, **`Plus Jakarta Sans`** body text, and **`JetBrains Mono`** tabular metrics.
- **Animations & Micro-Interactions:** Bouncy spring hover/press physics, cursor-tracking pearlescent card sheen, shimmering conviction bar, radar pulse live indicator, floating hover-zoom chart stage, staggered `clayPopIn` entry animations, skeleton shimmer loader, and `prefers-reduced-motion` support.
- **Independent Feed Scrollbar:** Custom gradient Claymorphism scrollbar (`clay-scroll`) keeps **Live Matched Feed** independently scrollable on both **All Dashboard** and **Live Feed**.
- **Export Intel Brief:** One-click copy-to-clipboard executive summary across vector, metrics, drivers, risks, and credits.

---

## Project Structure

```text
NEWS-H/
├── content.py            # Dual-engine NLP pipeline (Groq LLM + heuristic fallback)
├── main.py               # Flask API, TTL cache, RSS fetcher, Matplotlib chart & /ui route
├── news.html             # 7-page Claymorphism React dashboard (hash-routed SPA)
├── requirements.txt      # Python dependencies
├── LICENSE               # MIT License (Copyright © 2026 Bharath Kumar D)
├── README.md             # Project documentation & dashboard gallery
└── docs/
    └── screenshots/      # Live 1280×800 screenshots of all 7 landing pages
```

---

## Full Installation & Setup Guide

### Prerequisites
- **Python 3.10+** installed on your system
- **Git** (optional, to clone the repository)
- Internet access for live Google News RSS feeds and CDN fonts/libraries (React, Babel, Tailwind CSS)

### 1. Clone the Repository
```bash
git clone https://github.com/Bharath-kumar-12/NEWS-H.git
cd NEWS-H
```

### 2. Create & Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

Installed packages (`requirements.txt`):
- `Flask` — web framework and API routing
- `flask-cors` — cross-origin resource sharing support
- `feedparser` — Google News RSS parsing
- `matplotlib` — dynamic server-side donut chart rendering
- `groq` — optional LLM forecasting client

### 4. (Optional) Enable Groq AI Forecasting
Without a key, **News-H** runs automatically on its built-in heuristic engine. To enable Groq AI forecasts:

**Windows (PowerShell):**
```powershell
$env:GROQ_API_KEY="your_groq_api_key_here"
```

**macOS / Linux:**
```bash
export GROQ_API_KEY="your_groq_api_key_here"
```

### 5. Run the Server
```bash
python main.py
```

### 6. Open in Your Browser
Visit **http://127.0.0.1:5000/ui**

Direct page links:
- Home: `http://127.0.0.1:5000/ui#/`
- All Dashboard: `http://127.0.0.1:5000/ui#/dashboard`
- Market Vector: `http://127.0.0.1:5000/ui#/vector`
- Key Signals: `http://127.0.0.1:5000/ui#/signals`
- Pie Chart: `http://127.0.0.1:5000/ui#/chart`
- Live Feed: `http://127.0.0.1:5000/ui#/feed`
- Credits: `http://127.0.0.1:5000/ui#/credits`

---

## One-Click Cloud Deployment

Deploy **News-H** live (free tier) using the included `render.yaml` and `Procfile`:

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Bharath-kumar-12/NEWS-H)

- **Root UI URL:** `/` (also available at `/ui`)
- **Health Check:** `/api/health`
- **API Overview:** `/api`
- **Optional Env Var:** `GROQ_API_KEY` (to enable Groq LLM forecasting)

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the 7-page `news.html` Claymorphism dashboard |
| `GET` | `/api` | API overview, version, and endpoint list |
| `GET` | `/ui` | Alias serving the `news.html` dashboard |
| `GET` | `/api/health` | Health check with cache entry counts and Groq status |
| `GET` | `/api/dashboard?keywords=technology&window_days=7&limit=12` | Combined trends, dynamic chart PNG, enriched articles, and metadata |
| `GET` | `/api/trends?keywords=technology&window_days=7` | Predictive trend pipeline JSON |
| `GET` | `/api/chart?keywords=technology&window_days=7` | Dynamic base64 PNG Signal Composition donut chart |
| `GET` | `/news?topic=technology&limit=12&window_days=7` | Filtered & enriched Google News RSS articles |

---

## RSS Source & Attribution
- Default RSS sources: Google News RSS (`https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en` and topic search feeds). Feed availability, terms, and content attribution belong to Google News and the respective publishers.

---

## Credits & License
- **Creator & Lead Developer:** **Bharath Kumar D**
- **License:** Distributed under the **MIT License** — see [LICENSE](LICENSE) for details.
