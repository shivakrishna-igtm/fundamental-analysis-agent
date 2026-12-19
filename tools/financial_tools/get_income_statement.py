import os
from dotenv import load_dotenv
from strands import tool, ToolContext
import requests

@tool(context=True)
def get_income_statement(ticker : str,tool_context: ToolContext ) -> list:
    """
    Retrieve last three annual income statements 
    for a public traded company

    Args:
        ticker: Stock ticker symbol, e.g. AAPL or MSFT.

    """
    url = "https://financialmodelingprep.com/stable/income-statement"

    params={
        "symbol": ticker,
        "limit":3,
        "apikey": os.environ["FMP_KEY"]
    }
    response = requests.get(url, params=params, timeout=10)
    if response.status_code != 200:
        raise RuntimeError(f"FMP request failed: {response.status_code}")

    data = response.json()

    tool_context.agent.state.set(
        f"income_statement_{ticker}", data
    )

    return data
