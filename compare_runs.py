# compare_runs.py

import json
import argparse
import pandas as pd
from typing import List, Dict, Any

def load_run_data(file_path: str) -> Dict[str, Any]:
    """Loads a pipeline run from a JSON file."""
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found at {file_path}")
        return None
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from {file_path}")
        return None

def compare_runs(run_files: List[str]):
    """Compares two or more pipeline runs."""
    runs_data = [load_run_data(file) for file in run_files]
    runs_data = [run for run in runs_data if run is not None]

    if len(runs_data) < 2:
        print("Need at least two valid run files to compare.")
        return

    # --- Comparison Logic ---
    comparison_summary = []

    # Compare metadata
    for i in range(len(runs_data)):
        run_name = runs_data[i]["metadata"]["run_name"]
        comparison_summary.append({"run_name": run_name, "parameter": "start_time", "value": runs_data[i]["metadata"]["start_time_utc"]})
        comparison_summary.append({"run_name": run_name, "parameter": "end_time", "value": runs_data[i]["metadata"]["end_time_utc"]})

    # Compare Intent Parser results
    for i in range(len(runs_data)):
        run_name = runs_data[i]["metadata"]["run_name"]
        intent_result = runs_data[i]["results"].get("IntentParser", {}).get("data", {})
        if intent_result:
            comparison_summary.append({"run_name": run_name, "parameter": "intent_capital", "value": intent_result.get("capital")})
            comparison_summary.append({"run_name": run_name, "parameter": "intent_risk_profile", "value": intent_result.get("risk_profile")})
            comparison_summary.append({"run_name": run_name, "parameter": "intent_preferred_sectors", "value": ", ".join(intent_result.get("preferred_sectors", []))})

    # Compare News Sentiment results
    for i in range(len(runs_data)):
        run_name = runs_data[i]["metadata"]["run_name"]
        sentiment_result = runs_data[i]["results"].get("NewsSentiment", {}).get("data", {})
        if sentiment_result:
            top_recs = ", ".join([rec["sector"] for rec in sentiment_result.get("top_recommendations", [])])
            comparison_summary.append({"run_name": run_name, "parameter": "sentiment_top_recs", "value": top_recs})

    # Create a DataFrame for easy viewing
    df = pd.DataFrame(comparison_summary)
    pivot_df = df.pivot(index="parameter", columns="run_name", values="value").fillna("N/A")

    print("--- Comparison Summary ---")
    print(pivot_df)

    # --- Visualization Suggestions ---
    print("\n--- Visualization Suggestions ---")
    print("1. Bar chart comparing sentiment scores for top recommended sectors across runs.")
    print("2. Table showing the differences in portfolio allocation (if available).")
    print("3. Timeline chart showing the execution time of each agent across runs.")

def main():
    """
    Main entry point for the comparison script.
    """
    parser = argparse.ArgumentParser(description="Compare AI Trading Bot Pipeline Runs")
    parser.add_argument("run_files", nargs='+', help="Paths to the JSON report files to compare.")
    args = parser.parse_args()

    compare_runs(args.run_files)

if __name__ == "__main__":
    main()
