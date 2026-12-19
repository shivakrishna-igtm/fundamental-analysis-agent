import yfinance as yf
from strands import tool, ToolContext


@tool(context=True)
def search_recent_news(ticker: str, tool_context: ToolContext) -> list:
    """
    Retrieve recent company-specific financial news,
    including headlines, summaries, sources and publication dates.

    Args:
        ticker: Stock ticker symbol, e.g. AAPL or MSFT.
    """

    # Check cache
    ticker = ticker.strip().upper()
    cache = tool_context.invocation_state["cache"]
    key = f"recent_news_{ticker}"

    if key in cache:
        return cache[key]


    stock = yf.Ticker(ticker)
    news = stock.get_news(count=10, tab="news")

    articles = []

    for article in news:
        content = article.get("content", {})

        articles.append({
            "title": content.get("title"),
            "summary": content.get("summary"),
            "published_date": content.get("pubDate"),
            "source": (content.get("provider") or {}).get(
                "displayName"
            ),
            "url": (content.get("canonicalUrl") or {}).get(
                "url"
            )
        })

    # Store articles in shared cache
    if articles:
        cache[key] = articles

    return articles