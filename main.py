import base64
import io
import matplotlib.pyplot as plt
from flask import Flask, jsonify, request
from flask_cors import CORS
import feedparser
import re
from html import unescape
from content import run_predictive_pipeline

# 1. முதலில் app-ஐ உருவாக்க வேண்டும்
app = Flask(__name__)
CORS(app)

def clean_html(text: str) -> str:
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", text)
    return " ".join(unescape(no_tags).split())

# 2. routes-களை app-க்குக் கீழே வரையறுக்கவும்
@app.route('/news', methods=['GET'])
def get_news():
    rss_url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
    feed = feedparser.parse(rss_url)

    target_topic = request.args.get('topic', 'technology').strip().lower()
    articles = []
    for entry in feed.entries[:10]:
        title = entry.get('title', '')
        summary = clean_html(entry.get('summary', ''))
        if target_topic and target_topic not in f"{title} {summary}".lower():
            continue
        articles.append({
            'title': title,
            'summary': summary,
            'link': entry.get('link'),
            'published': entry.get('published'),
        })

    return jsonify(articles)

@app.route('/api/trends', methods=['GET'])
def get_trends():
    keywords = request.args.get('keywords', 'technology')
    window_days = int(request.args.get('window_days', 7))
    trends_data = run_predictive_pipeline(keywords, window_days)
    return jsonify(trends_data)

@app.route('/api/chart', methods=['GET'])
def get_chart():
    labels = ['Positive Momentum', 'Market Volatility', 'Macro Factors', 'Sector Rotation']
    sizes = [40, 25, 20, 15]
    colors = ['#38BDF8', '#F59E0B', '#10B981', '#8B5CF6']
    
    plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
    plt.rcParams['axes.edgecolor'] = '#334155'
    plt.rcParams['axes.linewidth'] = 0.8

    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw=dict(aspect="equal"))
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct='%1.1f%%',
        startangle=140, pctdistance=0.75,
        textprops=dict(color='#F1F5F9', fontsize=11, weight='bold'),
        wedgeprops=dict(width=0.4, edgecolor='#07090E', linewidth=3)
    )
    
    for autotext in autotexts:
        autotext.set_color('#07090E')
        autotext.set_weight('bold')
        autotext.set_fontsize(10)
        
    ax.set_title('Market Signal Distribution', color='#F59E0B', fontsize=16, pad=25, weight='bold')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', transparent=True, bbox_inches='tight', dpi=150)
    buf.seek(0)
    plt.close(fig)
    
    img_data = base64.b64encode(buf.read()).decode('utf-8')
    return jsonify({"chart": f"data:image/png;base64,{img_data}"})

@app.route('/')
def home():
    return jsonify({
        "status": "ok",
        "example": "/news?topic=international",
        "trends": "/api/trends?keywords=technology",
        "chart": "/api/chart"
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)
