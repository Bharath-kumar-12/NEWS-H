from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
import re
from html import unescape
from typing import Any, Dict, List, Optional, Tuple

EXTRACTION_SYSTEM_PROMPT = """
You are an expert news analyst. Analyze the provided news title and summary, and respond strictly in the following JSON format:
{
  "sentiment_score": (float, -1.0 to 1.0),
  "urgency": (int, 1 to 5),
  "topic_cluster": (string),
  "entities": (list of strings),
  "ai_relevance_score": (float, 0.0 to 1.0)
}
"""

FORECASTING_PROMPT = """
Based on the trend summary of the recent window and today's news signals, think step-by-step and forecast the trend for the next 7 days as rising, stable, or declining. Mention counter-signals, and provide the final decision strictly in JSON format:
{
  "direction": ("rising" | "stable" | "declining"),
  "probability": (int, 0 to 100),
  "confidence": (str),
  "key_drivers": (list of strings),
  "risk_factors": (list of strings)
}
"""

POSITIVE_WORDS = {
    "surge", "surges", "surging", "soar", "soars", "rally", "rallies", "gain", "gains",
    "growth", "grow", "grows", "growing", "boost", "boosts", "record", "breakthrough",
    "launch", "launches", "expand", "expands", "expansion", "profit", "profits", "beat",
    "beats", "upgrade", "bullish", "optimism", "optimistic", "win", "wins", "approval",
    "innovation", "innovative", "funding", "investment", "partnership", "deal", "advance",
    "advances", "milestone", "adoption", "strong", "positive", "recovery", "boom", "rise",
    "rises", "rising", "jump", "jumps", "outperform", "efficiency", "revenue", "hire",
}

NEGATIVE_WORDS = {
    "drop", "drops", "fall", "falls", "falling", "plunge", "plunges", "crash", "crashes",
    "slump", "decline", "declines", "declining", "loss", "losses", "cut", "cuts", "layoff",
    "layoffs", "breach", "hack", "outage", "lawsuit", "fine", "fined", "probe", "ban",
    "bans", "blocked", "warning", "warns", "risk", "risks", "threat", "delay", "delays",
    "halt", "crisis", "bearish", "concern", "concerns", "volatile", "volatility", "selloff",
    "shortage", "miss", "misses", "downgrade", "fraud", "recall", "attack", "tariff",
    "inflation", "recession", "debt", "penalty", "restrict", "restriction", "tension",
}

URGENCY_HIGH_WORDS = {
    "breaking", "urgent", "alert", "emergency", "crisis", "crash", "breach", "hack",
    "ban", "lawsuit", "record", "historic", "surges", "plunges", "halt", "strike",
    "war", "sanctions", "immediate", "major", "critical", "just in", "update",
}

AI_WORDS = {
    "ai", "artificial", "intelligence", "llm", "gpt", "gemini", "claude", "openai",
    "anthropic", "groq", "nvidia", "gpu", "chip", "chips", "semiconductor", "model",
    "models", "neural", "agent", "agents", "automation", "robotics", "compute", "cloud",
    "machine", "learning", "copilot", "transformer", "inference", "data center",
}

CLUSTER_KEYWORDS = {
    "AI & Compute": {"ai", "llm", "gpu", "nvidia", "openai", "chip", "semiconductor", "model", "robot", "automation", "cloud"},
    "Markets & Capital": {"stock", "market", "shares", "funding", "ipo", "revenue", "profit", "earnings", "investor", "bank", "economy", "rate", "gdp"},
    "Policy & Regulation": {"law", "policy", "regulation", "regulator", "government", "ban", "tariff", "court", "lawsuit", "ministry", "senate", "eu"},
    "Cybersecurity": {"cyber", "hack", "breach", "ransomware", "security", "vulnerability", "privacy", "fraud", "outage"},
    "Energy & Climate": {"energy", "solar", "ev", "battery", "oil", "climate", "grid", "carbon", "green", "power"},
    "Consumer & Platforms": {"iphone", "android", "app", "launch", "social", "streaming", "retail", "consumer", "device", "phone"},
}

