import base64
from datetime import datetime, timezone
import io
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import feedparser

from content import (
    clean_html,
    heuristic_extract_signals,
    is_groq_enabled,
    run_predictive_pipeline,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RSS_URL = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
CACHE_TTL_SECONDS = 180

app = Flask(__name__)
CORS(app)

_cache_lock = threading.Lock()
_rss_cache: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
_pipeline_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def _cache_get(store: Dict[str, Tuple[float, Any]], key: str) -> Optional[Any]:
    now = time.monotonic()
    with _cache_lock:
        item = store.get(key)
        if not item:
            return None
        expires_at, payload = item
        if now >= expires_at:
            store.pop(key, None)
            return None
        return payload


def _cache_set(store: Dict[str, Tuple[float, Any]], key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
    with _cache_lock:
        if len(store) > 64:
            oldest_key = min(store.keys(), key=lambda k: store[k][0])
            store.pop(oldest_key, None)
        store[key] = (time.monotonic() + ttl, value)


def _parse_int_param(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"Query parameter '{name}' must be an integer.")
    return max(minimum, min(maximum, value))


def _extract_source_and_title(entry: Any) -> Tuple[str, str]:
    raw_title = clean_html(entry.get("title", ""))
    source_obj = entry.get("source")
    source_name = ""
    if isinstance(source_obj, dict):
        source_name = clean_html(source_obj.get("title", ""))
    elif hasattr(source_obj, "get"):
        source_name = clean_html(source_obj.get("title", ""))

    if " - " in raw_title:
        parts = raw_title.rsplit(" - ", 1)
        if len(parts) == 2 and len(parts[1]) <= 48:
            raw_title = parts[0].strip()
            if not source_name:
                source_name = parts[1].strip()
    return raw_title, source_name or "Google News"


def _parse_published_meta(entry: Any) -> Tuple[Optional[str], Optional[float]]:
    struct = entry.get("published_parsed") or entry.get("updated_parsed")
    if not struct:
        return None, None
    try:
        dt = datetime(*struct[:6], tzinfo=timezone.utc)
        age_hours = max(0.0, round((datetime.now(timezone.utc) - dt).total_seconds() / 3600.0, 1))
        return dt.isoformat(), age_hours
    except Exception:
        return None, None


def fetch_rss_articles(topic: str = "technology", limit: int = 12, window_days: int = 7) -> List[Dict[str, Any]]:
    """Fetch, normalize, enrich, and TTL-cache live Google News RSS articles."""
    clean_topic = (topic or "technology").strip()
    cache_key = f"{clean_topic.lower()}::{limit}::{window_days}"
    cached = _cache_get(_rss_cache, cache_key)
    if cached is not None:
        return cached

    urls_to_try = []
    if clean_topic:
        query = quote_plus(f"{clean_topic} when:{window_days}d")
        urls_to_try.append((f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en", False))
        broad_query = quote_plus(clean_topic)
        urls_to_try.append((f"https://news.google.com/rss/search?q={broad_query}&hl=en-IN&gl=IN&ceid=IN:en", False))
    urls_to_try.append((DEFAULT_RSS_URL, True))

    articles: List[Dict[str, Any]] = []
    seen_titles = set()

    for rss_url, filter_by_topic in urls_to_try:
        try:
            feed = feedparser.parse(rss_url)
        except Exception:
            continue

        entries = getattr(feed, "entries", []) or []
        for entry in entries:
            title, source_name = _extract_source_and_title(entry)
            if not title:
                continue
            dedupe_key = title.lower()
            if dedupe_key in seen_titles:
                continue

            summary = clean_html(entry.get("summary", ""))
            # Strip repeated title + source boilerplate common in Google News RSS summaries
            if summary.lower().startswith(title.lower()):
                summary = summary[len(title):].lstrip(" -–|:")
            if source_name and summary.lower().endswith(source_name.lower()):
                summary = summary[:-len(source_name)].rstrip(" -–|:")

            if filter_by_topic and clean_topic:
                haystack = f"{title} {summary}".lower()
                if clean_topic.lower() not in haystack:
                    continue

            published_iso, age_hours = _parse_published_meta(entry)
            signals = heuristic_extract_signals(title, summary)
            seen_titles.add(dedupe_key)

            articles.append({
                "title": title,
                "summary": summary or f"Coverage tracked via {source_name} for {clean_topic}.",
                "source": source_name,
                "link": entry.get("link"),
                "published": entry.get("published"),
                "published_iso": published_iso,
                "age_hours": age_hours,
                "signals": signals,
            })
            if len(articles) >= limit:
                break

        if articles:
            break

    _cache_set(_rss_cache, cache_key, articles)
    return articles


def get_cached_analysis(keywords: str, window_days: int) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    clean_kw = (keywords or "technology").strip()
    articles = fetch_rss_articles(topic=clean_kw, limit=12, window_days=window_days)
    cache_key = f"{clean_kw.lower()}::{window_days}::{len(articles)}"
    cached = _cache_get(_pipeline_cache, cache_key)
    if cached is not None:
        return cached, articles

    trends_data = run_predictive_pipeline(clean_kw, window_days, articles=articles)
    _cache_set(_pipeline_cache, cache_key, trends_data)
    return trends_data, articles


def render_signal_chart(distribution: List[Dict[str, Any]], momentum_score: float, direction: str) -> str:
    """Thread-safe OO Matplotlib donut chart styled to match the Claymorphism UI."""
    labels = [
        f"{item['label']} ({float(item['value']):.1f}%)" if float(item["value"]) < 6.5 else item["label"]
        for item in distribution
    ]
    sizes = [max(0.1, float(item["value"])) for item in distribution]
    colors = ["#38BDF8", "#34D399", "#FB7185", "#A78BFA"]

    fig = Figure(figsize=(7.2, 5.2), dpi=160)
    FigureCanvasAgg(fig)
    fig.patch.set_alpha(0.0)

    ax = fig.add_subplot(111, aspect="equal")
    ax.patch.set_alpha(0.0)

    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=labels,
        colors=colors[: len(sizes)],
        autopct=lambda pct: f"{pct:.1f}%" if pct >= 6.5 else "",
        startangle=135,
        pctdistance=0.77,
        labeldistance=1.15,
        textprops=dict(color="#334155", fontsize=10.5, weight="bold", family="DejaVu Sans"),
        wedgeprops=dict(width=0.40, edgecolor="#F8FAFC", linewidth=4.5),
    )

    for text in texts:
        text.set_fontsize(10)
        text.set_color("#334155")

    for autotext in autotexts:
        autotext.set_color("#FFFFFF")
        autotext.set_weight("bold")
        autotext.set_fontsize(9.4)

    dir_color = "#059669" if direction == "rising" else ("#E11D48" if direction == "declining" else "#0284C7")
    ax.text(0, 0.08, f"{momentum_score:.1f}", ha="center", va="center", color="#1E293B", fontsize=25, weight="bold", family="DejaVu Sans")
    ax.text(0, -0.14, direction.upper(), ha="center", va="center", color=dir_color, fontsize=9.8, weight="bold", family="DejaVu Sans")

    ax.set_title(
        "Signal Composition Matrix",
        color="#4F46E5",
        fontsize=14,
        pad=22,
        weight="bold",
        family="DejaVu Sans",
    )

    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True, bbox_inches="tight", dpi=160, pad_inches=0.25)
    buf.seek(0)
    img_data = base64.b64encode(buf.read()).decode("utf-8")
    return f"data:image/png;base64,{img_data}"


@app.errorhandler(ValueError)
def handle_value_error(err: ValueError):
    return jsonify({"error": str(err)}), 400


@app.errorhandler(404)
def handle_not_found(_err):
    return jsonify({"error": "Endpoint not found."}), 404


@app.errorhandler(500)
def handle_server_error(_err):
    return jsonify({"error": "Internal server error while processing intelligence feed."}), 500


@app.route("/news", methods=["GET"])
def get_news():
    target_topic = request.args.get("topic", "technology").strip()
    limit = _parse_int_param("limit", default=12, minimum=1, maximum=30)
    window_days = _parse_int_param("window_days", default=7, minimum=1, maximum=30)
    articles = fetch_rss_articles(topic=target_topic, limit=limit, window_days=window_days)
    return jsonify(articles)


@app.route("/api/trends", methods=["GET"])
def get_trends():
    keywords = request.args.get("keywords", "technology").strip() or "technology"
    window_days = _parse_int_param("window_days", default=7, minimum=1, maximum=30)
    trends_data, _ = get_cached_analysis(keywords, window_days)
    return jsonify(trends_data)


@app.route("/api/chart", methods=["GET"])
def get_chart():
    keywords = request.args.get("keywords", "technology").strip() or "technology"
    window_days = _parse_int_param("window_days", default=7, minimum=1, maximum=30)
    trends_data, _ = get_cached_analysis(keywords, window_days)
    distribution = trends_data.get("signal_distribution", [])
    direction = trends_data.get("forecast", {}).get("direction", "stable")
    momentum = float(trends_data.get("momentum_score", 0.0))
    chart_uri = render_signal_chart(distribution, momentum, direction)
    return jsonify({
        "chart": chart_uri,
        "keywords": keywords,
        "window_days": window_days,
        "distribution": distribution,
    })


@app.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    keywords = request.args.get("keywords", "technology").strip() or "technology"
    window_days = _parse_int_param("window_days", default=7, minimum=1, maximum=30)
    limit = _parse_int_param("limit", default=6, minimum=1, maximum=15)

    trends_data, articles = get_cached_analysis(keywords, window_days)
    distribution = trends_data.get("signal_distribution", [])
    direction = trends_data.get("forecast", {}).get("direction", "stable")
    momentum = float(trends_data.get("momentum_score", 0.0))
    chart_uri = render_signal_chart(distribution, momentum, direction)

    return jsonify({
        "trends": trends_data,
        "chart": chart_uri,
        "articles": articles[:limit],
        "meta": {
            "groq_enabled": is_groq_enabled(),
            "cache_ttl_seconds": CACHE_TTL_SECONDS,
            "server_time": datetime.now(timezone.utc).isoformat(),
        },
    })


@app.route("/api/health", methods=["GET"])
def health():
    with _cache_lock:
        rss_entries = len(_rss_cache)
        pipeline_entries = len(_pipeline_cache)
    return jsonify({
        "status": "healthy",
        "groq_enabled": is_groq_enabled(),
        "cache": {"rss_entries": rss_entries, "pipeline_entries": pipeline_entries},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@app.route("/ui", methods=["GET"])
def serve_ui():
    return send_from_directory(BASE_DIR, "news.html")


@app.route("/", methods=["GET"])
def home():
    return send_from_directory(BASE_DIR, "news.html")


@app.route("/api", methods=["GET"])
def api_info():
    return jsonify({
        "status": "ok",
        "service": "News-H Executive Intelligence API",
        "version": "2.0",
        "groq_enabled": is_groq_enabled(),
        "ui": "/",
        "endpoints": {
            "dashboard": "/api/dashboard?keywords=technology&window_days=7&limit=12",
            "trends": "/api/trends?keywords=technology&window_days=7",
            "chart": "/api/chart?keywords=technology&window_days=7",
            "news": "/news?topic=technology&limit=12",
            "health": "/api/health",
        },
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", debug=debug_mode, port=port)
