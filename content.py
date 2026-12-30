import re
from groq import Groq
import json

client = Groq()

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
Based on the trend summary of the past 7 days and today's news, think step-by-step and forecast the trend for the next 7 days as rising, stable, or declining. Mention counter-signals, and provide the final decision in JSON format:
{
  "direction": ("rising" | "stable" | "declining"),
  "probability": (int, 0 to 100),
  "confidence": (str),
  "key_drivers": (list of strings),
  "risk_factors": (list of strings)
}
"""

def extract_article_signals(title, summary, model="openai/gpt-oss-20b"):
    prompt = f"Title: {title}\nSummary: {summary}"
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1,
        response_format={"type": "json_object"}
    )
    return response.choices[0].message.content

def encode_time_series_context(volume_velocity, sentiment_shift):
    return f"Volume velocity changed by {volume_velocity}%. Sentiment shift is {sentiment_shift}."

def calculate_trend_momentum(volume_velocity, sentiment_shift, urgency_weight):
    return (0.40 * volume_velocity) + (0.35 * sentiment_shift) + (0.25 * urgency_weight)

def forecast_trend(context_text, momentum_score, model="openai/gpt-oss-20b"):
    prompt = f"Context: {context_text}\nMomentum Score: {momentum_score}\nPredict the trend."
    response = client.chat.completions.create(

        model=model,
        messages=[
            {"role": "system", "content": FORECASTING_PROMPT},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        response_format={"type": "json_object"}
    )
    return response.choices[0].message.content

def run_predictive_pipeline(keywords, window_days=7):
    mock_volume = 15.5
    mock_sentiment = 0.4
    context = encode_time_series_context(mock_volume, mock_sentiment)
    momentum = calculate_trend_momentum(mock_volume, mock_sentiment, 3)
    
    forecast_result = forecast_trend(context, momentum)
    return {
        "keywords": keywords,
        "window_days": window_days,
        "momentum_score": momentum,
        "forecast": json.loads(forecast_result)
    }
