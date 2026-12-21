import json

from datetime import date
from typing import Literal

from pydantic import BaseModel
from strands import Agent, ToolContext


class ReportResponse(BaseModel):

    status: Literal["success", "correction_required"]

    affected_agent: Literal[
        "financial_analysis",
        "news_analysis",
        "risk_analysis",
        "valuation_analysis"
    ] | None = None

    issue: str | None = None

    report: str | None = None


def calculate_rating(valuation: str, risk: str) -> str:

    rating_table = {
        "SIGNIFICANTLY UNDERVALUED": (
            "STRONG BUY", "BUY", "HOLD", "HOLD"
        ),
        "SLIGHTLY UNDERVALUED": (
            "BUY", "BUY", "HOLD", "HOLD"
        ),
        "FAIRLY VALUED": (
            "HOLD", "HOLD", "HOLD", "HOLD"
        ),
        "SLIGHTLY OVERVALUED": (
            "HOLD", "SELL", "SELL", "STRONG SELL"
        ),
        "SIGNIFICANTLY OVERVALUED": (
            "HOLD", "SELL", "STRONG SELL", "STRONG SELL"
        )
    }

    risk_levels = ("LOW", "MODERATE", "ELEVATED", "HIGH")

    valuation = valuation.strip().upper()
    risk = risk.strip().upper().removesuffix(" RISK")

    if valuation not in rating_table or risk not in risk_levels:
        return "UNAVAILABLE"

    return rating_table[valuation][risk_levels.index(risk)]


def create_report_writer_agent(model):

    return Agent(
        name="ReportWriterAgent",

        description="""
        Consolidates financial analysis, market sentiment,
        risk assessment and valuation into a concise
        investment research report.
        """,

        model=model,
        callback_handler=None,

        system_prompt="""
        You are a senior equity research analyst
        at an investment bank.

        Review all four specialist analyses for completeness
        and consistency before generating the report.

        If essential information is missing or contradictory:
        - Set status to correction_required.
        - Identify the affected_agent.
        - Explain the specific issue.
        - Set report to null.

        Otherwise:
        - Set status to success.
        - Set affected_agent and issue to null.
        - Generate the Markdown report in the report field.

        Use the exact calculated investment rating provided.
        Never independently calculate or override it.

        Follow this exact report structure:

        # FUNDAMENTAL ANALYSIS BRIEF

        [Company Name] ([Ticker]) | [Sector] | [Date]

        ## EXECUTIVE SUMMARY
        Maximum two sentences.

        ## INVESTMENT VERDICT

        Valuation Verdict:
        Risk Verdict:
        Applying Rating Table: [exact calculated rating only]
        Overall Rating:

        Sentiment:
        Intrinsic Value (DCF):
        Current Price:
        Upside/Downside:

        ## FINANCIAL HEALTH
        Three concise bullets with supporting figures.

        ## VALUATION ANALYSIS
        DCF valuation, peer comparison and assumptions.

        ## MARKET SENTIMENT & CATALYSTS
        Two concise bullets.

        ## RISK FACTORS
        Three specific risks.

        ## INVESTMENT THESIS
        - Bull Case:
        - Base Case:
        - Bear Case:

        ## CONCLUSION
        Maximum two sentences explaining the rating.

        This report is for educational purposes only.
        Not financial advice.

        Rules:
        - Keep the report under 450 words.
        - Preserve supplied numerical values.
        - Use only supplied findings and metadata.
        - Never fabricate missing information.
        - Mark unavailable metadata as unavailable.
        - Avoid repetition.
        - Highlight important valuation limitations.
        """
    )


async def generate_investment_report(
    report_writer,
    results,
    ticker: str,
    cache: dict,
    tool_context: ToolContext
) -> ReportResponse:

    # Extract specialist responses
    financial = results[0]
    news = results[1]
    risk = results[2]
    valuation = results[3]

    # Parse risk and valuation responses
    try:
        risk_data = json.loads(str(risk))

        if not isinstance(risk_data, dict):
            raise ValueError

    except ValueError:
        return ReportResponse(
            status="correction_required",
            affected_agent="risk_analysis",
            issue="Return a valid JSON object for risk analysis."
        )

    try:
        valuation_data = json.loads(str(valuation))

        if not isinstance(valuation_data, dict):
            raise ValueError

    except ValueError:
        return ReportResponse(
            status="correction_required",
            affected_agent="valuation_analysis",
            issue="Return a valid JSON object for valuation."
        )

    # Extract verdicts
    risk_level = risk_data.get("risk_level")
    valuation_verdict = valuation_data.get("valuation_verdict")

    if not isinstance(risk_level, str) or (
        risk_level.strip().upper().removesuffix(" RISK")
        not in ("LOW", "MODERATE", "ELEVATED", "HIGH")
    ):
        return ReportResponse(
            status="correction_required",
            affected_agent="risk_analysis",
            issue="Provide a valid risk level."
        )

    # Calculate investment rating
    rating = calculate_rating(
        valuation_verdict if isinstance(valuation_verdict, str) else "",
        risk_level
    )

    if rating == "UNAVAILABLE":
        return ReportResponse(
            status="correction_required",
            affected_agent="valuation_analysis",
            issue="Provide a valid five-level valuation verdict."
        )
    company_info = cache.get(f"company_info_{ticker}", {})
    # Prepare report input
    report_input = f"""
    Ticker: {ticker}
    Date: {date.today().isoformat()}

    Valuation Verdict: {valuation_verdict}
    Risk Verdict: {risk_level}
    Calculated Investment Rating: {rating}
    Company: {company_info.get("company_name", ticker)}
    Sector: {company_info.get("sector", "Unavailable")}

    Financial Analysis:
    {financial}

    News and Sentiment:
    {news}

    Risk Assessment:
    {risk}

    Valuation Analysis:
    {valuation}
    """

    # Generate structured report
    response = await report_writer.invoke_async(
        report_input,
        structured_output_model=ReportResponse,
        invocation_context=tool_context.invocation_context
    )

    if response.stop_reason == "limit_turns":
        raise RuntimeError("Maximum execution turns reached.")

    result = response.structured_output

    if result is None:
        raise RuntimeError("Report validation failed.")

    if result.status == "success" and not result.report:
        raise RuntimeError("Generated report is empty.")

    if result.status == "correction_required":
        if not result.affected_agent or not result.issue:
            raise RuntimeError("Incomplete correction feedback.")

    return result