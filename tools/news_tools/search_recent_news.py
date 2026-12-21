import requests
import yfinance as yf
import xml.etree.ElementTree as ET

from strands import tool, ToolContext


@tool(context=True)
def search_recent_news(ticker: str, tool_context: ToolContext) -> list:
    """
    Retrieve recent company-specific financial news
    from Google News RSS.

    Args:
        ticker: Company stock symbol, e.g. AAPL or MSFT.
    """

    ticker = ticker.strip().upper()
    cache = tool_context.invocation_state["cache"]
    key = f"recent_news_{ticker}"

    if key in cache:
        return cache[key]

    info = yf.Ticker(ticker).info

    company_name = info.get("longName") or ticker

    cache[f"company_info_{ticker}"] = {
        "company_name": company_name,
        "sector": info.get("sector") or "Unavailable"
    }

    url = "https://news.google.com/rss/search"

    params = {
        "q": f'("{company_name}" OR "{ticker}") when:7d',
        "hl": "en-US",
        "gl": "US",
        "ceid": "US:en"
    }

    response = requests.get(url, params=params, timeout=10)

    if response.status_code != 200:
        raise RuntimeError(
            f"Google News request failed: {response.status_code}"
        )

    root = ET.fromstring(response.content)

    articles = []

    for item in root.findall(".//item"):

        title = item.findtext("title")
        source = item.findtext("source")

        if not title:
            continue

        if source:
            title = title.removesuffix(f" - {source}")

        articles.append({
            "title": title,
            "published_date": item.findtext("pubDate"),
            "source": source,
            "url": item.findtext("link")
        })

        if len(articles) == 10:
            break

    if articles:
        cache[key] = articles

    return articles