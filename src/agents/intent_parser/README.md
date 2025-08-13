# Intent Parser Agent

The Intent Parser Agent is the first agent in the AI Trading Bot's pipeline. It is responsible for parsing the user's natural language input into a structured `InvestmentProfile` object.

## How it Works

The agent uses a large language model (LLM) to analyze the user's input and extract the following information:

-   **Capital:** The total amount of capital to invest.
-   **Risk Profile:** The user's risk tolerance (low, medium, or high).
-   **Preferred Sectors:** A list of sectors the user wants to invest in.
-   **Excluded Sectors:** A list of sectors the user wants to explicitly avoid.
-   **Time Horizon:** The investment time horizon (short-term, medium-term, or long-term).
-   **Additional Notes:** Any other specific requests or notes from the user.

The agent then uses Pydantic to validate the extracted information and create an `InvestmentProfile` object.

## Functions

-   `__init__(self, model_name: str = IntentParserConfig.DEFAULT_MODEL)`: Initializes the agent with a model name.
-   `_create_prompt(self, user_input: str) -> str`: Creates a prompt for the LLM.
-   `_parse_llm_json_output(self, response_text: str) -> Optional[dict]`: Parses the LLM's JSON output.
-   `run(self, user_input: str) -> Optional[dict]`: Executes the full intent parsing process.

