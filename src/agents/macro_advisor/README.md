# Macro Advisor Agent

The Macro Advisor Agent is responsible for analyzing macroeconomic data from FRED and Yahoo Finance to generate a market outlook and sector-specific investment biases.

## How it Works

The agent first fetches data from the FRED API and Yahoo Finance. It then uses a large language model (LLM) to analyze the data and generate a market outlook and sector-specific investment biases. The agent's output is a JSON object that includes the following information:

-   **Market Outlook:** A high-level market outlook (e.g., "Risk-On", "Risk-Off", "Neutral", "Cautiously Optimistic").
-   **Strategic Advice:** A concise paragraph explaining the reasoning behind the market outlook.
-   **Sector Biases:** A dictionary of sector-specific investment biases, with each sector assigned a bias score from -1.0 (very unfavorable) to +1.0 (very favorable).

## Functions

-   `__init__(self, model_name: str = MacroAdvisorConfig.DEFAULT_MODEL)`: Initializes the agent with a model name.
-   `_get_fred_data(self) -> Dict[str, Any]`: Fetches and processes the latest values for key indicators from FRED.
-   `_get_yfinance_data(self) -> Dict[str, Any]`: Fetches the latest VIX value from Yahoo Finance.
-   `_create_llm_prompt(self, macro_data: Dict) -> str`: Creates the prompt for the LLM to analyze the macro data.
-   `_parse_llm_json_output(self, response_text: str) -> Optional[Dict]`: Robustly parses a JSON object from a raw string.
-   `run(self, intent_id: str) -> Optional[Dict]`: Executes the full macro analysis pipeline.

