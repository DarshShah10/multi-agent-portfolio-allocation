# Asset Selector Agent

The Asset Selector Agent is a core component of the AI Trading Bot, responsible for selecting a list of assets that align with the user's investment goals and risk profile.

## How it Works

The agent uses a Chain-of-Thought (CoT) process to make its decisions. This process involves the following steps:

1.  **Thesis Generation:** The agent first synthesizes the user's intent, news sentiment, and macroeconomic analysis to create an investment thesis.
2.  **Ticker Brainstorming:** Based on the thesis, the agent brainstorms a list of relevant stock tickers.
3.  **Verification and Filtering:** The agent then verifies the brainstormed tickers using the yfinance library and filters them based on the user's risk profile.
4.  **Final Selection:** Finally, the agent makes a final selection of assets and allocates capital to each.

## Functions

-   `__init__(self, db_manager)`: Initializes the agent with a database manager.
-   `_call_llm_with_fallback(self, prompt: str, step_name: str) -> Optional[Dict]`: Calls the primary LLM with a given prompt and falls back to a secondary model if the primary one fails.
-   `_step_1_generate_thesis(self, strategic_data: Dict) -> Optional[Dict]`: Generates an investment thesis based on the user's intent, news sentiment, and macroeconomic analysis.
-   `_step_2_brainstorm_tickers(self, thesis: Dict) -> List[str]`: Brainstorms a list of relevant stock tickers based on the investment thesis.
-   `_step_3_verify_and_filter(self, tickers: List[str], risk_profile: str) -> List[Dict]`: Verifies the brainstormed tickers and filters them based on the user's risk profile.
-   `_step_4_final_selection(self, thesis: Dict, candidates: List[Dict], capital: int) -> Optional[Dict]`: Makes a final selection of assets and allocates capital to each.
-   `run(self, strategic_data: Dict) -> Optional[Dict]`: Runs the entire asset selection process.

