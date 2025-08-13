# FILE: src/agents/asset_selector/run_asset_selector.py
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

from src.agents.asset_selector.asset_selector_agent import AssetSelectorAgent
from src.database.database_manager import DatabaseManager
from bson.objectid import ObjectId

# --- Agent-Specific Configuration ---
AGENT_NAME = "Asset Selector"
# Input collections this agent depends on
INPUT_COLLECTIONS = {
    "intent": "investment_profiles",
    "recommendation": "sentiment_recommendations",
    "macro": "macro_analysis_reports"
}
OUTPUT_COLLECTION = "selected_assets" # More descriptive name
OUTPUT_ID_PREFIX = "ASSETS_ID"

def main():
    """
    The main execution function for the Asset Selector Agent runner.

    This script interfaces between the orchestrator and the core agent. It expects
    three `ObjectId`s as input, loads the corresponding documents, runs the
    asset selection pipeline, saves the resulting portfolio, and prints the
    new `ObjectId` for the next agent in the chain.
    """
    # 1. --- Input Validation ---
    if len(sys.argv) < 4:
        print(f"[ERROR] Missing arguments. Usage: python {sys.argv[0]} <intent_id> <sentiment_id> <macro_id>")
        sys.exit(1)
    intent_id, sentiment_id, macro_id = sys.argv[1], sys.argv[2], sys.argv[3]

    print(f"\n{'='*50}")
    print(f"Starting {AGENT_NAME} Agent")
    print(f"   Using Intent ID: {intent_id}")
    print(f"   Using Sentiment ID: {sentiment_id}")
    print(f"   Using Macro ID: {macro_id}")
    print(f"{'='*50}")

    db_manager = None
    try:
        # 2. --- Database Initialization & Data Loading ---
        db_manager = DatabaseManager()
        if not db_manager.client:
            print("[FATAL] Database connection failed. The agent cannot continue.")
            sys.exit(1)

        print("\n[INFO] Loading all required strategic documents from the database...")
        strategic_data = {
            "intent": db_manager.db[INPUT_COLLECTIONS["intent"]].find_one({"_id": ObjectId(intent_id)}),
            "recommendation": db_manager.db[INPUT_COLLECTIONS["recommendation"]].find_one({"_id": ObjectId(sentiment_id)}),
            "macro": db_manager.db[INPUT_COLLECTIONS["macro"]].find_one({"_id": ObjectId(macro_id)})
        }
        
        # Verify that all documents were found
        for name, doc in strategic_data.items():
            if not doc:
                print(f"[FAIL] Could not find the required '{name}' document with the provided ID. Halting execution.")
                sys.exit(1)
        print("[OK] All strategic documents loaded successfully.")

        # 3. --- Agent Initialization & Execution ---
        agent = AssetSelectorAgent(db_manager)
        selected_assets_portfolio = agent.run(strategic_data=strategic_data)
        
        # 4. --- Save Output and Return ID ---
        if selected_assets_portfolio:
            print(f"\n[INFO] Agent run successful. Saving selected assets to collection: '{OUTPUT_COLLECTION}'...")
            result = db_manager.save_document(
                data=selected_assets_portfolio,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result:
                assets_id = str(result)
                # 5. --- Communicate Result to Orchestrator ---
                print(f"[SUCCESS] Selected assets portfolio saved with ID: {assets_id}")
                print(f"{OUTPUT_ID_PREFIX}:{assets_id}") # The "return value" for the orchestrator
                sys.exit(0)
            else:
                print("[ERROR] Data was processed but failed to save to the database.")
                sys.exit(1)
        else:
            print("\n[FAIL] The agent failed to produce a valid selected assets portfolio.")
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