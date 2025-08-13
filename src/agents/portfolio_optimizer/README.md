# Portfolio Optimizer Agent

The Portfolio Optimizer Agent is responsible for optimizing a given portfolio of assets using Modern Portfolio Theory (MPT), enhanced with AI-generated sentiment, macro signals, and dynamic risk targeting.

## How it Works

The agent first fetches historical price data for the selected assets from Yahoo Finance. It then creates an expected returns vector that blends historical data with AI-generated signals. Finally, it uses the `EfficientFrontier` library to optimize the portfolio based on the user's risk profile.

The agent can optimize for a target volatility or for the maximum Sharpe ratio.

## Functions

-   `__init__(self, db_manager)`: Initializes the agent with a database manager.
-   `_get_historical_prices(self, tickers: List[str]) -> Optional[pd.DataFrame]`: Downloads historical price data and performs robust cleaning.
-   `_create_ai_blended_returns(self, prices: pd.DataFrame, strategic_data: Dict) -> pd.Series`: Creates an expected returns vector blending historical data with AI-generated signals.
-   `run(self, strategic_data: Dict[str, Any]) -> Optional[Dict[str, Any]]`: Executes the full portfolio optimization process.

