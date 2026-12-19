import os
from dotenv import load_dotenv
from strands import tool, ToolContext
import requests


@tool(context=True)
def get_balance_sheet(ticker: str, tool_context: ToolContext) -> list:
    """
    Retrieve last three annual balance sheet statements
    from the public traded companies.

    Args:
        ticker: Stock ticker symbol, e.g. AAPL or MSFT.
    """

    # Check cache
    ticker = ticker.strip().upper()
    cache = tool_context.invocation_state["cache"]
    key = f"balance_sheet_statement_{ticker}"

    if key in cache:
        return cache[key]


    url = "https://financialmodelingprep.com/stable/balance-sheet-statement"

    params = {
        "symbol": ticker,
        "limit": 3,
        "apikey": os.environ["FMP_KEY"]
    }

    response = requests.get(url, params=params, timeout=10)

    if response.status_code != 200:
        raise RuntimeError(
            f"FMP request failed: {response.status_code}"
        )

    data = response.json()

    # Store in shared cache
    if data:
        cache[key] = data

    return data
