import yfinance as yf
from strands import tool, ToolContext


@tool(context=True)
def run_dcf_model(ticker: str, tool_context: ToolContext) -> dict:
    """
    Estimate a company's intrinsic value using
    discounted cash flow analysis.

    Args:
        ticker: Stock ticker symbol, e.g. AAPL or MSFT.
    """

    ticker = ticker.strip().upper()
    cache = tool_context.invocation_state["cache"]
    key = f"dcf_{ticker}"

    if key in cache:
        return cache[key]

    income = cache.get(f"income_statement_{ticker}")
    balance = cache.get(f"balance_sheet_statement_{ticker}")
    cash_flow = cache.get(f"cash_flow_statement_{ticker}")

    if not income or not balance or not cash_flow:
        return {"error": "Financial statements unavailable"}

    # Select the latest common reporting date
    income_by_date = {row["date"]: row for row in income}
    balance_by_date = {row["date"]: row for row in balance}
    cash_by_date = {row["date"]: row for row in cash_flow}

    dates = income_by_date.keys() & balance_by_date.keys() & cash_by_date.keys()

    if not dates:
        return {"error": "No matching reporting periods"}

    date = max(dates)

    inc = income_by_date[date]
    bs = balance_by_date[date]
    cf = cash_by_date[date]

    # Illustrative valuation assumptions
    discount_rate = 0.10
    growth_rate = 0.05
    terminal_growth = 0.025
    projection_years = 5
    tax_rate = 0.25

    # Calculate free cash flow to the firm
    try:
        free_cash_flow = (
            inc["operatingIncome"] * (1 - tax_rate)
            + cf["depreciationAndAmortization"]
            - abs(cf["capitalExpenditure"])
            + cf["changeInWorkingCapital"]
        )

        cash = bs["cashAndCashEquivalents"]
        debt = bs["totalDebt"]

    except (KeyError, TypeError):
        return {"error": "Required DCF inputs unavailable"}

    if free_cash_flow <= 0:
        return {"error": "Positive cash flow required for this model"}

    # Retrieve market information
    stock = yf.Ticker(ticker)
    info = stock.info

    current_price = info.get("currentPrice")
    shares = info.get("sharesOutstanding")

    if not current_price or not shares:
        return {"error": "Market data unavailable"}

    if inc.get("reportedCurrency") != info.get("currency"):
        return {"error": "Currency mismatch"}

    # Project and discount future cash flows
    present_value = 0

    for year in range(1, projection_years + 1):

        projected_cash_flow = (
            free_cash_flow * (1 + growth_rate) ** year
        )

        present_value += (
            projected_cash_flow / (1 + discount_rate) ** year
        )

    # Calculate terminal value
    terminal_value = (
        projected_cash_flow * (1 + terminal_growth)
        / (discount_rate - terminal_growth)
    )

    discounted_terminal_value = (
        terminal_value / (1 + discount_rate) ** projection_years
    )

    enterprise_value = present_value + discounted_terminal_value

    equity_value = enterprise_value + cash - debt

    intrinsic_value = equity_value / shares

    upside_downside = (
        (intrinsic_value - current_price) / current_price
    ) * 100

    result = {
        "ticker": ticker,
        "reporting_date": date,
        "currency": info.get("currency"),
        "current_price": round(current_price, 2),
        "intrinsic_value": round(intrinsic_value, 2),
        "upside_downside_percent": round(upside_downside, 2),
        "assumptions": {
            "discount_rate": discount_rate,
            "growth_rate": growth_rate,
            "terminal_growth": terminal_growth,
            "tax_rate": tax_rate,
            "projection_years": projection_years
        }
    }

    cache[key] = result

    return result