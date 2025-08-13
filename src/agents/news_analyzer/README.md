# News Analyzer Agent

The News Analyzer Agent is responsible for fetching news articles from the NewsAPI, analyzing them using a large language model (LLM), and storing the structured data in a database.

## How it Works

The agent is divided into two parts:

1.  **News Fetcher:** This part of the agent is responsible for fetching news articles from the NewsAPI. It can fetch top headlines for a specific category and country.
2.  **News Analyzer:** This part of the agent uses a local Ollama model to analyze the fetched news articles. It extracts the following information from each article:
    -   **Sector:** The primary economic sector the news relates to.
    -   **Sentiment Score:** A sentiment score from -1.0 (extremely bearish/negative) to 1.0 (extremely bullish/positive).
    -   **Keywords:** A list of 3-5 relevant keywords or entities (companies, people, products).

The agent then combines the original data with the analyzed data and stores it in a database.

## Functions

### NewsFetcher

-   `__init__(self)`: Initializes the news fetcher.
-   `_make_request(self, endpoint: str, params: Dict) -> Optional[List[Dict]]`: Makes a request to the NewsAPI.
-   `get_top_headlines(self, category: str, country: str = 'us') -> Optional[List[Dict]]`: Fetches the top headlines for a specific category and country.

### NewsAnalyzer

-   `__init__(self, model_name: str = 'llama3.2:latest')`: Initializes the news analyzer with a model name.
-   `_create_prompt(self, title: str, description: str) -> str`: Creates a prompt for the LLM.
-   `_parse_llm_json_output(self, response_text: str) -> Optional[Dict]`: Parses the LLM's JSON output.
-   `analyze_article(self, article: Dict, fetched_category: str) -> Optional[Dict]`: Analyzes a single article and returns a structured dictionary.

