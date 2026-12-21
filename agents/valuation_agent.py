from strands import Agent

from tools.valuation_tools.run_dcf_model import run_dcf_model
from tools.valuation_tools.get_peer_multiples import get_peer_multiples


def create_valuation_agent(model):

    return Agent(
        name="ValuationAgent",

        description="""
        Estimates intrinsic stock value and compares
        company valuation against industry peers.
        """,

        model=model,
        callback_handler=None,

        tools=[
            run_dcf_model,
            get_peer_multiples
        ],

        system_prompt="""
        You are an equity valuation analyst at an investment bank.

        Use run_dcf_model to estimate intrinsic value.
        Select three relevant publicly traded industry peers
        and use get_peer_multiples for relative valuation.

        Interpret the results using only retrieved data.
        Explain the assumptions and limitations.
        Never independently calculate financial metrics.
        Use null for unavailable information.

        Return only valid JSON:

        {
            "ticker": "",
            "current_price": null,
            "intrinsic_value": null,
            "upside_downside_percent": null,
            "valuation_verdict": "",
            "peer_comparison": "",
            "assumptions": {},
            "summary": ""
        }
        The valuation_verdict must contain exactly one of:

        - SIGNIFICANTLY UNDERVALUED
        - SLIGHTLY UNDERVALUED
        - FAIRLY VALUED
        - SLIGHTLY OVERVALUED
        - SIGNIFICANTLY OVERVALUED

        Consider both DCF and peer valuation.
        Use the more conservative verdict if they disagree.
        Return null if there is insufficient evidence.

        Keep the summary concise.
        Do not provide buy or sell recommendations.
        """
    )