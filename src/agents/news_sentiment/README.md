# News Sentiment Agent

The News Sentiment Agent is responsible for analyzing news sentiment for all sectors and synthesizing it with the user's intent to generate a set of investment recommendations.

## How it Works

The agent works in two stages:

1.  **Sector-by-Sector News Analysis:** The agent iterates through all sectors, analyzing news sentiment for each. It fetches headlines for each sector from the database, and then uses a large language model (LLM) to generate a sentiment score and a summary for each sector.
2.  **Final Synthesis with User Intent:** The agent then synthesizes the sector-by-sector analysis with the user's intent to generate a final set of investment recommendations. It uses an LLM to select the top 2-3 most promising sectors for the user, based on the sentiment scores and the user's risk profile. It also generates a high-quality reason for each recommendation, as well as an executive summary of the findings.

## Functions

-   `__init__(self, db_manager, model_name: str = NewsSentimentConfig.DEFAULT_MODEL)`: Initializes the agent with a database manager and a model name.
-   `_parse_llm_json_output(self, response_text: str) -> Optional[Dict]`: Robustly parses a JSON object from a raw string.
-   `_create_sector_summary_prompt(self, sector_name: str, headlines: List[str]) -> str`: Creates a prompt to summarize news headlines for a single sector.
-   `_analyze_all_sectors(self) -> List[Dict]`: Iterates through all sectors, analyzing news sentiment for each.
-   `_create_final_synthesis_prompt(self, user_intent: Dict, sector_overviews: List[Dict]) -> str`: Creates the prompt to synthesize all data into a final recommendation.
-   `run(self, user_intent: dict) -> Optional[dict]`: Executes the full two-stage process to generate an investment recommendation.

