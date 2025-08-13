# FILE: src/agents/macro_advisor/run_macro_advisor.py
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

from src.agents.macro_advisor.macro_advisor_agent import MacroAdvisorAgent
from src.database.database_manager import DatabaseManager

# --- Agent-Specific Configuration ---
AGENT_NAME = "Macro Advisor"
OUTPUT_COLLECTION = "macro_analysis_reports"
OUTPUT_ID_PREFIX = "MACRO_ID"

def main():
    """
    The main execution function for the Macro Advisor Agent runner.
    
    This script interfaces between the orchestrator and the core agent. It expects
    an `intent_id` as input, which it uses to associate the generated macro report.
    It runs the macro analysis, saves the result, and prints the new `ObjectId`
    for the next agent in the chain.
    """
    # 1. --- Input Validation ---
    if len(sys.argv) < 2:
        print(f"[ERROR] No intent_id provided. Usage: python {sys.argv[0]} <intent_id>")
        sys.exit(1)
    intent_id = sys.argv[1]

    print(f"\n{'='*50}")
    print(f"Starting {AGENT_NAME} Agent")
    print(f"   Associating report with Intent ID: {intent_id}")
    print(f"{'='*50}")

    db_manager = None
    try:
        # 2. --- Database Initialization ---
        db_manager = DatabaseManager()
        if not db_manager.client:
            print("[FATAL] Database connection failed. The agent cannot continue.")
            sys.exit(1)

        # 3. --- Agent Initialization & Execution ---
        agent = MacroAdvisorAgent()
        macro_report = agent.run(intent_id=intent_id)
        
        # 4. --- Save Output and Return ID ---
        if macro_report:
            print(f"\n[INFO] Agent run successful. Saving report to collection: '{OUTPUT_COLLECTION}'...")
            result = db_manager.save_document(
                data=macro_report,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result:
                macro_id = str(result)
                # 5. --- Communicate Result to Orchestrator ---
                print(f"[SUCCESS] Macro report saved with ID: {macro_id}")
                print(f"{OUTPUT_ID_PREFIX}:{macro_id}") # The "return value" for the orchestrator
                sys.exit(0)
            else:
                print("[ERROR] Data was processed but failed to save to the database.")
                sys.exit(1)
        else:
            print("\n[FAIL] The agent failed to produce a valid macro analysis report.")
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