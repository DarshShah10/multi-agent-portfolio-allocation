# run.py

import argparse
import logging
from src.utils.result_collector import ResultsCollector
from src.database.database_manager import DatabaseManager
from src.utils.config import LOGGING_LEVEL, LOGGING_FORMAT

# Import agents
from src.agents.intent_parser.intent_parser_agent import IntentParserAgent
from src.agents.news_sentiment.news_sentiment_agent import NewsSentimentAgent
from src.agents.macro_advisor.macro_advisor_agent import MacroAdvisorAgent
from src.agents.asset_selector.asset_selector_agent import AssetSelectorAgent
from src.agents.portfolio_optimizer.portfolio_optimizer_agent import PortfolioOptimizerAgent
from src.agents.explainer_agent.explainer_output_agent import ExplainerAgent

# Setup logging
logging.basicConfig(level=LOGGING_LEVEL, format=LOGGING_FORMAT)
logger = logging.getLogger(__name__)

class PipelineOrchestrator:
    """
    Orchestrates the AI trading pipeline.
    """
    def __init__(self, run_name: str, skip_agents: list, results_collector: ResultsCollector):
        self.run_name = run_name
        self.skip_agents = skip_agents
        self.results_collector = results_collector
        self.db_manager = DatabaseManager()

    def run_pipeline(self, user_query: str):
        """Executes the agent pipeline in sequence."""
        logger.info(f"Starting pipeline for run: {self.run_name}")

        # --- Stage 1: Intent Parser ---
        intent_result = None
        if "intent" not in self.skip_agents:
            intent_agent = IntentParserAgent(self.results_collector)
            intent_result = intent_agent.run(user_query)
            self.results_collector.add_result("IntentParser", intent_result)
        else:
            logger.info("Skipping Intent Parser Agent.")

        # --- Stage 2: News Sentiment ---
        sentiment_result = None
        if "sentiment" not in self.skip_agents:
            if intent_result:
                news_agent = NewsSentimentAgent(self.results_collector, self.db_manager)
                sentiment_result = news_agent.run(intent_result)
                self.results_collector.add_result("NewsSentiment", sentiment_result)
            else:
                logger.warning("Skipping News Sentiment Agent because intent result is missing.")
        else:
            logger.info("Skipping News Sentiment Agent.")

        # --- Stage 3: Macro Advisor ---
        macro_result = None
        if "macro" not in self.skip_agents:
            if intent_result:
                macro_agent = MacroAdvisorAgent(self.results_collector, self.db_manager)
                macro_result = macro_agent.run(intent_result)
                self.results_collector.add_result("MacroAdvisor", macro_result)
            else:
                logger.warning("Skipping Macro Advisor Agent because intent result is missing.")
        else:
            logger.info("Skipping Macro Advisor Agent.")

        # --- Stage 4: Asset Selector ---
        asset_result = None
        if "asset" not in self.skip_agents:
            if intent_result and sentiment_result and macro_result:
                asset_agent = AssetSelectorAgent(self.results_collector, self.db_manager)
                asset_result = asset_agent.run(intent_result, sentiment_result, macro_result)
                self.results_collector.add_result("AssetSelector", asset_result)
            else:
                logger.warning("Skipping Asset Selector Agent because one or more inputs are missing.")
        else:
            logger.info("Skipping Asset Selector Agent.")

        # --- Stage 5: Portfolio Optimizer ---
        portfolio_result = None
        if "portfolio" not in self.skip_agents:
            if intent_result and sentiment_result and macro_result and asset_result:
                portfolio_agent = PortfolioOptimizerAgent(self.results_collector, self.db_manager)
                portfolio_result = portfolio_agent.run(intent_result, sentiment_result, macro_result, asset_result)
                self.results_collector.add_result("PortfolioOptimizer", portfolio_result)
            else:
                logger.warning("Skipping Portfolio Optimizer Agent because one or more inputs are missing.")
        else:
            logger.info("Skipping Portfolio Optimizer Agent.")

        # --- Stage 6: Explainer ---
        explainer_result = None
        if "explainer" not in self.skip_agents:
            if intent_result and sentiment_result and macro_result and asset_result and portfolio_result:
                explainer_agent = ExplainerAgent(self.db_manager, self.results_collector)
                explainer_result = explainer_agent.run(intent_result, sentiment_result, macro_result, asset_result, portfolio_result)
                self.results_collector.add_result("Explainer", explainer_result)
            else:
                logger.warning("Skipping Explainer Agent because one or more inputs are missing.")
        else:
            logger.info("Skipping Explainer Agent.")

        logger.info("Pipeline execution finished.")
        print("\n--- Final Results ---")
        print(self.results_collector.results)

def main():
    """
    Main entry point for the AI trading bot CLI.
    """
    parser = argparse.ArgumentParser(description="AI Trading Bot Pipeline")
    parser.add_argument("user_query", type=str, help="The user's investment query.")
    parser.add_argument("--run-name", type=str, default="default_run", help="A name for this pipeline run.")
    parser.add_argument("--skip-agents", nargs='*', default=[], choices=["intent", "sentiment", "macro", "asset", "portfolio", "explainer"], help="List of agents to skip.")
    parser.add_argument("--output-formats", nargs='*', default=["json", "md"], choices=["json", "md"], help="Output formats for the report.")

    args = parser.parse_args()

    results_collector = ResultsCollector(run_name=args.run_name)
    orchestrator = PipelineOrchestrator(
        run_name=args.run_name,
        skip_agents=args.skip_agents,
        results_collector=results_collector
    )

    orchestrator.run_pipeline(args.user_query)

    if "json" in args.output_formats:
        results_collector.save_to_json()
    if "md" in args.output_formats:
        results_collector.save_to_markdown()

if __name__ == "__main__":
    main()