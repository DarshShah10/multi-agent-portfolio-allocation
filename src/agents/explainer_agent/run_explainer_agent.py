# FILE: src/agents/explainer_agent/run_explainer_agent.py
# --- UPGRADED AND REFACTORED ---

import sys
import os
from bson import ObjectId # Required to query MongoDB by its native ID format

# Add the project root to Python's path
try:
    # Standard path resolution
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
except ImportError:
    # Fallback for different execution environments
    sys.path.insert(0, os.path.abspath('.'))

from src.agents.explainer_agent.explainer_output_agent import ExplainerAgent
from src.database.database_manager import DatabaseManager
# It's good practice to import collection names from a central config
# to avoid magic strings. Assuming they are defined in your config file.
from src.utils.config import (
    MONGO_INTENT_COLLECTION,
    MONGO_SENTIMENT_COLLECTION,
    MONGO_MACRO_COLLECTION,
    MONGO_ASSETS_COLLECTION,
    MONGO_PORTFOLIO_COLLECTION
)


# --- Agent-Specific Configuration ---
AGENT_NAME = "Explainer"
OUTPUT_COLLECTION = "investment_memos"
OUTPUT_ID_PREFIX = "EXPLANATION_ID"

# Map keys to their respective collection names for easy data fetching
COLLECTION_MAP = {
    "intent": MONGO_INTENT_COLLECTION,
    "sentiment": MONGO_SENTIMENT_COLLECTION,
    "macro": MONGO_MACRO_COLLECTION,
    "assets": MONGO_ASSETS_COLLECTION,
    "optimized": MONGO_PORTFOLIO_COLLECTION
}


def main():
    """
    The main execution function for the Explainer Agent runner.

    This script interfaces between the orchestrator and the core agent. It expects
    all five `ObjectId`s from the full pipeline as input, loads the complete
    context, runs the memo generation, saves the result, and prints the final
    `ObjectId` to conclude the pipeline.
    """
    # 1. --- Input Validation ---
    if len(sys.argv) < 6:
        print(f"[ERROR] Missing arguments. Usage: python {sys.argv[0]} <intent_id> <sentiment_id> <macro_id> <assets_id> <portfolio_id>")
        sys.exit(1)
        
    pipeline_ids = {
        "intent": sys.argv[1],
        "sentiment": sys.argv[2],
        "macro": sys.argv[3],
        "assets": sys.argv[4],
        "optimized": sys.argv[5]
    }

    print(f"\n{'='*50}")
    print(f"Starting {AGENT_NAME} Agent")
    for key, value in pipeline_ids.items():
        print(f"   Using {key.capitalize()} ID: {value}")
    print(f"{'='*50}")

    db_manager = None
    try:
        # 2. --- Database Initialization ---
        db_manager = DatabaseManager()
        if not db_manager.client:
            print("[FATAL] Database connection failed. The agent cannot continue.")
            sys.exit(1)

        # 3. --- Fetch All Required Data from Database ---
        print("\n[INFO] Fetching required documents from the database...")
        pipeline_data = {}
        for key, doc_id in pipeline_ids.items():
            collection_name = COLLECTION_MAP[key]
            # Use ObjectId to correctly query the database
            document = db_manager.find_one(collection_name, {'_id': ObjectId(doc_id)})
            
            if not document:
                print(f"[FATAL] Could not find document with ID '{doc_id}' in collection '{collection_name}'.")
                sys.exit(1)
                
            pipeline_data[key] = document
            print(f"   Successfully loaded data for {key} ID: {doc_id}")


        # 4. --- Agent Initialization & Execution ---
        # Initialize the agent and call its run method with the fetched data documents,
        # not the IDs.
        agent = ExplainerAgent(db_manager)
        investment_memo = agent.run(
            intent_result=pipeline_data['intent'],
            sentiment_result=pipeline_data['sentiment'],
            macro_result=pipeline_data['macro'],
            asset_result=pipeline_data['assets'],
            portfolio_result=pipeline_data['optimized']
        )
        
        # 5. --- Save Output and Return ID ---
        if investment_memo:
            print(f"\n[INFO] Agent run successful. Saving final memo to collection: '{OUTPUT_COLLECTION}'...")
            result_id = db_manager.save_document(
                data=investment_memo,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result_id:
                memo_id = str(result_id)
                # 6. --- Communicate Result to Orchestrator ---
                print(f"[SUCCESS] Final investment memo saved with ID: {memo_id}")
                # This final print is crucial for the orchestrator to get the result ID
                print(f"{OUTPUT_ID_PREFIX}:{memo_id}")
                sys.exit(0)
            else:
                print("[ERROR] Data was processed but failed to save to the database.")
                sys.exit(1)
        else:
            print("\n[FAIL] The agent failed to produce a final investment memo.")
            sys.exit(1)

    except Exception as e:
        print(f"[FATAL] An unhandled exception occurred in the agent runner: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        if db_manager:
            db_manager.close_connection()
            print("\nDatabase connection closed.")
        print(f"{AGENT_NAME} Agent finished.")
        print(f"{ '='*50}\n")

if __name__ == "__main__":
    main()