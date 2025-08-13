
# src/agents/portfolio_optimizer/portfolio_optimizer_agent.py

import os
import yfinance as yf
import pandas as pd
from pypfopt import EfficientFrontier, risk_models, expected_returns, objective_functions
from datetime import datetime
from typing import Dict, Optional, List, Any

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

class OptimizerConfig:
    """Configuration constants for the Portfolio Optimizer Agent."""
    RISK_TARGETS = {"low": 0.15, "medium": 0.20, "high": None}
    HISTORICAL_DATA_PERIOD = "5y"

class PortfolioOptimizerAgent(BaseAgent):
    """
    Optimizes a given portfolio of assets using Modern Portfolio Theory (MPT).
    """
    def __init__(self, results_collector, db_manager):
        super().__init__(results_collector)
        self.db_manager = db_manager
        self.logger.info("PortfolioOptimizerAgent initialized.")

    def _get_historical_prices(self, tickers: List[str]) -> Optional[pd.DataFrame]:
        """Downloads and cleans historical price data."""
        period = OptimizerConfig.HISTORICAL_DATA_PERIOD
        self.logger.info(f"Fetching {period} of historical price data for {len(tickers)} assets...")
        if not tickers:
            self.logger.warning("No tickers provided to fetch historical prices.")
            return None
        try:
            data = yf.download(tickers, period=period, progress=False, auto_adjust=True)
            if data.empty:
                self.logger.error("yfinance returned no data for the given tickers.")
                return None

            prices = data['Close'].copy() if len(tickers) > 1 else data[['Close']].copy()
            if len(tickers) == 1: prices.columns = tickers
            
            prices.ffill(inplace=True); prices.bfill(inplace=True)
            prices.dropna(axis=1, how='all', inplace=True)
            
            if prices.empty or len(prices.index) < 252:
                self.logger.error("Insufficient valid historical price data for optimization after cleaning.")
                return None
                
            self.logger.info(f"Historical price data fetched and cleaned for {len(prices.columns)} valid tickers.")
            return prices
        except Exception as e:
            self.logger.error(f"An unexpected error occurred while fetching price data: {e}")
            return None

    def _create_ai_blended_returns(self, prices: pd.DataFrame, strategic_data: Dict) -> pd.Series:
        """Creates an expected returns vector blending historical data with AI signals."""
        self.logger.info("Creating AI-blended expected returns vector...")
        
        mu_hist = expected_returns.mean_historical_return(prices)
        
        sentiment_analysis = strategic_data['sentiment'].get('full_market_analysis', {})
        macro_biases = strategic_data['macro'].get('sector_biases', {})
        
        portfolio_assets = strategic_data['assets'].get('allocated_portfolio', [])
        ticker_to_sector: Dict[str, str] = {}
        self.logger.info("Fetching sectors for tickers...")
        for ticker_symbol in prices.columns:
            try:
                ticker_to_sector[ticker_symbol] = yf.Ticker(ticker_symbol).info.get('sector', 'N/A')
            except Exception:
                ticker_to_sector[ticker_symbol] = 'N/A'

        alpha_signals = {}
        for ticker in mu_hist.index:
            sector = ticker_to_sector.get(ticker, 'N/A')
            sentiment_score = sentiment_analysis.get(sector, {}).get('sentiment_score', 0.0)
            macro_score = macro_biases.get(sector, 0.0)
            alpha_signals[ticker] = (sentiment_score + macro_score) / 2
            
        alpha_series = pd.Series(alpha_signals).reindex(mu_hist.index).fillna(0.0)
        blended_mu = 0.7 * mu_hist + 0.3 * (mu_hist * (1 + alpha_series * 0.1))
        
        self.logger.info("AI-blended expected returns created.")
        return blended_mu

    def run(self, intent_result: dict, sentiment_result: dict, macro_result: dict, asset_result: dict) -> Optional[Dict[str, Any]]:
        """
        Executes the full portfolio optimization process.
        """
        tickers = [asset['ticker'] for asset in asset_result.get('allocated_portfolio', [])]
        
        if not tickers:
            self.logger.error("The 'selected_assets' document contains no tickers to optimize.")
            return None

        prices = self._get_historical_prices(tickers)
        if prices is None:
            return None
            
        valid_tickers = prices.columns.tolist()
        self.logger.info(f"Proceeding to optimization with {len(valid_tickers)} tickers: {', '.join(valid_tickers)}")

        self.logger.info("Running advanced mean-variance optimization...")
        try:
            strategic_data = {
                "intent": intent_result,
                "sentiment": sentiment_result,
                "macro": macro_result,
                "assets": asset_result
            }
            mu = self._create_ai_blended_returns(prices, strategic_data)
            S = risk_models.CovarianceShrinkage(prices).ledoit_wolf()
            
            ef = EfficientFrontier(mu, S)
            ef.add_objective(objective_functions.L2_reg, gamma=0.5)

            risk_profile = strategic_data['intent'].get('risk_profile', 'medium')
            target_volatility = OptimizerConfig.RISK_TARGETS.get(risk_profile)
            
            if target_volatility is not None:
                self.logger.info(f"Optimizing for target volatility of {target_volatility*100:.1f}% ({risk_profile} risk).")
                ef.efficient_risk(target_volatility=target_volatility)
            else:
                self.logger.info(f"Optimizing for Maximum Sharpe Ratio ({risk_profile} risk).")
                ef.max_sharpe()
                
            weights = ef.clean_weights()
            self.logger.info("Optimization successful. Final portfolio weights calculated.")
            
            self.logger.info("Calculating final allocations and performance metrics...")
            latest_prices = prices.iloc[-1]
            total_capital = strategic_data['intent']['capital']
            
            allocated_portfolio = []
            for ticker, weight in weights.items():
                if weight > 0:
                    allocated_capital = total_capital * weight
                    num_shares = allocated_capital / latest_prices.get(ticker, float('inf'))
                    allocated_portfolio.append({
                        "ticker": ticker, "weight": round(weight, 4),
                        "allocated_capital": round(allocated_capital, 2),
                        "shares_to_buy": round(num_shares, 4)
                    })
            
            expected_return, volatility, sharpe = ef.portfolio_performance()
            final_report = {
                "portfolio_summary": f"This portfolio has been mathematically optimized for a '{risk_profile}' risk profile using AI-blended signals.",
                "optimized_allocations": allocated_portfolio,
                "portfolio_metrics": {
                    "expected_annual_return_percent": round(expected_return * 100, 2),
                    "annual_volatility_percent": round(volatility * 100, 2),
                    "sharpe_ratio": round(sharpe, 3)
                },
                "metadata": {
                    "based_on_assets_id": str(asset_result.get("_id")),
                    "optimization_method": f"Mean-Variance (Target Volatility: {target_volatility})" if target_volatility else "Mean-Variance (Max Sharpe)",
                    "risk_model": "Ledoit-Wolf Covariance Shrinkage",
                    "generated_at": datetime.utcnow().isoformat(),
                }
            }
            self.logger.info("Successfully generated final optimized portfolio.")
            return final_report
        except Exception as e:
            self.logger.error(f"Optimization process failed catastrophically. Error: {e}")
            return None
