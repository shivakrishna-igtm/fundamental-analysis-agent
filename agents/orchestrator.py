import asyncio
from strands import Agent, tool, ToolContext

from agents.financial_data_agent import create_financial_agent
from agents.news_sentiment_agent import create_news_sentiment_agent
from agents.risk_agent import create_risk_agent
from agents.valuation_agent import create_valuation_agent
from agents.report_writer_agent import (
    create_report_writer_agent,
    generate_investment_report
)




def create_orchestrator_agent(model, cache):

    financial_agent = create_financial_agent(model)
    news_agent = create_news_sentiment_agent(model)
    risk_agent = create_risk_agent(model)
    valuation_agent = create_valuation_agent(model)
    report_writer = create_report_writer_agent(model)

    tasks = {}

    async def execute_agent(name, agent, ticker, invocation_context, force_refresh: bool= False, feedback:str = ""):

    
        key = (name, ticker)

        if key not in tasks or force_refresh:
            tasks[key] = asyncio.create_task(
                agent.invoke_async(
                    f"Analyze {ticker}. {feedback}",
                    invocation_state={"cache": cache},
                    invocation_context=invocation_context
                )
            )

        return str(await tasks[key])

    @tool(context=True)
    async def financial_analysis(
        ticker: str,
        tool_context: ToolContext,
        force_refresh: bool = False,
        feedback: str = ""
        ) -> str:
        """Analyze profitability, liquidity, debt and cash flow."""

        return await execute_agent(
            "financial", financial_agent, ticker, tool_context.invocation_context, force_refresh, feedback
        )
    

    @tool(context=True)
    async def news_analysis(
        ticker: str,
        tool_context: ToolContext,
        force_refresh: bool = False,
        feedback: str = ""
    ) -> str:
        """Retrieve recent news and analyze sentiment."""

        return await execute_agent(
            "news",
            news_agent,
            ticker,
            tool_context.invocation_context,
            force_refresh,
            feedback
        )

    @tool(context=True)
    async def risk_analysis(
        ticker: str,
        tool_context: ToolContext,
        force_refresh: bool = False,
        feedback: str = ""
    ) -> str:
        """Evaluate financial and external risks."""

        context = tool_context.invocation_context

        await asyncio.gather(
            execute_agent("financial", financial_agent, ticker, context),
            execute_agent("news", news_agent, ticker, context)
        )

        return await execute_agent(
            "risk", risk_agent, ticker, context,
            force_refresh, feedback
        )

    @tool(context=True)
    async def valuation_analysis(
        ticker: str,
        tool_context: ToolContext,
        force_refresh: bool = False,
        feedback: str = ""
    ) -> str:
        """Estimate intrinsic value and peer valuation."""

        context = tool_context.invocation_context

        await execute_agent(
            "financial", financial_agent, ticker, context
        )

        return await execute_agent(
            "valuation", valuation_agent, ticker, context,
            force_refresh, feedback
        )

    @tool(context=True)
    async def generate_report(
        ticker: str,
        tool_context: ToolContext
    ) -> str:
        """Generate the final investment research report."""

        required = ["financial", "news", "risk", "valuation"]

        missing = [
            name for name in required
            if (name, ticker) not in tasks
        ]

        if missing:
            return f"Missing analyses: {missing}"

        results = await asyncio.gather(
            *(tasks[(name, ticker)] for name in required)
        )

        result = await generate_investment_report(
            report_writer,
            results,
            ticker,
            cache,
            tool_context
        )

        if result.status == "correction_required":
            return result.model_dump_json()

        cache["final_report"] = result.report

        return "Report generated successfully."

    return Agent(
        name="OrchestratorAgent",
        model=model,

        tools=[
            financial_analysis,
            news_analysis,
            risk_analysis,
            valuation_analysis,
            generate_report
        ],
        callback_handler=None,
        system_prompt="""
        You are the Director of Equity Research.

        Understand the user's request and delegate work
        to the appropriate specialist agents.

        For comprehensive analysis, request financial,
        news, risk and valuation analyses in parallel.

        Review their findings before requesting
        the final investment report.

        For specific questions, invoke only the
        necessary specialists.

        Never fabricate financial information.
        Return the generated final report unchanged.
        
        If an analysis requires correction, invoke the affected
        specialist with force_refresh=True and provide specific
        feedback describing the issue.

        After correction, request report generation again.
        If an analysis requires correction, invoke the affected
        specialist with force_refresh=True and provide specific
        feedback describing the issue.

        After correction, request report generation again.
        """
    )