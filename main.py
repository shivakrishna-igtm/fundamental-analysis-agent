import asyncio
import os
import sys

from dotenv import load_dotenv
from strands.models.openai import OpenAIModel

from agents.orchestrator import create_orchestrator_agent


async def analyze_company(ticker: str):
    load_dotenv()
    model = OpenAIModel(
        client_args={
            "api_key": os.environ["OPENROUTER_API_KEY"],
            "base_url": "https://openrouter.ai/api/v1",
        },
        model_id="openai/gpt-5.1",
    )
    ticker = ticker.strip().upper()
    cache = {}
    supervisor = create_orchestrator_agent(model, cache)

    try:
        async with asyncio.timeout(120):
            response = await supervisor.invoke_async(
                f"Perform a comprehensive fundamental analysis of {ticker}",
                limits={"turns": 25},
            )
    except TimeoutError:
        return "Analysis timed out. Human review required."

    print("Execution usage:", response.invocation_context.usage, file=sys.stderr)
    print("Stop reason:", response.stop_reason, file=sys.stderr)
    if response.stop_reason == "limit_turns":
        return "Turn limit reached. Human review required."
    return cache.get("final_report", "No completed report. Human review required.")


if __name__ == "__main__":
    symbol = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    print(asyncio.run(analyze_company(symbol)))
