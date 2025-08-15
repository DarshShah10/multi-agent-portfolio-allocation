# FILE: src/agents/portfolio_optimizer/run_portfolio_optimizer.py
# --- UPGRADED AND REFACTORED ---

import sys
import os
from bson.objectid import ObjectId

# Add the project root to Python's path
try:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
except ImportError:
    sys.path.insert(0, os.path.abspath('.'))

from src.agents.portfolio_optimizer.portfolio_optimizer_agent import PortfolioOptimizerAgent
from src.database.database_manager import DatabaseManager

# --- Agent-Specific Configuration ---
AGENT_NAME = "Portfolio Optimizer"
INPUT_COLLECTIONS = {
    "intent": "investment_profiles",
    "sentiment": "sentiment_recommendations",
    "macro": "macro_analysis_reports",
    "assets": "selected_assets"
}
OUTPUT_COLLECTION = "optimized_portfolios"
OUTPUT_ID_PREFIX = "PORTFOLIO_ID"

def main():
    """Main execution function for the Portfolio Optimizer Agent runner."""
    if len(sys.argv) < 5:
        print(f"[ERROR] Usage: python {sys.argv[0]} <intent_id> <sentiment_id> <macro_id> <assets_id>")
        sys.exit(1)
    
    intent_id, sentiment_id, macro_id, assets_id = sys.argv[1:5]
    input_ids = {"intent": intent_id, "sentiment": sentiment_id, "macro": macro_id, "assets": assets_id}

    print(f"\n{'='*50}\nStarting {AGENT_NAME} Agent")
    for key, val in input_ids.items():
        print(f"   - Using {key.capitalize()} ID: {val}")
    print(f"{'='*50}")

    db_manager = None
    try:
        db_manager = DatabaseManager()
        
        print("\n[INFO] Loading all required documents from the database...")
        pipeline_data = {}
        for name, doc_id in input_ids.items():
            collection = INPUT_COLLECTIONS[name]
            document = db_manager.find_one(collection, {"_id": ObjectId(doc_id)})
            if not document:
                print(f"[FATAL] Could not find '{name}' document with ID '{doc_id}' in '{collection}'.")
                sys.exit(1)
            pipeline_data[name] = document
        print("[SUCCESS] All documents loaded successfully.")

        # --- Agent Initialization & Execution ---
        agent = PortfolioOptimizerAgent(db_manager=db_manager)
        
        # CORRECTED: Pass the documents as separate arguments as the 'run' method expects
        optimized_portfolio = agent.run(
            intent_result=pipeline_data['intent'],
            sentiment_result=pipeline_data['sentiment'],
            macro_result=pipeline_data['macro'],
            asset_result=pipeline_data['assets']
        )
        
        # --- Save Output and Return ID ---
        if optimized_portfolio:
            print(f"\n[INFO] Agent run finished. Saving result to collection: '{OUTPUT_COLLECTION}'...")
            result_id = db_manager.save_document(
                data=optimized_portfolio,
                collection_name=OUTPUT_COLLECTION
            )
            
            if result_id:
                portfolio_id = str(result_id)
                print(f"[SUCCESS] Optimized portfolio saved with ID: {portfolio_id}")
                # This final print is for the orchestrator
                print(f"{OUTPUT_ID_PREFIX}:{portfolio_id}")
                sys.exit(0)
            else:
                print("[ERROR] Data was processed but failed to save to the database.")
                sys.exit(1)
        else:
            print("\n[FAIL] The agent failed to produce a valid optimized portfolio.")
            sys.exit(1)

    except Exception as e:
        print(f"[FATAL] An unhandled exception occurred: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        if db_manager:
            db_manager.close_connection()
            print("\nDatabase connection closed.")
        print(f"{AGENT_NAME} Agent finished.\n{'='*50}\n")

if __name__ == "__main__":
    main()