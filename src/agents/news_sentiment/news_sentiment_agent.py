# src/agents/news_sentiment/news_sentiment_agent.py

import ollama
import json
import re
from datetime import datetime
from typing import Dict, Optional, List

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

class NewsSentimentConfig:
    """Configuration constants for the News Sentiment Agent."""
    ALL_SECTORS = [
        "green_energy", "technology", "healthcare", "finance", "aerospace_defense", "real_estate",
        "consumer_goods", "energy_oil_gas", "automotive", "telecommunications", "materials_chemicals",
        "agriculture_food", "utilities", "education", "logistics_transportation",
        "industrial_manufacturing", "media_entertainment", "sports_recreation",
        "retail_ecommerce", "cybersecurity", "General Business"
    ]

class NewsSentimentAgent(BaseAgent):
    """
    Analyzes news sentiment and synthesizes it with user intent.
    """
    def __init__(self, results_collector, db_manager, model_name: str = DEFAULT_OLLAMA_MODEL):
        super().__init__(results_collector)
        self.db_manager = db_manager
        self.model_name = model_name
        self.logger.info(f"NewsSentimentAgent initialized with model: {self.model_name}")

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

    def _create_sector_summary_prompt(self, sector_name: str, headlines: List[str]) -> str:
        """Creates a prompt to summarize news headlines for a single sector."""
        headlines_str = "\n".join(f"- \"{title}\"" for title in headlines)
        return f"""
        Analyze the following news headlines for the '{sector_name}' sector.

        **HEADLINES:**
        {headlines_str}

        **INSTRUCTIONS:**
        1.  Read the headlines to understand the overall mood and key topics.
        2.  Calculate a `sentiment_score` from -1.0 (very negative) to 1.0 (very positive).
        3.  Write a non-empty, insightful, one-sentence `summary` explaining the reason for the score. **This summary is mandatory.**
        4.  Respond with a single, valid JSON object and nothing else.

        **EXAMPLE RESPONSE:**
        {{
          "sentiment_score": -0.4,
          "summary": "The sector faces headwinds from new regulatory announcements and reports of slowing consumer demand."
        }}

        **YOUR JSON RESPONSE:**
        """

    def _analyze_all_sectors(self) -> List[Dict]:
        """Iterates through all sectors, analyzing news sentiment for each."""
        self.logger.info("Starting Stage 1: Sector News Analysis")
        sector_overviews = []
        news_collection = self.db_manager.db["analyzed_news_headlines"]

        for i, sector in enumerate(NewsSentimentConfig.ALL_SECTORS):
            self.logger.info(f"Analyzing sector: {sector} ({i+1}/{len(NewsSentimentConfig.ALL_SECTORS)})")
            
            articles = list(news_collection.find({"llm_sector": sector}, {"title": 1, "_id": 0}))
            if not articles:
                self.logger.warning(f"No news found for sector: {sector}. Assigning neutral score.")
                sector_overviews.append({"sector": sector, "sentiment_score": 0.0, "summary": "No recent news available to analyze."})
                continue

            headlines = [article['title'] for article in articles if article.get('title')]
            prompt = self._create_sector_summary_prompt(sector, headlines)

            try:
                response = ollama.chat(model=self.model_name, messages=[{'role': 'user', 'content': prompt}], format='json')
                analysis = self._parse_llm_json_output(response['message']['content'])

                if analysis and analysis.get("summary"):
                    self.logger.info(f"Analysis successful for {sector}. Score: {analysis.get('sentiment_score', 0.0):.2f}")
                    sector_overviews.append({"sector": sector, **analysis})
                else:
                    self.logger.error(f"LLM failed to generate a valid summary for {sector}. Using default.")
                    sector_overviews.append({"sector": sector, "sentiment_score": 0.0, "summary": "AI analysis of news headlines failed."})

            except Exception as e:
                self.logger.error(f"Ollama call failed for {sector}: {e}")
                sector_overviews.append({"sector": sector, "sentiment_score": 0.0, "summary": f"An error occurred during analysis."})
        
        self.logger.info("Stage 1 complete. All sectors analyzed.")
        return sector_overviews

    def _create_final_synthesis_prompt(self, user_intent: Dict, sector_overviews: List[Dict]) -> str:
        """Creates the prompt to synthesize all data into a final recommendation."""
        intent_str = json.dumps({k: v for k, v in user_intent.items() if k != '_id'}, indent=2)
        summaries_str = json.dumps(sector_overviews, indent=2)
        return f"""
        You are a senior investment strategist writing a personalized investment report.

        **DATA PROVIDED:**
        1.  **Client Profile**: {intent_str}
        2.  **Full Market Overview (News Sentiment)**: {summaries_str}

        **YOUR TASK & INSTRUCTIONS:**
        1.  **Analyze the Full Market Overview.** Do not just focus on the client's preferred sectors. As an expert, if a sector the client *didn't* mention has very strong positive sentiment, you should recommend it.
        2.  **Select Top Recommendations.** Choose the 2-3 most promising sectors for this client. Base your decision primarily on the highest `sentiment_score`, but also consider the client's `risk_profile`.
        3.  **Write High-Quality Reasons.** For each `top_recommendation`, write a new, insightful `recommendation_reason` that connects the sector's news summary to the client's goals. Be specific.
        4.  **Create an Executive Summary.** Write a professional, 2-3 sentence paragraph summarizing your findings and overall strategy.
        5.  **Adhere to Exclusions.** You MUST NOT recommend any sector listed in the client's `excluded_sectors`.
        6.  **Format Your Output.** Your entire response must be a single, valid JSON object.

        **JSON OUTPUT STRUCTURE:**
        {{
          "executive_summary": "...",
          "top_recommendations": [
            {{ "sector": "...", "sentiment_score": 0.0, "recommendation_reason": "..." }}
          ],
          "full_market_analysis": {{ "sector_name_1": {{ "sentiment_score": 0.0, "news_summary": "..." }} }}
        }}
        """

    def run(self, user_intent: dict) -> Optional[dict]:
        """
        Executes the full two-stage process to generate an investment recommendation.
        
        Args:
            user_intent: The user's investment profile document from the database.
            
        Returns:
            A dictionary representing the final recommendation report, or None on failure.
        """
        sector_overviews = self._analyze_all_sectors()

        self.logger.info("Starting Stage 2: Final Report Synthesis")
        market_analysis_dict = {item['sector']: {'sentiment_score': item['sentiment_score'], 'news_summary': item['summary']} for item in sector_overviews}
        prompt = self._create_final_synthesis_prompt(user_intent, sector_overviews)

        self.logger.info("Generating final recommendation report...")
        try:
            response = ollama.chat(model=self.model_name, messages=[{'role': 'user', 'content': prompt}], format='json')
            final_report = self._parse_llm_json_output(response['message']['content'])

            if final_report and final_report.get("top_recommendations"):
                final_report['full_market_analysis'] = market_analysis_dict
                final_report['metadata'] = {
                    "based_on_intent_id": str(user_intent.get('_id')),
                    "generated_at": datetime.utcnow().isoformat()
                }
                self.logger.info("Final recommendation report generated successfully.")
                return final_report
            else:
                self.logger.error("LLM failed to generate a valid final report structure.")
                return None
        except Exception as e:
            self.logger.error(f"An unexpected error occurred during final synthesis: {e}")
            return None
