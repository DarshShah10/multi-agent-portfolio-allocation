# FILE: src/agents/asset_selector/asset_selector_agent.py
# --- UPGRADED AND REFACTORED ---

import os
import yfinance as yf
import openai
import ollama
import json
import re
import time
from datetime import datetime
from typing import Dict, Optional, List, Any
from dotenv import load_dotenv

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

load_dotenv()

class AssetSelectorConfig:
    """Configuration constants for the Asset Selector Agent."""
    PRIMARY_MODEL_DEFAULT = "google/gemini-pro-1.5"
    RISK_FILTERS = {
        "low": {"beta_max": 1.0, "min_market_cap": 50e9, "require_positive_pe": True},
        "medium": {"beta_min": 0.8, "beta_max": 1.5, "min_market_cap": 10e9, "require_positive_pe": False},
        "high": {"beta_min": 1.2, "min_market_cap": 1e9, "require_positive_pe": False}
    }

class AssetSelectorAgent(BaseAgent):
    """
    Selects and allocates capital to specific assets.
    """
    def __init__(self, results_collector, db_manager, model_name: str = DEFAULT_OLLAMA_MODEL):
        super().__init__(results_collector)
        self.db_manager = db_manager
        self.primary_model_name = os.getenv("OPENROUTER_MODEL_NAME", AssetSelectorConfig.PRIMARY_MODEL_DEFAULT)
        self.fallback_model_name = model_name
        
        openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables.")
        self.primary_client = openai.OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_api_key)
        
        self.logger.info("AssetSelectorAgent initialized.")
        self.logger.info(f"  - Primary Model: {self.primary_model_name} (via OpenRouter)")
        self.logger.info(f"  - Fallback Model: {self.fallback_model_name} (via Ollama)")

    def _call_llm_with_fallback(self, prompt: str, step_name: str) -> Optional[Dict]:
        """Tries the primary model first, then falls back to the local model."""
        self.logger.info(f"Attempting LLM call for {step_name} with primary model: {self.primary_model_name}")
        try:
            response = self.primary_client.chat.completions.create(
                model=self.primary_model_name,
                messages=[
                    {'role': 'system', 'content': 'You are a world-class financial analyst. Respond ONLY with a single, valid JSON object.'},
                    {'role': 'user', 'content': prompt}
                ],
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            self.logger.info("Primary model succeeded.")
            return json.loads(content)
        except Exception as e:
            self.logger.warning(f"Primary model failed: {e.__class__.__name__}. Switching to fallback...")
            try:
                response = ollama.chat(
                    model=self.fallback_model_name,
                    messages=[{'role': 'user', 'content': prompt}],
                    format='json'
                )
                self.logger.info("Fallback model succeeded.")
                return json.loads(response['message']['content'])
            except Exception as ollama_e:
                self.logger.error(f"Fallback model '{self.fallback_model_name}' also failed: {ollama_e.__class__.__name__}")
                return None

    def _step_1_generate_thesis(self, strategic_data: Dict) -> Optional[Dict]:
        """CoT Step 1: Synthesize all inputs into a focused investment thesis."""
        prompt = f"""
        Analyze the provided data to synthesize a focused investment thesis.
        **Data:**
        1. Client Profile: {json.dumps(strategic_data['intent'], default=str)}
        2. Macro Report: {json.dumps(strategic_data['macro'], default=str)}
        3. Sector Recommendations: {json.dumps(strategic_data['recommendation'], default=str)}
        
        **Instructions:**
        Based on all the data, identify 2-3 critical investment themes (e.g., "AI-driven healthcare efficiency," "Cybersecurity for national defense") and a list of specific, niche industries to focus on (e.g., "Genomic Sequencing," "Cloud Security," "EV Charging Infrastructure").
        Respond with a JSON object: {{"investment_thesis": "...", "focus_industries": ["..."]}}
        """
        return self._call_llm_with_fallback(prompt, "Thesis Generation")

    def _step_2_brainstorm_tickers(self, thesis: Dict) -> List[str]:
        """CoT Step 2: Brainstorm a broad list of relevant stock tickers based on the thesis."""
        prompt = f"""
        Based on this investment thesis, brainstorm a list of 15-20 relevant US-listed stock tickers.
        **Investment Thesis:** {json.dumps(thesis)}
        **Instructions:**
        Suggest tickers for established leaders and disruptive innovators within the `focus_industries`.
        Respond with a JSON object: {{"tickers": ["TICKER1", "TICKER2", ...]}}
        """
        response = self._call_llm_with_fallback(prompt, "Ticker Brainstorming")
        tickers = response.get('tickers') if response else []
        if isinstance(tickers, list) and tickers:
            self.logger.info(f"LLM brainstormed {len(tickers)} potential tickers.")
            return list(set(t.upper() for t in tickers))
        self.logger.error("LLM did not return a valid list of tickers.")
        return []

    def _step_3_verify_and_filter(self, tickers: List[str], risk_profile: str) -> List[Dict]:
        """CoT Step 3: Verify tickers with yfinance and filter them based on the user's risk profile."""
        self.logger.info(f"Verifying and filtering {len(tickers)} candidates for '{risk_profile}' risk...")
        verified_stocks: List[Dict[str, Any]] = []
        for i, ticker in enumerate(tickers):
            self.logger.debug(f"Verifying {ticker} ({i+1}/{len(tickers)})...")
            try:
                stock_info = yf.Ticker(ticker).info
                if all(k in stock_info for k in ['longName', 'marketCap']) and stock_info['marketCap'] is not None:
                    verified_stocks.append({
                        "ticker": ticker, "company_name": stock_info.get('longName'), "sector": stock_info.get('sector'),
                        "market_cap": stock_info.get('marketCap'), "pe_ratio": stock_info.get('trailingPE'), "beta": stock_info.get('beta')
                    })
                time.sleep(0.05)
            except Exception:
                continue
        
        self.logger.info(f"Successfully fetched data for {len(verified_stocks)} tickers.")
        
        filter_params = AssetSelectorConfig.RISK_FILTERS.get(risk_profile, AssetSelectorConfig.RISK_FILTERS['medium'])
        filtered_stocks = [
            s for s in verified_stocks
            if (s.get('market_cap', 0) > filter_params['min_market_cap']) and
               (not filter_params.get('beta_min') or (s.get('beta') and s['beta'] > filter_params['beta_min'])) and
               (not filter_params.get('beta_max') or (s.get('beta') and s['beta'] < filter_params['beta_max'])) and
               (not filter_params.get('require_positive_pe') or (s.get('pe_ratio') and s['pe_ratio'] > 0))
        ]
        
        self.logger.info(f"{len(filtered_stocks)} stocks passed the '{risk_profile}' risk filter.")
        return filtered_stocks

    def _step_4_final_selection(self, thesis: Dict, candidates: List[Dict], capital: int) -> Optional[Dict]:
        """CoT Step 4: Make the final selection and capital allocation."""
        prompt = f"""
        You are a decisive portfolio manager constructing a final, allocated portfolio.
        **Context:**
        1. Investment Thesis: {json.dumps(thesis)}
        2. Total Capital to Allocate: ${capital:,.2f}
        3. Vetted Candidate Stocks: {json.dumps(candidates, default=str)}
        
        **Task:**
        Select the best 3-5 stocks from the candidates. Allocate the total capital among them, including a possible `cash_position` if market conditions are uncertain or no stocks are a perfect fit. For each selected stock, write a powerful, specific justification. 
        
        **JSON Output Format:**
        {{
          "portfolio_summary": "A 1-2 sentence summary of the final portfolio strategy.",
          "allocated_portfolio": [{{ "ticker": "...", "company_name": "...", "allocated_capital": 0, "justification": "..." }}],
          "cash_position": 0
        }}
        """
        return self._call_llm_with_fallback(prompt, "Final Selection & Allocation")

    def run(self, intent_result: dict, sentiment_result: dict, macro_result: dict) -> Optional[Dict]:
        """
        Executes the full asset selection and allocation pipeline.
        """
        strategic_data = {
            "intent": intent_result,
            "recommendation": sentiment_result,
            "macro": macro_result
        }

        thesis = self._step_1_generate_thesis(strategic_data)
        if not thesis: return None

        tickers = self._step_2_brainstorm_tickers(thesis)
        if not tickers: return None
        
        risk_profile = strategic_data['intent'].get('risk_profile', 'medium')
        candidates = self._step_3_verify_and_filter(tickers, risk_profile)
        if not candidates:
            self.logger.error("No stocks remained after verification and filtering.")
            return None
        
        capital = strategic_data['intent'].get('capital')
        if not capital:
            self.logger.error("User intent document does not specify 'capital' to invest.")
            return None
        
        final_portfolio = self._step_4_final_selection(thesis, candidates, capital)
        if final_portfolio and final_portfolio.get('allocated_portfolio'):
            final_portfolio['metadata'] = {
                "based_on_intent_id": str(strategic_data['intent'].get("_id")),
                "based_on_sentiment_id": str(strategic_data['recommendation'].get("_id")),
                "based_on_macro_id": str(strategic_data['macro'].get("_id")),
                "investment_thesis": thesis,
                "candidates_considered": [c['ticker'] for c in candidates],
                "generated_at": datetime.utcnow().isoformat(),
            }
            self.logger.info("Final portfolio selection and allocation complete.")
            return final_portfolio
        else:
            self.logger.error("LLM failed to generate a valid final portfolio structure.")
            return None
