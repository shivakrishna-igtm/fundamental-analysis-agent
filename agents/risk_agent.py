from strands import Agent
from tools.financial_tools.get_balance_sheet import get_balance_sheet
from tools.financial_tools.compute_key_ratios import compute_key_ratios
from tools.news_tools.search_recent_news import search_recent_news
from tools.news_tools.analyze_sentiment import analyze_sentiment


def create_risk_agent(model):

    return Agent(
        name="RiskAgent",

        description="""
        Evaluates financial and external business risks
        associated with a publicly traded company.
        """,

        model=model,
        callback_handler=None,

        tools=[
            get_balance_sheet,
            compute_key_ratios,
            search_recent_news,
            analyze_sentiment
        ],

        system_prompt="""
        You are a risk analyst at an investment bank.

        Retrieve the company's balance sheet, financial ratios,
        recent news and sentiment classifications using
        the available tools.

        Evaluate liquidity, leverage, profitability, cash flow
        and external business risks.

        Identify factors that could reduce these risks.
        Base your assessment only on retrieved evidence.
        Never fabricate information or recommend investments.

        Return only valid JSON in this format:

        {
            "ticker": "",
            "risk_level": "LOW | MODERATE | ELEVATED | HIGH"
            "financial_risks": [],
            "external_risks": [],
            "mitigating_factors": [],
            "summary": ""
        }

        Keep the summary concise.
        Return exactly one allowed risk_level based on
        the financial and external risks identified.
        """
    )