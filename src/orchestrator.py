# FILE: orchestrator.py
# --- UPGRADED AND REFACTORED (EMOJI-FREE) ---

import sys
import subprocess
import re
from typing import List, Tuple, Optional, Dict

# --- Configuration ---

# This defines the execution order and the arguments each agent script requires.
# The keys ('intent_id', 'sentiment_id', etc.) must match the keys in the `pipeline_ids` dictionary.
AGENT_PIPELINE_CONFIG = [
    {
        "name": "Intent Parser",
        "script_path": "src/agents/intent_parser/run_intent_agent.py",
        "output_key": "intent_id",
        "output_prefix": "INTENT_ID",
        "input_args": ["user_query"] # Special case: takes the raw user query
    },
    {
        "name": "News Sentiment",
        "script_path": "src/agents/news_sentiment/run_news_sentiment.py",
        "output_key": "sentiment_id",
        "output_prefix": "SENTIMENT_ID",
        "input_args": ["intent_id"]
    },
    {
        "name": "Macro Advisor",
        "script_path": "src/agents/macro_advisor/run_macro_advisor.py",
        "output_key": "macro_id",
        "output_prefix": "MACRO_ID",
        "input_args": ["intent_id"]
    },
    {
        "name": "Asset Selector",
        "script_path": "src/agents/asset_selector/run_asset_selector.py",
        "output_key": "assets_id",
        "output_prefix": "ASSETS_ID",
        "input_args": ["intent_id", "sentiment_id", "macro_id"]
    },
    {
        "name": "Portfolio Optimizer",
        "script_path": "src/agents/portfolio_optimizer/run_portfolio_optimizer.py",
        "output_key": "portfolio_id",
        "output_prefix": "PORTFOLIO_ID",
        "input_args": ["intent_id", "sentiment_id", "macro_id", "assets_id"]
    },
    {
        "name": "Explainer",
        "script_path": "src/agents/explainer_agent/run_explainer_agent.py",
        "output_key": "explanation_id",
        "output_prefix": "EXPLANATION_ID",
        "input_args": ["intent_id", "sentiment_id", "macro_id", "assets_id", "portfolio_id"]
    }
]

# --- Core Orchestration Logic ---

def run_agent_script(script_path: str, args: List[str]) -> Tuple[bool, Optional[str]]:
    """
    Executes an agent's runner script as a subprocess and captures its output.

    Args:
        script_path: The file path of the `run_*.py` script to execute.
        args: A list of command-line arguments to pass to the script.

    Returns:
        A tuple containing:
        - A boolean indicating success (True) or failure (False).
        - The captured standard output (stdout) of the script as a string, or None on failure.
    """
    try:
        # Ensure we use the same Python interpreter that is running the orchestrator
        command = [sys.executable, script_path] + args
        
        # Execute the command
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace', # Prevent crashes on weird characters in output
            timeout=1200 # 20-minute timeout for potentially long-running agents
        )
        
        # --- Display Agent Logs ---
        # Always print stdout and stderr to give a full picture of the agent's execution.
        if process.stdout:
            print("\n--- Agent Logs ---\n" + process.stdout.strip())
        if process.stderr:
            print("\n--- Agent Errors ---\n" + process.stderr.strip())

        # Check the return code to determine success or failure
        if process.returncode != 0:
            print(f"\n[ORCHESTRATOR] FAILED: Agent script exited with error code {process.returncode}.")
            return False, None
        
        return True, process.stdout.strip()

    except FileNotFoundError:
        print(f"\n[ORCHESTRATOR] FAILED: Script not found at path: {script_path}")
        return False, None
    except subprocess.TimeoutExpired:
        print(f"\n[ORCHESTRATOR] FAILED: Agent took too long to execute and was terminated.")
        return False, None
    except Exception as e:
        print(f"\n[ORCHESTRATOR] FAILED: An unexpected error occurred while running agent script: {e}")
        return False, None

def main():
    """
    The main entry point for the AI Investment Assistant.
    This function orchestrates the entire pipeline of agents, passing ObjectIds
    from one stage to the next, ensuring a fully traceable and deterministic workflow.
    """
    print("\n" + "#"*70)
    print("###          STARTING AI INVESTMENT ASSISTANT ORCHESTRATION           ###")
    print("#"*70)
    
    # --- Step 1: Get User Input ---
    try:
        user_query = input("\n>>> Please describe your investment goals: ")
        if not user_query.strip():
            print("\n[HALT] No input provided. Exiting.")
            return
    except (KeyboardInterrupt, EOFError):
        print("\n\n[HALT] User cancelled input. Exiting.")
        return

    # This dictionary will store all the ObjectIds generated during the pipeline run.
    pipeline_ids: Dict[str, str] = {"user_query": user_query}
    total_agents = len(AGENT_PIPELINE_CONFIG)

    # --- Step 2: Sequentially Execute the Agent Pipeline ---
    for i, agent_config in enumerate(AGENT_PIPELINE_CONFIG):
        agent_name = agent_config["name"]
        print("\n" + "="*60)
        print(f"  EXECUTING STAGE {i+1}/{total_agents}: {agent_name} Agent")
        print("="*60)

        # Assemble the arguments required by the current agent's script
        try:
            args_for_script = [pipeline_ids[key] for key in agent_config["input_args"]]
        except KeyError as e:
            print(f"[ORCHESTRATOR] CONFIGURATION ERROR: Missing required ID '{e}' for '{agent_name}' agent.")
            break

        # Run the agent script
        success, output = run_agent_script(agent_config["script_path"], args_for_script)

        if not success or not output:
            print(f"\n[HALT] Orchestration halted due to a critical failure in the '{agent_name}' agent.")
            break
        
        # --- Step 3: Capture and Store the Output ID ---
        # Use regex to find the standardized "KEY:VALUE" pair in the script's output
        id_prefix = agent_config["output_prefix"]
        output_key = agent_config["output_key"]
        match = re.search(f"{id_prefix}:(\\w+)", output)
        
        if match:
            captured_id = match.group(1)
            pipeline_ids[output_key] = captured_id
            print(f"\n[ORCHESTRATOR] SUCCESS: Captured {output_key}: {captured_id}")
        else:
            print(f"\n[HALT] Orchestration halted. The '{agent_name}' agent ran but did not return the expected ID with prefix '{id_prefix}'.")
            break
            
    # --- Final Summary ---
    print("\n\n" + "#"*70)
    if len(pipeline_ids) == total_agents + 1: # +1 for the initial user_query
        print("###         ORCHESTRATION PIPELINE COMPLETED SUCCESSFULLY         ###")
        print("#"*70)
        print("\n--- Final Generated ObjectIds ---")
        for key, value in pipeline_ids.items():
            if key != "user_query":
                print(f"  - {key.replace('_', ' ').title():<15}: {value}")
        print("---------------------------------")
        print("The full analysis is now stored in the database, linked by these IDs.")
    else:
        print("###                 ORCHESTRATION PIPELINE FAILED                 ###")
        print("#"*70)
        print("\nThe pipeline was halted due to an error. Please review the logs above.")
        
    print("\nExiting.")


if __name__ == "__main__":
    main()