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

    articles = tool_context.agent.state.get(
        f"recent_news_{ticker}"
    )

    if not articles:
        return []

    headlines = [
        article["title"] for article in articles
        if article.get("title")
    ]

    if not headlines:
        return []

    results = finbert(headlines, top_k=None, truncation=True)

    sentiments = []

    for headline, scores in zip(headlines, results):

        prediction = max(scores, key=lambda x: x["score"])

        sentiments.append({
            "headline": headline,
            "sentiment": prediction["label"],
            "confidence": round(prediction["score"], 4)
        })

    return sentiments