# Executive Intelligence API

Flask, `feedparser`, and `matplotlib` based backend for RSS news filtering, trend prediction, and base64 chart generation.

## Tech Stack
- **Backend:** Flask, Flask-CORS
- **News Aggregation:** `feedparser`
- **Visualization:** `matplotlib`
- **Predictive Logic:** `content.py` (`run_predictive_pipeline`)

## RSS Source & Attribution
- Default feed: Google News RSS (`https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en`). Feed availability, terms, and attribution belong to the respective publishers and Google News.

## Setup
```bash
pip install -r requirements.txt
python main.py