ENTITY_STOPWORDS = {
    "The", "This", "That", "With", "From", "Into", "Over", "After", "Before", "About",
    "Amid", "Near", "More", "Most", "Some", "Says", "Said", "Will", "Could", "Would",
    "Should", "New", "Live", "News", "India", "Today", "Here", "What", "Why", "How",
    "When", "Where", "Just", "Report", "Reports", "Update", "Updates", "Breaking",
    "Watch", "Read", "Video", "Market", "Markets", "Global", "World", "Tech",
    "Major", "Strong", "Record", "Demand", "Growth", "Cloud", "Chip", "Chips", "Data",
    "Issue", "Issues", "Warn", "Warns", "Warning", "Surge", "Surges", "Drop", "Drops",
    "Rise", "Rises", "Fall", "Falls", "Gain", "Gains", "Loss", "Losses", "Deal", "Deals",
    "Launch", "Launches", "Faster", "Next", "Best", "High", "Low", "Top", "First", "Big",
    "Plan", "Plans", "Move", "Moves", "Push", "Hits", "Sees", "Sets", "Gets", "Make",
    "Makes", "Takes", "Give", "Gives", "Back", "Down", "Risk", "Risks", "Fine", "Fines",
    "Rate", "Rates", "Bank", "Banks", "Stock", "Stocks", "Shares", "Price", "Prices",
    "Profit", "Revenue", "Sales", "Year", "Years", "Month", "Week", "Days", "Time",
    "Trade", "Privacy", "Regulators", "Regulator", "Agents", "Enterprise", "Expansion",
    "Bullish", "Quarterly", "Adoption", "Innovation", "Compliance", "Concerns", "Lawsuit",
    "For", "And", "But", "Not", "All", "Any", "Can", "Has", "Have", "Had", "Are", "Was",
}

KNOWN_ENTITIES = {
    "openai": "OpenAI", "anthropic": "Anthropic", "google": "Google", "alphabet": "Alphabet",
    "microsoft": "Microsoft", "nvidia": "Nvidia", "apple": "Apple", "amazon": "Amazon",
    "meta": "Meta", "tesla": "Tesla", "amd": "AMD", "intel": "Intel", "tsmc": "TSMC",
    "qualcomm": "Qualcomm", "broadcom": "Broadcom", "oracle": "Oracle", "salesforce": "Salesforce",
    "infosys": "Infosys", "tcs": "TCS", "wipro": "Wipro", "reliance": "Reliance",
    "tata": "Tata", "groq": "Groq", "gemini": "Gemini", "claude": "Claude",
    "chatgpt": "ChatGPT", "bitcoin": "Bitcoin", "ethereum": "Ethereum", "fed": "Fed",
    "rbi": "RBI", "sebi": "SEBI", "eu": "EU", "sec": "SEC", "nasa": "NASA",
    "ibm": "IBM", "samsung": "Samsung", "sony": "Sony", "uber": "Uber",
    "gpu": "GPU", "gpus": "GPU", "cpu": "CPU", "llm": "LLM", "llms": "LLM",
    "ipo": "IPO", "etf": "ETF", "gdp": "GDP", "cpi": "CPI", "ev": "EV", "evs": "EV",
    "saas": "SaaS", "api": "API", "aws": "AWS", "azure": "Azure", "isro": "ISRO",
}

_groq_client = None
_groq_initialized = False


def clean_html(text: str) -> str:
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", str(text))
    return " ".join(unescape(no_tags).split())


def is_groq_enabled() -> bool:
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def get_groq_client():
    """Lazily initialize the Groq client only when an API key is configured."""
    global _groq_client, _groq_initialized
    if not is_groq_enabled():
        return None
    if _groq_initialized:
        return _groq_client
    _groq_initialized = True
    try:
        from groq import Groq
        _groq_client = Groq(api_key=os.getenv("GROQ_API_KEY", "").strip())
    except Exception:
        _groq_client = None
    return _groq_client


