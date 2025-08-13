
# src/utils/config.py

import logging

# --- General Configuration ---
LOGGING_LEVEL = logging.INFO
LOGGING_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# --- Model Configuration ---
DEFAULT_OLLAMA_MODEL = "llama3.2:latest"

# --- Database Configuration ---
MONGO_URI = "mongodb://localhost:27017/"
DB_NAME = "ai_trading_bot"

# --- Agent-Specific Configurations ---
AGENT_CONFIGS = {
    "IntentParserAgent": {
        "output_collection": "investment_profiles",
    },
    "NewsSentimentAgent": {
        "input_profile_collection": "investment_profiles",
        "output_collection": "sentiment_recommendations",
        "news_collection": "analyzed_news_headlines",
    },
    # ... add other agents here
}
