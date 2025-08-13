# FILE: src/agents/news_sentiment/run_news_sentiment.py
# --- UPGRADED AND REFACTORED ---

import sys
import os

# Add the project root to Python's path
try:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
except ImportError:
    sys.path.insert(0, os.path.abspath('.'))

from src.agents.news_sentiment.news_sentiment_agent import NewsSentimentAgent
from src.database.database_manager import DatabaseManager
from bson.objectid import ObjectId

# --- Agent-Specific Configuration ---
AGENT_NAME = "News Sentiment"
INPUT_PROFILE_COLLECTION = "investment_profiles"
OUTPUT_COLLECTION = "sentiment_recommendations"
OUTPUT_ID_PREFIX = "SENTIMENT_ID"

def main():
    """
    The main execution function for the News Sentiment Agent runner.

    This script interfaces between the orchestrator and the core agent. It expects
    an `intent_id` as input, loads the corresponding user profile, runs the
    sentiment analysis and recommendation synthesis, saves the result, and
    prints the new `ObjectId` for the next agent in the chain.
    """
    # 1. --- Input Validation ---
    if len(sys.argv) < 2:
        print(f"[ERROR] No intent_id provided. Usage: python {sys.argv[0]} <intent_id>")
        sys.exit(1)
    intent_id = sys.argv[1]

    print(f"\n{'='*50}")
    print(f"Starting {AGENT_NAME} Agent")
    print(f"   Using Intent ID: {intent_id}")
    print(f"{'='*50}")

    db_manager = None
    try:
        # 2. --- Database Initialization & Data Loading ---
        db_manager = DatabaseManager()
        if not db_manager.client:
            print("[FATAL] Database connection failed. The agent cannot continue.")
            sys.exit(1)

        print(f"\n[INFO] Loading user profile from collection: '{INPUT_PROFILE_COLLECTION}'...")
        user_intent = db_manager.db[INPUT_PROFILE_COLLECTION].find_one({"_id": ObjectId(intent_id)})
        if not user_intent:
            print(f"[FAIL] No user profile found for ID: {intent_id}")
            sys.exit(1)
        print("[OK] User profile loaded successfully.")

        # 3. --- Agent Initialization & Execution ---
        agent = NewsSentimentAgent(db_manager)
        recommendation_report = agent.run(user_intent=user_intent)
        
        # 4. --- Save Output and Return ID ---
        if recommendation_report:
            print(f"\n[INFO] Agent run successful. Saving recommendation to collection: '{OUTPUT_COLLECTION}'...")
            result = db_manager.save_document(
                data=recommendation_report,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result:
                sentiment_id = str(result)
                # 5. --- Communicate Result to Orchestrator ---
                print(f"[SUCCESS] Recommendation report saved with ID: {sentiment_id}")
                print(f"{OUTPUT_ID_PREFIX}:{sentiment_id}") # The "return value" for the orchestrator
                sys.exit(0)
            else:
                print("[ERROR] Data was processed but failed to save to the database.")
                sys.exit(1)
        else:
            print("\n[FAIL] The agent failed to produce a valid recommendation report.")
            sys.exit(1)

    except Exception as e:
        print(f"[FATAL] An unhandled exception occurred in the agent runner: {e}")
        sys.exit(1)
    finally:
        if db_manager:
            db_manager.close_connection()
            print("\nDatabase connection closed.")
        print(f"{AGENT_NAME} Agent finished.")
        print(f"{ '='*50}\n")

if __name__ == "__main__":
    main()