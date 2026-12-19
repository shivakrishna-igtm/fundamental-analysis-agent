import os
from dotenv import load_dotenv
from strands.models.openai import OpenAIModel
from strands import Agent
from agents.financial_data_agent import create_financial_agent
from agents.news_sentiment_agent import create_news_sentiment_agent

load_dotenv()
model = OpenAIModel(
    client_args={
        "api_key": os.environ["OPENROUTER_API_KEY"],
        "base_url": "https://openrouter.ai/api/v1"
    },
    model_id="openai/gpt-5.1"
)
# financial_agent= create_financial_agent(model)


# response = financial_agent("Analyze AAPL")
news_agent = create_news_sentiment_agent(model)

response = news_agent("Analyze AAPL")