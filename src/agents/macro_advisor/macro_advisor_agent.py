
# src/agents/macro_advisor/macro_advisor_agent.py

import os
import yfinance as yf
from fredapi import Fred
import ollama
import json
import re
from datetime import datetime
from typing import Dict, Optional, List, Any
from dotenv import load_dotenv

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

load_dotenv()

class MacroAdvisorConfig:
    """Configuration constants for the Macro Advisor Agent."""
    ALL_SECTORS = [
        "green_energy", "technology", "healthcare", "finance", "aerospace_defense", "real_estate",
        "consumer_goods", "energy_oil_gas", "automotive", "telecommunications", "materials_chemicals",
        "agriculture_food", "utilities", "education", "logistics_transportation",
        "industrial_manufacturing", "media_entertainment", "sports_recreation",
        "retail_ecommerce", "cybersecurity", "General Business"
    ]
    FRED_SERIES_IDS = {
        "cpi_inflation_yoy": "CPIAUCSL",
        "10yr_treasury_yield": "DGS10",
        "real_gdp_growth_qoq": "GDPC1"
    }
    YFINANCE_TICKER = {"vix_volatility_index": "^VIX"}

class MacroAdvisorAgent(BaseAgent):
    """
    Analyzes macroeconomic data to generate a market outlook.
    """
    def __init__(self, results_collector, db_manager, model_name: str = DEFAULT_OLLAMA_MODEL):
        super().__init__(results_collector)
        self.db_manager = db_manager
        self.model_name = model_name
        self.fred_api_key = os.getenv("FRED_API_KEY")
        if not self.fred_api_key:
            raise ValueError("FRED_API_KEY not found in environment variables.")
        self.fred = Fred(api_key=self.fred_api_key)
        self.logger.info(f"MacroAdvisorAgent initialized with model: {self.model_name}")

    def _get_fred_data(self) -> Dict[str, Any]:
        """Fetches and processes data from FRED."""
        self.logger.info("Fetching data from FRED...")
        data: Dict[str, Any] = {}
        try:
            cpi = self.fred.get_series(MacroAdvisorConfig.FRED_SERIES_IDS['cpi_inflation_yoy'])
            data['cpi_inflation_yoy'] = round(((cpi.iloc[-1] / cpi.iloc[-13]) - 1) * 100, 2)
            yield_10yr = self.fred.get_series(MacroAdvisorConfig.FRED_SERIES_IDS['10yr_treasury_yield'])
            data['10yr_treasury_yield'] = round(yield_10yr.iloc[-1], 2)
            gdp = self.fred.get_series(MacroAdvisorConfig.FRED_SERIES_IDS['real_gdp_growth_qoq'])
            data['real_gdp_growth_qoq'] = round(((gdp.iloc[-1] / gdp.iloc[-2]) - 1) * 100, 2)
            self.logger.info(f"FRED Data Fetched: {data}")
            return data
        except Exception as e:
            self.logger.error(f"Failed to fetch or process data from FRED: {e}")
            return {key: None for key in MacroAdvisorConfig.FRED_SERIES_IDS.keys()}

    def _get_yfinance_data(self) -> Dict[str, Any]:
        """Fetches VIX data from Yahoo Finance."""
        self.logger.info("Fetching VIX data from Yahoo Finance...")
        try:
            ticker = yf.Ticker(MacroAdvisorConfig.YFINANCE_TICKER['vix_volatility_index'])
            hist = ticker.history(period="5d")
            if hist.empty:
                self.logger.warning("Yahoo Finance returned empty history for VIX.")
                return {'vix_volatility_index': None}
            latest_vix = hist['Close'].iloc[-1]
            data = {'vix_volatility_index': round(latest_vix, 2)}
            self.logger.info(f"Yahoo Finance Data Fetched: {data}")
            return data
        except Exception as e:
            self.logger.error(f"Failed to fetch data from Yahoo Finance: {e}")
            return {'vix_volatility_index': None}

    def _create_llm_prompt(self, macro_data: Dict) -> str:
        """Creates the prompt for the LLM to analyze the macro data."""
        data_str = json.dumps(macro_data, indent=2)
        sectors_str = ", ".join(MacroAdvisorConfig.ALL_SECTORS)
        return f"""
        You are a senior macroeconomic strategist. Your task is to analyze key economic indicators and provide a market outlook and sector-specific biases.

        **CURRENT MACROECONOMIC DATA:**
        {data_str}

        **INTERPRETATION GUIDE:**
        - **High Inflation (>3%) & High Interest Rates (>4%)**: Generally negative for growth stocks (e.g., Technology) and favors defensive/value stocks (e.g., Utilities, Healthcare). Considered "Risk-Off".
        - **Low Inflation (<3%) & Low Interest Rates (<3%)**: Generally positive for growth stocks as borrowing is cheap. Considered "Risk-On".
        - **High VIX (>20)**: High market fear and volatility. Favors defensive sectors.
        - **Low VIX (<15)**: Market stability. Favors growth and riskier assets.
        - **Strong GDP Growth (>2%)**: Strong economy, good for most sectors, especially cyclicals (e.g., Automotive, Industrials).
        - **Weak GDP Growth (<1%)**: Slowing economy, favors defensive sectors.

        **YOUR TASK:**
        1.  Determine a high-level `market_outlook` (e.g., "Risk-On", "Risk-Off", "Neutral", "Cautiously Optimistic").
        2.  Write a concise `strategic_advice` paragraph explaining your reasoning.
        3.  For EACH sector provided, assign a `bias_score` from -1.0 (very unfavorable) to +1.0 (very favorable) based on the macro environment.
        4.  Respond ONLY with a single, valid JSON object.

        **Sectors to Analyze:** {sectors_str}

        **JSON OUTPUT FORMAT:**
        {{
          "market_outlook": "...",
          "strategic_advice": "...",
          "sector_biases": {{
            "green_energy": 0.0,
            "technology": 0.0,
            ...
          }}
        }}
        """

    def _parse_llm_json_output(self, response_text: str) -> Optional[Dict]:
        """Robustly parses a JSON object from a raw string."""
        match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if not match:
            self.logger.warning(f"LLM output contained no JSON object. Output: {response_text}")
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            self.logger.error(f"LLM output appeared to be JSON but failed to parse. Content: {match.group(0)}")
            return None

    def run(self, intent_result: dict) -> Optional[Dict]:
        """
        Executes the full macro analysis pipeline.
        """
        self.logger.info("Starting macro analysis pipeline...")
        fred_data = self._get_fred_data()
        yf_data = self._get_yfinance_data()
        
        macro_data = {**fred_data, **yf_data}
        if any(v is None for v in macro_data.values()):
            self.logger.error("Failed to gather one or more key macroeconomic indicators. Aborting analysis.")
            return None
            
        prompt = self._create_llm_prompt(macro_data)
        
        self.logger.info("Generating macro analysis with LLM...")
        try:
            response = ollama.chat(model=self.model_name, messages=[{'role': 'user', 'content': prompt}], format='json')
            analysis_report = self._parse_llm_json_output(response['message']['content'])

            if analysis_report and analysis_report.get("sector_biases"):
                final_report = {
                    "market_outlook": analysis_report.get("market_outlook", "Unknown"),
                    "strategic_advice": analysis_report.get("strategic_advice", "No advice generated."),
                    "key_indicators": macro_data,
                    "sector_biases": analysis_report.get("sector_biases", {}),
                    "metadata": {
                        "based_on_intent_id": intent_result.get("_id"),
                        "generated_at": datetime.utcnow().isoformat(),
                        "model_used": self.model_name
                    }
                }
                self.logger.info("Macro analysis report generated successfully.")
                return final_report
            else:
                self.logger.error("LLM failed to generate a valid analysis report structure.")
                return None
        except Exception as e:
            self.logger.error(f"An unexpected error occurred during LLM analysis: {e}")
            return None
