import os
from dotenv import load_dotenv
from strands.models.openai import OpenAIModel
from agents.orchestrator import create_orchestrator_agent
import asyncio

load_dotenv()

model = OpenAIModel(
    client_args={
        "api_key": os.environ["OPENROUTER_API_KEY"],
        "base_url": "https://openrouter.ai/api/v1"
    },
    model_id="openai/gpt-5.1"
)


async def analyze_company(ticker: str):

    cache = {}

    supervisor = create_orchestrator_agent(model, cache)

    try:
        async with asyncio.timeout(120):

            response = await supervisor.invoke_async(
                f"Perform a comprehensive fundamental analysis of {ticker}",
                limits={"turns": 25}
            )
            print("Execution usage:", response.invocation_context.usage)
            print("Stop reason:", response.stop_reason)

            if response.stop_reason == "limit_turns":
                return "Maximum execution turns reached."

            return cache.get("final_report", str(response))

    except TimeoutError:
        return "Analysis timed out. Human review required."


if __name__ == "__main__":
    print(asyncio.run(analyze_company("AAPL")))