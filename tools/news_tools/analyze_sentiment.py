from transformers import pipeline
from strands import tool, ToolContext


finbert = pipeline(
    "text-classification",
    model="ProsusAI/finbert",
    device="cpu"
)


@tool(context=True)
def analyze_sentiment(ticker: str, tool_context: ToolContext) -> list:
    """
    Analyze financial sentiment of previously retrieved
    news headlines using FinBERT.

    Args:
        ticker: Stock ticker symbol, e.g. AAPL or MSFT.
    """

    # Check cache
    ticker = ticker.strip().upper()
    cache = tool_context.invocation_state["cache"]
    key = f"sentiment_{ticker}"

    if key in cache:
        return cache[key]


    # Retrieve news from shared cache
    articles = cache.get(f"recent_news_{ticker}")

    if not articles:
        return []

    headlines = [
        article["title"] for article in articles
        if article.get("title")
    ]

    if not headlines:
        return []

    results = finbert(
        headlines,
        top_k=None,
        truncation=True
    )

    sentiments = []

    for headline, scores in zip(headlines, results):

        prediction = max(
            scores,
            key=lambda x: x["score"]
        )

        sentiments.append({
            "headline": headline,
            "sentiment": prediction["label"],
            "confidence": round(prediction["score"], 4)
        })

    # Store FinBERT predictions in shared cache
    if sentiments:
        cache[key] = sentiments

    return sentiments