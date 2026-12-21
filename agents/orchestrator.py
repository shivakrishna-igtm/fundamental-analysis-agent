import asyncio

from strands import Agent, ToolContext, tool

from agents.financial_data_agent import create_financial_agent
from agents.news_sentiment_agent import create_news_sentiment_agent
from agents.report_writer_agent import create_report_writer_agent, generate_investment_report
from agents.risk_agent import create_risk_agent
from agents.valuation_agent import create_valuation_agent


def create_orchestrator_agent(model, cache):
    """Build a supervisor with one set of specialists per single-ticker request."""
    agents = {
        "financial": create_financial_agent(model),
        "news": create_news_sentiment_agent(model),
        "risk": create_risk_agent(model),
        "valuation": create_valuation_agent(model),
    }
    report_writer = create_report_writer_agent(model)
    tasks = {}

    async def execute_agent(name, ticker, context, force_refresh=False, feedback=""):
        ticker = ticker.strip().upper()
        key = (name, ticker)
        if key not in tasks or (force_refresh and tasks[key].done()):
            cache.pop("final_report", None)
            tasks[key] = asyncio.create_task(
                agents[name].invoke_async(
                    f"Analyze {ticker}. {feedback}",
                    invocation_state={"cache": cache},
                    invocation_context=context,
                )
            )
        result = await tasks[key]
        if result.stop_reason == "limit_turns":
            raise RuntimeError("Shared turn limit reached.")
        return str(result)

    @tool(context=True)
    async def financial_analysis(
        ticker: str, tool_context: ToolContext, force_refresh: bool = False, feedback: str = ""
    ) -> str:
        """Assess profitability, liquidity, debt and cash flow for the ticker."""
        return await execute_agent(
            "financial", ticker, tool_context.invocation_context, force_refresh, feedback
        )

    @tool(context=True)
    async def news_analysis(
        ticker: str, tool_context: ToolContext, force_refresh: bool = False, feedback: str = ""
    ) -> str:
        """Review recent headlines and FinBERT sentiment for the ticker."""
        return await execute_agent(
            "news", ticker, tool_context.invocation_context, force_refresh, feedback
        )

    @tool(context=True)
    async def risk_analysis(
        ticker: str, tool_context: ToolContext, force_refresh: bool = False, feedback: str = ""
    ) -> str:
        """Assess risks after the financial and news tasks finish."""
        context = tool_context.invocation_context
        await asyncio.gather(
            execute_agent("financial", ticker, context),
            execute_agent("news", ticker, context),
        )
        return await execute_agent("risk", ticker, context, force_refresh, feedback)

    @tool(context=True)
    async def valuation_analysis(
        ticker: str, tool_context: ToolContext, force_refresh: bool = False, feedback: str = ""
    ) -> str:
        """Estimate intrinsic value and compare peers after financial analysis."""
        context = tool_context.invocation_context
        await execute_agent("financial", ticker, context)
        return await execute_agent("valuation", ticker, context, force_refresh, feedback)

    @tool(context=True)
    async def generate_report(ticker: str, tool_context: ToolContext) -> str:
        """Review all four results and produce a Markdown research brief."""
        ticker = ticker.strip().upper()
        required = ("financial", "news", "risk", "valuation")
        missing = [name for name in required if (name, ticker) not in tasks]
        if missing:
            return f"Missing analyses: {missing}"

        results = await asyncio.gather(*(tasks[(name, ticker)] for name in required))
        if any(result.stop_reason == "limit_turns" for result in results):
            return "Turn limit reached. Stop for human review."
        result = await generate_investment_report(
            report_writer, results, ticker, tool_context, cache
        )
        if result.status == "correction_required":
            return result.model_dump_json()
        cache["final_report"] = result.report
        return "Report generated successfully."

    return Agent(
        name="OrchestratorAgent",
        model=model,
        callback_handler=None,
        tools=[financial_analysis, news_analysis, risk_analysis, valuation_analysis, generate_report],
        system_prompt="""
        Coordinate one equity research request. Keep the requested ticker fixed.
        For a full brief request financial, news, risk and valuation together.
        Review the findings before calling generate_report in a separate turn.
        If a correction is needed, call the affected specialist with
        force_refresh=True and specific feedback. Revisit dependent analyses
        if affected, then request the report again. Never invent missing data.
        If evidence remains unavailable, stop for human review.
        After successful generation reply only DONE. Do not rewrite the report.
        """,
    )
