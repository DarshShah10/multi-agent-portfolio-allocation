# FILE: src/agents/intent_parser/run_intent_agent.py
# --- UPGRADED AND REFACTORED ---

import sys
import os

# Add the project root to Python's path to allow for clean imports
# This is a common pattern for making a project's modules accessible.
try:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
except ImportError:
    # Fallback for environments where __file__ is not defined
    sys.path.insert(0, os.path.abspath('.'))

from src.agents.intent_parser.intent_parser_agent import IntentParserAgent
from src.database.database_manager import DatabaseManager

# --- Agent-Specific Configuration ---
AGENT_NAME = "Intent Parser"
OUTPUT_COLLECTION = "investment_profiles" # Simplified collection name
OUTPUT_ID_PREFIX = "INTENT_ID" # Standardized prefix for the orchestrator

def main():
    """
    The main execution function for the Intent Parser Agent runner.
    
    This script is the interface between the orchestrator and the core agent logic.
    It performs the following steps:
    1.  Validates that a user query was passed as a command-line argument.
    2.  Initializes the database connection.
    3.  Initializes and runs the core IntentParserAgent.
    4.  If the agent succeeds, it saves the resulting profile to MongoDB.
    5.  It then prints the unique `ObjectId` of the saved document to stdout
        in a standardized format for the orchestrator to capture.
    6.  Exits with a status code of 0 for success or 1 for failure.
    """
    # 1. --- Input Validation ---
    if len(sys.argv) < 2:
        print(f"[ERROR] No user query provided. Usage: python {sys.argv[0]} \"<your query>\"")
        sys.exit(1)
    user_query = sys.argv[1]

    print(f"\n{'='*50}")
    print(f"Starting {AGENT_NAME} Agent")
    print(f"   Received Query: \"{user_query}\"")
    print(f"{'='*50}")

    db_manager = None
    try:
        # 2. --- Database Initialization ---
        db_manager = DatabaseManager()
        if not db_manager.client:
            print("[FATAL] Database connection failed. The agent cannot continue.")
            sys.exit(1)

        # 3. --- Agent Initialization & Execution ---
        agent = IntentParserAgent()
        investment_profile = agent.run(user_input=user_query)
        
        # 4. --- Save Output and Return ID ---
        if investment_profile:
            print(f"\n[INFO] Agent run successful. Saving profile to collection: '{OUTPUT_COLLECTION}'...")
            result = db_manager.save_document(
                data=investment_profile,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result:
                profile_id = str(result)
                # 5. --- Communicate Result to Orchestrator ---
                print(f"[SUCCESS] Profile saved with ID: {profile_id}")
                print(f"{OUTPUT_ID_PREFIX}:{profile_id}") # The "return value" for the orchestrator
                sys.exit(0) # Success
            else:
                print("[ERROR] Data was processed but failed to save to the database.")
                sys.exit(1)
        else:
            print("\n[FAIL] The agent failed to produce a valid investment profile.")
            sys.exit(1)

    except Exception as e:
        print(f"[FATAL] An unhandled exception occurred in the agent runner: {e}")
        sys.exit(1)
    finally:
        if db_manager:
            db_manager.close_connection()
            print("\nDatabase connection closed.")
        print(f"{AGENT_NAME} Agent finished.")
        print(f"{'='*50}\n")

if __name__ == "__main__":
    main()