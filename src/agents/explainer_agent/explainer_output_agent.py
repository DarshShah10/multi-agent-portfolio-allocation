
# src/agents/explainer_agent/explainer_output_agent.py

import os
import openai
import ollama
import json
import re
from datetime import datetime
from typing import Dict, Optional, Any
from dotenv import load_dotenv

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

load_dotenv()

class ExplainerConfig:
    """Configuration constants for the Explainer Agent."""
    PRIMARY_MODEL_DEFAULT = "google/gemini-pro-1.5"

class ExplainerAgent(BaseAgent):
    """
    Synthesizes the entire pipeline's output into a clear, human-readable investment memo.
    """
    def __init__(self, results_collector, db_manager, model_name: str = DEFAULT_OLLAMA_MODEL):
        super().__init__(results_collector)
        self.db_manager = db_manager
        self.primary_model_name = os.getenv("OPENROUTER_MODEL_NAME", ExplainerConfig.PRIMARY_MODEL_DEFAULT)
        self.fallback_model_name = model_name
        
        openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        if not openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables.")
        self.primary_client = openai.OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_api_key)
        
        self.logger.info("ExplainerAgent initialized.")
        self.logger.info(f"  - Primary Model: {self.primary_model_name} (via OpenRouter)")
        self.logger.info(f"  - Fallback Model: {self.fallback_model_name} (via Ollama)")

    def _call_llm_with_fallback(self, prompt: str) -> Optional[Dict[str, Any]]:
        """Tries the primary model first, then falls back to the local model."""
        self.logger.info(f"Attempting LLM call with primary model: {self.primary_model_name}")
        try:
            response = self.primary_client.chat.completions.create(
                model=self.primary_model_name,
                messages=[
                    {'role': 'system', 'content': 'You are an expert financial advisor writing a clear, compelling investment memo. Respond ONLY with the requested JSON object.'},
                    {'role': 'user', 'content': prompt}
                ],
                response_format={"type": "json_object"}
            )
            self.logger.info("Primary model succeeded.")
            return json.loads(response.choices[0].message.content)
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

    def _create_memo_prompt(self, full_context: Dict[str, Any]) -> str:
        """Builds the sophisticated prompt to guide the LLM in writing the investment memo."""
        context_for_prompt = {
            "user_profile": full_context['intent'],
            "macro_outlook": full_context['macro']['market_outlook'],
            "macro_advice": full_context['macro']['strategic_advice'],
            "investment_thesis": full_context['assets']['metadata']['investment_thesis'],
            "optimized_portfolio": full_context['optimized']['optimized_allocations'],
            "portfolio_metrics": full_context['optimized']['portfolio_metrics']
        }
        context_str = json.dumps(context_for_prompt, indent=2, default=str)
        
        return f"""
        You are an expert financial advisor and a brilliant communicator. Your task is to transform a large, complex blob of financial data and AI analysis into a simple, clear, and compelling investment memo for a client.

        **FULL DATA CONTEXT:**
        {context_str}

        **YOUR TASK: Write the Investment Memo**
        Follow this structure precisely. Write in a friendly, professional, and confident tone. Explain the 'why' behind each decision.

        1.  **`memo_title`**: A personalized title like "Your Investment Plan for [Current Month and Year]".
        2.  **`introduction`**: A brief (1-2 sentence) welcome acknowledging the user's initial request (e.g., "Thank you for sharing your goal of investing ${{{{user_profile.capital}}}} with a {{{{user_profile.risk_profile}}}} risk tolerance...").
        3.  **`market_summary`**: In simple terms, what is our take on the current market? Use the `macro_outlook` and `macro_advice` to explain if we are being aggressive or cautious, and why.
        4.  **`our_strategy`**: This is the core 'why'. Explain the `investment_thesis` in plain English. For example, "Based on the market conditions, we've developed a strategy focused on two key areas: [Thesis Theme 1] and [Thesis Theme 2]...".
        5.  **`portfolio_breakdown`**: A list of the assets in the `optimized_portfolio`. For each asset:
            -   **`ticker`**, **`company_name`**: Copy these directly.
            -   **`allocation_percentage`**: Format the `weight` from the input as a percentage string (e.g., "45.2%").
            -   **`allocated_capital`**: Format the capital as a currency string with commas (e.g., "$33,907.50").
            -   **`investment_rationale`**: This is crucial. Write a powerful, 1-2 sentence justification for *why this specific company was chosen*. Connect it back to `our_strategy` and the `market_summary`. Avoid generic descriptions.
        6.  **`projected_performance`**: Briefly summarize the `portfolio_metrics`, explaining what expected return and volatility mean for the user.
        7.  **`next_steps`**: A clear, single-sentence call to action, like "The next step is to fund your account and purchase these assets according to the specified allocations."

        **FINAL JSON OUTPUT FORMAT (Respond ONLY with this JSON object):**
        {{
          "memo_title": "...",
          "introduction": "...",
          "market_summary": "...",
          "our_strategy": "...",
          "portfolio_breakdown": [
            {{
              "ticker": "...", "company_name": "...", "allocation_percentage": "...", "allocated_capital": "...", "investment_rationale": "..."
            }}
          ],
          "projected_performance": "...",
          "next_steps": "..."
        }}
        """

    def run(self, intent_result: dict, sentiment_result: dict, macro_result: dict, asset_result: dict, portfolio_result: dict) -> Optional[Dict[str, Any]]:
        """
        Executes the full explanation generation pipeline.
        """
        full_context = {
            "intent": intent_result,
            "sentiment": sentiment_result,
            "macro": macro_result,
            "assets": asset_result,
            "optimized": portfolio_result
        }

        prompt = self._create_memo_prompt(full_context)
        final_memo = self._call_llm_with_fallback(prompt)

        if final_memo and final_memo.get('portfolio_breakdown'):
            final_memo['metadata'] = {
                "based_on_intent_id": str(intent_result.get("_id")),
                "based_on_sentiment_id": str(sentiment_result.get("_id")),
                "based_on_macro_id": str(macro_result.get("_id")),
                "based_on_assets_id": str(asset_result.get("_id")),
                "based_on_optimized_portfolio_id": str(portfolio_result.get("_id")),
                "generated_at": datetime.utcnow().isoformat(),
            }
            self.logger.info("Successfully generated final investment memo.")
            return final_memo
        else:
            self.logger.error("LLM failed to generate a valid investment memo after all attempts.")
            return None
