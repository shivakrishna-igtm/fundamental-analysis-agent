import yfinance as yf
from statistics import median
from strands import tool, ToolContext


@tool(context=True)
def get_peer_multiples(
    ticker: str,
    peers: list[str],
    tool_context: ToolContext
) -> dict:
    """
    Compare a company's trailing price-to-earnings ratio
    against comparable publicly traded companies.

    Args:
        ticker: Target company ticker.
        peers: List of comparable company tickers.
    """

    ticker = ticker.strip().upper()

    peers = sorted({
        peer.strip().upper()
        for peer in peers
        if peer.strip() and peer.strip().upper() != ticker
    })[:5]

    cache = tool_context.invocation_state["cache"]
    key = f"peer_multiples_{ticker}_{','.join(peers)}"

    if key in cache:
        return cache[key]


    peer_ratios = {}

    company_info = yf.Ticker(ticker).info
    company_pe = company_info.get("trailingPE")

    for peer in peers:

        peer_info = yf.Ticker(peer).info

        pe_ratio = peer_info.get("trailingPE")

        if pe_ratio and pe_ratio > 0:
            peer_ratios[peer] = round(pe_ratio, 2)

    if not peer_ratios:
        return {"error": "Peer valuation data unavailable"}

    result = {
        "ticker": ticker,
        "company_pe": company_pe,
        "peer_pe_ratios": peer_ratios,
        "median_peer_pe": round(
            median(peer_ratios.values()), 2
        )
    }

    cache[key] = result

    return result