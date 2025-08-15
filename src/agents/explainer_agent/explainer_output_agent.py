# src/agents/explainer_agent/explainer_output_agent.py

import os
import openai
import ollama
import json
from datetime import datetime
from typing import Dict, Optional, Any
from dotenv import load_dotenv
import logging

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

load_dotenv()

class ExplainerConfig:
    """Configuration constants for the Explainer Agent."""
    PRIMARY_MODEL_DEFAULT = "google/gemini-pro-1.5"

class ExplainerAgent(BaseAgent):
    """
    Synthesizes the pipeline's output into an investment memo with an explainability trace.
    """
    def __init__(self, db_manager, results_collector=None, model_name: str = DEFAULT_OLLAMA_MODEL):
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

    def _call_llm_with_fallback(self, full_context: Dict[str, Any], is_error: bool) -> Optional[Dict[str, Any]]:
        """
        Tries the primary model first with a detailed prompt. If it fails, it uses a
        simpler prompt with the fallback Ollama model.
        """
        self.logger.info("Attempting LLM call with primary model...")
        
        # Step 1: Determine the correct prompt for the primary model
        if is_error:
            primary_prompt = self._create_error_memo_prompt(full_context)
        else:
            primary_prompt = self._create_success_memo_prompt(full_context)

        # Step 2: Try the primary model
        try:
            response = self.primary_client.chat.completions.create(
                model=self.primary_model_name,
                messages=[
                    {'role': 'system', 'content': 'You are an expert financial advisor and Explainable AI (XAI) system. Respond ONLY with the requested JSON object.'},
                    {'role': 'user', 'content': primary_prompt}
                ],
                response_format={"type": "json_object"}
            )
            self.logger.info("Primary model succeeded.")
            return json.loads(response.choices[0].message.content)
        
        except Exception as e:
            self.logger.warning(f"Primary model failed: {e}. Switching to fallback model...")
            
            # Step 3: If primary fails, determine the correct prompt for the fallback model
            if is_error:
                # For errors, the prompt is already simple, so we can reuse it.
                fallback_prompt = primary_prompt
            else:
                fallback_prompt = self._create_fallback_memo_prompt(full_context)

            # Step 4: Try the fallback model
            try:
                response = ollama.chat(
                    model=self.fallback_model_name,
                    messages=[{'role': 'user', 'content': fallback_prompt}],
                    format='json'
                )
                self.logger.info("Fallback model succeeded.")
                # The output from Ollama might be a string that needs to be loaded into a dict
                raw_content = response['message']['content']
                return json.loads(raw_content)
            except Exception as ollama_e:
                self.logger.error(f"Fallback model also failed: {ollama_e}")
                self.logger.error(f"Content that failed parsing: {raw_content}")
                return None

    def _create_success_memo_prompt(self, full_context: Dict[str, Any]) -> str:
        """Builds a detailed prompt for the primary LLM to generate a full investment memo."""
        context_for_prompt = {
            "user_profile": full_context['intent'],
            "macro_outlook": full_context['macro'].get('market_outlook'),
            "strategic_advice": full_context['macro'].get('strategic_advice'),
            "investment_thesis": full_context['assets']['metadata'].get('investment_thesis'),
            "optimized_portfolio": full_context['optimized'].get('optimized_allocations'),
            "portfolio_metrics": full_context['optimized'].get('portfolio_metrics')
        }
        context_str = json.dumps(context_for_prompt, indent=2, default=str)

        return f"""
        You are an expert financial advisor and an Explainable AI (XAI) system.
        Create a clear investment memo and explain how each part was derived from the provided data.

        **FULL DATA CONTEXT:**
        {context_str}

        **TASK 1: INVESTMENT MEMO**
        Follow this EXACT JSON structure for the memo:
        {{
          "memo_title": "Your Personalized Investment Plan",
          "introduction": "A brief intro based on the user's profile and goals.",
          "market_summary": "Summarize the 'macro_outlook' and 'strategic_advice'.",
          "our_strategy": "Explain the 'investment_thesis' and how it guides the portfolio.",
          "portfolio_breakdown": [
            {{
              "ticker": "...", "company_name": "...", "allocation_percentage": "...",
              "allocated_capital": "...", "investment_rationale": "Why this asset was chosen."
            }}
          ],
          "projected_performance": "Explain the 'portfolio_metrics' in simple terms.",
          "next_steps": "Provide clear, actionable next steps for the user."
        }}

        **TASK 2: EXPLANATION TRACE**
        After the memo, include an 'explanation_trace' object that lists each memo section,
        states which input data influenced it, and explains WHY.

        **FINAL JSON OUTPUT (Respond ONLY with this JSON object):**
        {{
          "memo_title": "...", "introduction": "...", "market_summary": "...", "our_strategy": "...",
          "portfolio_breakdown": [...], "projected_performance": "...", "next_steps": "...",
          "explanation_trace": {{
            "introduction": "Derived from user_profile (risk, goals, capital).",
            "market_summary": "Derived from macro_outlook and strategic_advice.",
            "our_strategy": "Derived from investment_thesis.",
            "portfolio_breakdown": "Derived from optimized_portfolio, linking each asset to the strategy.",
            "projected_performance": "Derived from portfolio_metrics.",
            "next_steps": "General best-practice advice."
          }}
        }}
        """

    def _create_fallback_memo_prompt(self, full_context: Dict[str, Any]) -> str:
        """Builds a simplified prompt for the fallback LLM (Ollama)."""
        context_for_prompt = {
            "user_profile": full_context['intent'],
            "macro_outlook": full_context['macro'].get('market_outlook'),
            "investment_thesis": full_context['assets']['metadata'].get('investment_thesis'),
            "optimized_portfolio": full_context['optimized'].get('optimized_allocations')
        }
        context_str = json.dumps(context_for_prompt, indent=2, default=str)

        return f"""
        You are a financial advisor. Based on the data below, create an investment memo.

        **DATA:**
        {context_str}

        **TASK:**
        Generate a JSON object with the following keys.
        - "memo_title": A title for the investment plan.
        - "introduction": A brief introduction.
        - "market_summary": A summary of the market outlook.
        - "our_strategy": A summary of the investment thesis.
        - "portfolio_breakdown": A list of assets and their allocations.
        - "projected_performance": A brief note on potential performance.
        - "next_steps": Actionable next steps.
        - "explanation_trace": A simple object explaining data sources for each section.

        Respond with ONLY the JSON object.
        """

    def _create_error_memo_prompt(self, full_context: Dict[str, Any]) -> str:
        """Builds a prompt to explain a portfolio optimization failure."""
        context_for_prompt = {
            "user_profile": full_context.get('intent'),
            "optimization_error": full_context.get('optimized', {})
        }
        context_str = json.dumps(context_for_prompt, indent=2, default=str)

        return f"""
        You are an expert financial advisor explaining a technical failure to a client.
        Your task is to create a clear, non-technical explanation for why the investment
        portfolio could not be created using the provided context.

        **DATA CONTEXT:**
        {context_str}

        **TASK: EXPLAIN THE FAILURE**
        Follow this EXACT JSON structure:
        {{
          "memo_title": "Investment Analysis Update: Action Required",
          "introduction": "Start by stating that while we analyzed the market based on their goals, a technical issue prevented us from creating a final portfolio.",
          "problem_summary": "Clearly explain what went wrong. Rephrase the 'reason' from the 'optimization_error' in plain English. Avoid jargon.",
          "next_steps": "Advise the user to try a less constrained query (e.g., a different risk level or broader investment theme) or to report the issue."
        }}

        **FINAL JSON OUTPUT (Respond ONLY with this JSON object):**
        {{
          "memo_title": "...", "introduction": "...", "problem_summary": "...", "next_steps": "..."
        }}
        """

    def run(self, intent_result: dict, sentiment_result: dict, macro_result: dict, asset_result: dict, portfolio_result: dict) -> Optional[Dict[str, Any]]:
        """Executes the full explanation generation pipeline with XAI reasoning."""
        full_context = {
            "intent": intent_result, "sentiment": sentiment_result, "macro": macro_result,
            "assets": asset_result, "optimized": portfolio_result
        }

        is_error = portfolio_result.get("status") == "error"
        
        if is_error:
            self.logger.warning("Portfolio optimization failed. Generating an error explanation memo.")
        else:
            self.logger.info("Portfolio optimization succeeded. Generating the final investment memo.")

        final_memo = self._call_llm_with_fallback(full_context, is_error)

        if not final_memo:
            self.logger.error("LLM call failed to produce any output for the final memo.")
            self.results_collector.add_result("Explainer", {"status": "error", "reason": "LLM failed to generate memo"})
            return None # Explicitly return None

        # Add metadata regardless of success or failure
        final_memo['metadata'] = {
            "generated_at": datetime.utcnow().isoformat(),
            "based_on_intent_id": str(intent_result.get("_id")),
            "based_on_sentiment_id": str(sentiment_result.get("_id")),
            "based_on_macro_id": str(macro_result.get("_id")),
            "based_on_assets_id": str(asset_result.get("_id")),
            "based_on_optimized_portfolio_id": str(portfolio_result.get("_id")),
        }

        # Validate the generated output
        if is_error:
            if final_memo.get('problem_summary'):
                self.logger.info("Successfully generated failure explanation memo.")
            else:
                self.logger.error("LLM failed to generate a valid failure explanation memo.")
                final_memo['status'] = 'error' # Add status for downstream consumers
        else:
            # Looser validation for fallback
            if not (final_memo.get('portfolio_breakdown') and final_memo.get('explanation_trace')):
                self.logger.error("LLM failed to generate a valid investment memo with all required fields.")
                final_memo['status'] = 'error'
            else:
                self.logger.info("Successfully generated final investment memo with explanations.")
        
        self.results_collector.add_result("Explainer", final_memo)
        return final_memo