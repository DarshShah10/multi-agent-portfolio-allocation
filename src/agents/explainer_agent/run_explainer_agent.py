# FILE: src/agents/explainer_agent/run_explainer_agent.py
# --- UPGRADED AND REFACTORED ---

import sys
import os
import json

# Add the project root to Python's path
try:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
except ImportError:
    sys.path.insert(0, os.path.abspath('.'))

from src.agents.explainer_agent.explainer_output_agent import ExplainerAgent
from src.database.database_manager import DatabaseManager

# --- Agent-Specific Configuration ---
AGENT_NAME = "Explainer"
OUTPUT_COLLECTION = "investment_memos"
OUTPUT_ID_PREFIX = "EXPLANATION_ID"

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
        
    # Create a dictionary of IDs for cleaner passing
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

        # 3. --- Agent Initialization & Execution ---
        agent = ExplainerAgent(db_manager)
        investment_memo = agent.run(ids=pipeline_ids)
        
        # 4. --- Save Output and Return ID ---
        if investment_memo:
            print(f"\n[INFO] Agent run successful. Saving final memo to collection: '{OUTPUT_COLLECTION}'...")
            result = db_manager.save_document(
                data=investment_memo,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result:
                memo_id = str(result)
                # 5. --- Communicate Result to Orchestrator ---
                print(f"[SUCCESS] Final investment memo saved with ID: {memo_id}")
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
        sys.exit(1)
    finally:
        if db_manager:
            db_manager.close_connection()
            print("\nDatabase connection closed.")
        print(f"{AGENT_NAME} Agent finished.")
        print(f"{ '='*50}\n")

if __name__ == "__main__":
    main()