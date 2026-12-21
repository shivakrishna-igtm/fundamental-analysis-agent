import xml.etree.ElementTree as ET

import requests
import yfinance as yf
from strands import ToolContext, tool


@tool(context=True)
def search_recent_news(ticker: str, tool_context: ToolContext) -> list:
    """Retrieve up to ten Google News headlines for a stock ticker over seven days."""
    ticker = ticker.strip().upper()
    cache = tool_context.invocation_state["cache"]
    key = f"recent_news_{ticker}"
    if key in cache:
        return cache[key]

    info = yf.Ticker(ticker).info or {}
    company = info.get("longName") or ticker
    cache[f"company_info_{ticker}"] = {
        "company_name": company,
        "sector": info.get("sector") or "Unavailable",
    }

    response = requests.get(
        "https://news.google.com/rss/search",
        params={
            "q": f'("{company}" OR "{ticker}") when:7d',
            "hl": "en-US",
            "gl": "US",
            "ceid": "US:en",
        },
        timeout=10,
    )
    response.raise_for_status()
    articles = []
    for item in ET.fromstring(response.content).findall(".//item"):
        title = item.findtext("title") or ""
        source = item.findtext("source")
        if source:
            title = title.removesuffix(f" - {source}")
        if not title.strip():
            continue
        articles.append({
            "title": title.strip(),
            "published_date": item.findtext("pubDate"),
            "source": source,
            "url": item.findtext("link"),
        })
        if len(articles) == 10:
            break

    cache[key] = articles
    return articles
