import os
from dotenv import load_dotenv
from strands.models.openai import OpenAIModel
from strands import Agent
from agents.financial_data_agent import create_financial_agent
from agents.news_sentiment_agent import create_news_sentiment_agent
from agents.risk_agent import create_risk_agent
from agents.valuation_agent import create_valuation_agent
from agents.report_writer_agent import create_report_writer_agent

load_dotenv()

model = OpenAIModel(
    client_args={
        "api_key": os.environ["OPENROUTER_API_KEY"],
        "base_url": "https://openrouter.ai/api/v1"
    },
    model_id="openai/gpt-5.1"
)


def analyze_company(ticker: str):

    # Shared cache for this request
    cache = {}

    financial_agent = create_financial_agent(model)
    news_agent = create_news_sentiment_agent(model)
    risk_agent= create_risk_agent(model)
    valuation_agent= create_valuation_agent(model)
    report_writer = create_report_writer_agent(model)

    financial_response = financial_agent(
        f"Analyze {ticker}",
        invocation_state={"cache": cache}
    )

    news_response = news_agent(
        f"Analyze {ticker}",
        invocation_state={"cache": cache}
    )
    risk_response = risk_agent(
        f"Analyze {ticker}",
        invocation_state={"cache": cache}
    )
    valuation_response = valuation_agent(
        f"Analyze {ticker}",
        invocation_state={"cache": cache}
    )
    report_input = f"""
    Financial Analysis:
    {financial_response}

    News and Sentiment Analysis:
    {news_response}

    Risk Assessment:
    {risk_response}

    Valuation Analysis:
    {valuation_response}
    """

    final_report = report_writer(report_input)

    return final_report


if __name__ == "__main__":
    analyze_company("AAPL")