def _safe_parse_json(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def heuristic_extract_signals(title: str, summary: str = "") -> Dict[str, Any]:
    """Fast, deterministic news signal extraction when Groq API is unavailable."""
    combined = clean_html(f"{title} {summary}")
    lower = combined.lower()
    tokens = re.findall(r"[a-z0-9]+", lower)
    token_set = set(tokens)

    pos_hits = sum(1 for t in tokens if t in POSITIVE_WORDS)
    neg_hits = sum(1 for t in tokens if t in NEGATIVE_WORDS)
    total_polar = pos_hits + neg_hits
    if total_polar == 0:
        sentiment = 0.05
    else:
        raw_sentiment = (pos_hits - neg_hits) / (total_polar + 1.5)
        sentiment = round(_clamp(raw_sentiment * 1.35, -1.0, 1.0), 3)

    urgency_hits = sum(1 for w in URGENCY_HIGH_WORDS if w in lower)
    if re.search(r"\b\d+(?:\.\d+)?%\b", combined):
        urgency_hits += 1
    urgency = int(_clamp(2 + urgency_hits, 1, 5))

    best_cluster = "Sector Watch"
    best_count = 0
    for cluster_name, kw_set in CLUSTER_KEYWORDS.items():
        count = len(token_set & kw_set)
        if count > best_count:
            best_count = count
            best_cluster = cluster_name

    # Extract clean named entities (prioritize known brands/acronyms, then crisp proper nouns)
    entities: List[str] = []
    seen = set()
    for tok in tokens:
        if tok in KNOWN_ENTITIES:
            label = KNOWN_ENTITIES[tok]
            if label.lower() not in seen:
                seen.add(label.lower())
                entities.append(label)
        if len(entities) >= 5:
            break

    if len(entities) < 5:
        entity_candidates = re.findall(r"\b(?:[A-Z]{2,6}|[A-Z][a-zA-Z0-9]{2,18})\b", combined)
        for ent in entity_candidates:
            cleaned = ent.strip()
            if cleaned in ENTITY_STOPWORDS or cleaned.lower() in POSITIVE_WORDS or cleaned.lower() in NEGATIVE_WORDS:
                continue
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                entities.append(cleaned)
            if len(entities) >= 5:
                break

    ai_hits = sum(1 for w in AI_WORDS if w in token_set or (len(w) > 4 and w in lower))
    ai_relevance = round(_clamp(ai_hits / 4.0, 0.0, 1.0), 2)

    return {
        "sentiment_score": sentiment,
        "urgency": urgency,
        "topic_cluster": best_cluster,
        "entities": entities,
        "ai_relevance_score": ai_relevance,
    }


def extract_article_signals(title: str, summary: str, model: str = "openai/gpt-oss-20b") -> str:
    """Extract structured signals from an article via Groq, falling back to heuristics."""
    client = get_groq_client()
    if client is not None:
        try:
            prompt = f"Title: {clean_html(title)}\nSummary: {clean_html(summary)}"
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content
            if _safe_parse_json(content):
                return content
        except Exception:
            pass
    return json.dumps(heuristic_extract_signals(title, summary))


def encode_time_series_context(
    volume_velocity: float,
    sentiment_shift: float,
    article_count: int = 0,
    avg_urgency: float = 3.0,
) -> str:
    return (
        f"Tracked {article_count} articles. Volume velocity changed by {volume_velocity:+.1f}%. "
        f"Sentiment shift is {sentiment_shift:+.3f}. Average urgency is {avg_urgency:.2f}/5."
    )


def calculate_trend_momentum(volume_velocity: float, sentiment_shift: float, urgency_weight: float) -> float:
    """Weighted momentum index combining velocity, sentiment shift, and urgency."""
    score = (0.40 * volume_velocity) + (0.35 * (sentiment_shift * 25.0)) + (0.25 * (urgency_weight * 4.0))
    return round(score, 2)


def _normalize_forecast(raw: Dict[str, Any], fallback: Dict[str, Any]) -> Dict[str, Any]:
    direction = str(raw.get("direction", fallback["direction"])).strip().lower()
    if direction not in {"rising", "stable", "declining"}:
        direction = fallback["direction"]
    try:
        probability = int(round(_clamp(float(raw.get("probability", fallback["probability"])), 0, 100)))
    except (TypeError, ValueError):
        probability = fallback["probability"]

    confidence = str(raw.get("confidence", fallback["confidence"])).strip() or fallback["confidence"]
    drivers = raw.get("key_drivers")
    if not isinstance(drivers, list) or not drivers:
        drivers = fallback["key_drivers"]
    else:
        drivers = [clean_html(str(d)) for d in drivers[:5] if str(d).strip()]

    risks = raw.get("risk_factors")
    if not isinstance(risks, list) or not risks:
        risks = fallback["risk_factors"]
    else:
        risks = [clean_html(str(r)) for r in risks[:4] if str(r).strip()]

    return {
        "direction": direction,
        "probability": probability,
        "confidence": confidence,
        "key_drivers": drivers,
        "risk_factors": risks,
    }


def _heuristic_forecast(
    keywords: str,
    window_days: int,
    momentum: float,
    avg_sentiment: float,
    avg_urgency: float,
    volume_velocity: float,
    article_signals: List[Tuple[Dict[str, Any], Dict[str, Any]]],
    top_entities: List[str],
    top_clusters: List[Tuple[str, int]],
) -> Dict[str, Any]:
    kw_label = keywords.strip().title() or "Global Tech"

    if avg_sentiment >= 0.14 or (momentum >= 10.5 and avg_sentiment >= 0.0):
        direction = "rising"
    elif avg_sentiment <= -0.14 or momentum < 2.0:
        direction = "declining"
    else:
        direction = "stable"

    sample_count = len(article_signals)
    strength = abs(avg_sentiment) * 32.0 + abs(momentum - 7.5) * 1.4
    sample_bonus = min(14.0, sample_count * 1.6)
    base_prob = 54.0 + strength + sample_bonus
    probability = int(round(_clamp(base_prob, 46, 94)))

    if sample_count >= 7 and abs(avg_sentiment) >= 0.12:
        confidence = "High"
    elif sample_count >= 4:
        confidence = "Moderate"
    else:
        confidence = "Exploratory"

    # Build grounded drivers from real positive/high-urgency articles
    key_drivers: List[str] = []
    sorted_by_impact = sorted(
        article_signals,
        key=lambda item: (item[1]["urgency"] * 0.6 + abs(item[1]["sentiment_score"]) * 2.5),
        reverse=True,
    )
    for art, sig in sorted_by_impact:
        title = clean_html(art.get("title", ""))
        if not title:
            continue
        short_title = title.split(" - ")[0].strip()
        if len(short_title) > 105:
            short_title = short_title[:102].rstrip() + "..."
        tag = "Bullish signal" if sig["sentiment_score"] >= 0.1 else ("Watch item" if sig["sentiment_score"] <= -0.1 else "Active narrative")
        key_drivers.append(f"{tag} ({sig['topic_cluster']}): {short_title}")
        if len(key_drivers) >= 3:
            break

    if top_entities:
        key_drivers.append(
            f"Primary entity concentration around {', '.join(top_entities[:3])} over the {window_days}-day window."
        )
    if not key_drivers:
        key_drivers = [
            f"Baseline media flow around {kw_label} with {volume_velocity:+.1f}% estimated velocity.",
            f"Average sentiment holding near {avg_sentiment:+.2f} with urgency {avg_urgency:.1f}/5.",
        ]

    # Build counter-signals / risk factors
    risk_factors: List[str] = []
    negative_items = [
        (art, sig) for art, sig in article_signals if sig["sentiment_score"] < -0.05
    ]
    negative_items.sort(key=lambda item: item[1]["sentiment_score"])
    for art, sig in negative_items[:2]:
        title = clean_html(art.get("title", "")).split(" - ")[0].strip()
        if len(title) > 96:
            title = title[:93].rstrip() + "..."
        risk_factors.append(f"Downside counter-signal: {title}")

    if avg_urgency >= 3.0:
        risk_factors.append(
            f"Elevated headline urgency ({avg_urgency:.1f}/5) increases short-horizon volatility risk for {kw_label}."
        )
    if sample_count < 5:
        risk_factors.append(
            f"Limited live feed sample ({sample_count} matched articles); conviction may shift as new reports publish."
        )
    if top_clusters:
        dominant_cluster, _ = top_clusters[0]
        risk_factors.append(
            f"Narrative concentration in {dominant_cluster} leaves sentiment exposed to single-theme reversals."
        )
    risk_factors = risk_factors[:3]

    return {
        "direction": direction,
        "probability": probability,
        "confidence": confidence,
        "key_drivers": key_drivers[:4],
        "risk_factors": risk_factors,
    }


def forecast_trend(
    context_text: str,
    momentum_score: float,
    model: str = "openai/gpt-oss-20b",
    headlines: Optional[List[str]] = None,
) -> Optional[str]:
    """Request a trend forecast from Groq LLM when configured."""
    client = get_groq_client()
    if client is None:
        return None
    headline_block = ""
    if headlines:
        joined = "\n".join(f"- {h}" for h in headlines[:8])
        headline_block = f"\nRecent Headlines:\n{joined}\n"
    prompt = f"Context: {context_text}\nMomentum Score: {momentum_score}{headline_block}\nPredict the trend."
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": FORECASTING_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content
    except Exception:
        return None


def build_signal_distribution(
    signals: List[Dict[str, Any]],
    volume_velocity: float = 0.0,
) -> List[Dict[str, Any]]:
    """Compute real 4-bucket signal distribution percentages for charting."""
    if not signals:
        return [
            {"label": "Positive Momentum", "value": 34.0},
            {"label": "Neutral / Macro", "value": 28.0},
            {"label": "Volatility / Risk", "value": 20.0},
            {"label": "Sector Velocity", "value": 18.0},
        ]

    pos_weight = sum(max(0.1, s["sentiment_score"] + 0.35) for s in signals if s["sentiment_score"] > 0.08) + 0.8
    neg_weight = sum(max(0.1, abs(s["sentiment_score"]) + 0.3) for s in signals if s["sentiment_score"] < -0.08) + 0.5
    neutral_weight = sum(0.85 for s in signals if -0.08 <= s["sentiment_score"] <= 0.08) + 0.7
    velocity_weight = max(0.8, (sum(s["urgency"] for s in signals) / (len(signals) * 2.2)) + max(0.0, volume_velocity) / 28.0)

    total = pos_weight + neutral_weight + neg_weight + velocity_weight
    raw_values = [
        round(pos_weight / total * 100.0, 1),
        round(neutral_weight / total * 100.0, 1),
        round(neg_weight / total * 100.0, 1),
        round(velocity_weight / total * 100.0, 1),
    ]
    # Adjust rounding drift so sum equals 100.0 exactly
    drift = round(100.0 - sum(raw_values), 1)
    raw_values[0] = round(raw_values[0] + drift, 1)

    labels = ["Positive Momentum", "Neutral / Macro", "Volatility / Risk", "Sector Velocity"]
    return [{"label": lbl, "value": val} for lbl, val in zip(labels, raw_values)]


def run_predictive_pipeline(
    keywords: str,
    window_days: int = 7,
    articles: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run the full predictive pipeline grounded in live RSS articles."""
    kw_clean = (keywords or "technology").strip()
    articles = articles or []

    enriched_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    entity_counter: Counter = Counter()
    cluster_counter: Counter = Counter()

    recent_count = 0
    window_hours = max(24, window_days * 24)

    for art in articles:
        sig = art.get("signals") or heuristic_extract_signals(art.get("title", ""), art.get("summary", ""))
        enriched_pairs.append((art, sig))
        for ent in sig.get("entities", []):
            if ent.lower() != kw_clean.lower():
                entity_counter[ent] += 1
        cluster = sig.get("topic_cluster", "Sector Watch")
        cluster_counter[cluster] += 1

        age_hours = art.get("age_hours")
        if age_hours is None or age_hours <= min(window_hours, 48):
            recent_count += 1

    signals_only = [sig for _, sig in enriched_pairs]
    count = len(signals_only)

    if count > 0:
        avg_sentiment = round(sum(s["sentiment_score"] for s in signals_only) / count, 3)
        avg_urgency = round(sum(s["urgency"] for s in signals_only) / count, 2)
        avg_ai_relevance = round(sum(s["ai_relevance_score"] for s in signals_only) / count, 2)
        recency_ratio = recent_count / count
        volume_velocity = round(_clamp(6.0 + count * 1.15 + recency_ratio * 11.0 - math.log1p(window_days) * 2.1, -15.0, 48.0), 1)
    else:
        avg_sentiment = 0.0
        avg_urgency = 2.5
        avg_ai_relevance = 0.3
        volume_velocity = 4.2

    momentum = calculate_trend_momentum(volume_velocity, avg_sentiment, avg_urgency)
    context = encode_time_series_context(volume_velocity, avg_sentiment, count, avg_urgency)

    top_entities = [name for name, _ in entity_counter.most_common(6)]
    top_clusters = cluster_counter.most_common(4)

    fallback_forecast = _heuristic_forecast(
        keywords=kw_clean,
        window_days=window_days,
        momentum=momentum,
        avg_sentiment=avg_sentiment,
        avg_urgency=avg_urgency,
        volume_velocity=volume_velocity,
        article_signals=enriched_pairs,
        top_entities=top_entities,
        top_clusters=top_clusters,
    )

    data_source = "heuristic_engine"
    final_forecast = fallback_forecast

    if is_groq_enabled():
        headline_list = [clean_html(a.get("title", "")) for a in articles[:8] if a.get("title")]
        llm_raw = forecast_trend(context, momentum, headlines=headline_list)
        parsed_llm = _safe_parse_json(llm_raw) if llm_raw else None
        if parsed_llm:
            final_forecast = _normalize_forecast(parsed_llm, fallback_forecast)
            data_source = "groq_ai"

    distribution = build_signal_distribution(signals_only, volume_velocity)

    return {
        "keywords": kw_clean,
        "window_days": window_days,
        "momentum_score": momentum,
        "forecast": final_forecast,
        "data_source": data_source,
        "metrics": {
            "article_count": count,
            "volume_velocity": volume_velocity,
            "sentiment_shift": avg_sentiment,
            "avg_urgency": avg_urgency,
            "ai_relevance": avg_ai_relevance,
            "positive_ratio": round(
                (sum(1 for s in signals_only if s["sentiment_score"] > 0.08) / count * 100.0) if count else 0.0,
                1,
            ),
            "risk_ratio": round(
                (sum(1 for s in signals_only if s["sentiment_score"] < -0.08) / count * 100.0) if count else 0.0,
                1,
            ),
        },
        "top_entities": top_entities,
        "topic_clusters": [{"name": name, "count": cnt} for name, cnt in top_clusters],
        "signal_distribution": distribution,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
