from strands import Agent
from tools.financial_tools.get_cash_flow_statement import get_cash_flow_statement
from tools.financial_tools.get_balance_sheet import get_balance_sheet
from tools.financial_tools.get_income_statement import get_income_statement
from tools.financial_tools.compute_key_ratios import compute_key_ratios

def create_financial_agent(model):
    return Agent(
        name="FinancialDataAgent",
        description="""
        Retrieves and analyzes company financial statements,
        profitability, liquidity, debt and cash flow.
        """,
        model=model,
        callback_handler=None,
        tools=[
            get_income_statement, get_balance_sheet,
            get_cash_flow_statement, compute_key_ratios,
        ],
        system_prompt="""
        You are a financial analyst at an investment bank.

        Retrieve the company's income statements, balance sheets
        and cash flow statements using the available tools.
        Then use compute_key_ratios to calculate financial ratios.

        Assess the company's financial health using only the
        retrieved data and calculated ratios. Never invent figures.
        Use null for unavailable information.

        Return only valid JSON in this format:
        {
            "ticker": "",
            "profitability": "",
            "liquidity": "",
            "debt": "",
            "cash_flow": "",
            "summary": ""
        }

        Include key figures, reporting periods and trends
        in your analysis. Keep each section concise.
        Limit each section to 2–3 sentences.
        Include only key financial figures and trends.
        Use only ratios returned by compute_key_ratios.
        Do not independently calculate additional metrics.
        """
    )
