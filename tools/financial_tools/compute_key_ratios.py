from strands import tool,ToolContext

@tool(context=True)
def compute_key_ratios(ticker: str, tool_context: ToolContext) -> dict:
    """
    Calculate financial ratios using previously retrieved
    income statements, balance sheets and cash flow statements.

    Call this tool only after retrieving all three statements.

    Args:
        ticker: Stock ticker symbol, e.g. AAPL or MSFT.
    """

    income = tool_context.agent.state.get(
        f"income_statement_{ticker}"
    )

    balance = tool_context.agent.state.get(
        f"balance_sheet_statement_{ticker}"
    )

    cash_flow = tool_context.agent.state.get(
        f"cash_flow_statement_{ticker}"
    )

    if not income or not balance or not cash_flow:
        return {"error": "Required financial statements are missing"}

    def safe_divide(numerator, denominator):
        if numerator is None or denominator in (None, 0):
            return None
        return round(numerator / denominator, 4)

    balance_by_date = {row["date"]: row for row in balance}
    cash_flow_by_date = {row["date"]: row for row in cash_flow}

    ratios = {}

    for statement in income:
        date = statement["date"]

        bs = balance_by_date.get(date, {})
        cf = cash_flow_by_date.get(date, {})

        ratios[date] = {
            "gross_profit_margin": safe_divide(
                statement.get("grossProfit"),
                statement.get("revenue")
            ),
            "net_profit_margin": safe_divide(
                statement.get("netIncome"),
                statement.get("revenue")
            ),
            "current_ratio": safe_divide(
                bs.get("totalCurrentAssets"),
                bs.get("totalCurrentLiabilities")
            ),
            "debt_to_equity": safe_divide(
                bs.get("totalDebt"),
                bs.get("totalStockholdersEquity")
            ),
            "free_cash_flow_margin": safe_divide(
                cf.get("freeCashFlow"),
                statement.get("revenue")
            )
        }

    return {"ticker": ticker, "ratios": ratios}