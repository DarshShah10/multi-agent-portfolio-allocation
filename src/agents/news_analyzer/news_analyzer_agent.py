import os
import requests
import ollama
import json
import re
from datetime import datetime
from dotenv import load_dotenv
from typing import List, Dict, Optional

# --- PART 1: FETCHING THE NEWS ---

class NewsFetcher:
    """A robust client for fetching news from the NewsAPI."""
    BASE_URL = "https://newsapi.org/v2/"

    def __init__(self):
        load_dotenv()
        self.api_key = os.getenv("NEWS_API_KEY")
        if not self.api_key:
            raise ValueError("[ERROR] NEWS_API_KEY not found in .env file.")

    def _make_request(self, endpoint: str, params: Dict) -> Optional[List[Dict]]:
        """A private helper method to make and handle API requests."""
        params['apiKey'] = self.api_key
        url = self.BASE_URL + endpoint

        try:
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "error":
                print(f"[API ERROR] NewsAPI: {data.get('message')}")
                return None
            return data.get("articles", [])
        except Exception as e:
            print(f"[ERROR] Failed to fetch news for params {params}: {e}")
            return None

    def get_top_headlines(self, category: str, country: str = 'us') -> Optional[List[Dict]]:
        """Fetches the current top headlines for a specific category."""
        print(f"[INFO] Fetching top headlines for category: '{category}'...")
        params = {
            'country': country,
            'category': category,
            'pageSize': 100 # Get max results
        }
        return self._make_request('top-headlines', params)

# --- PART 2: ANALYZING THE NEWS WITH OLLAMA ---

class NewsAnalyzer:
    """Uses a local Ollama model to analyze and structure news articles."""
    
    def __init__(self, model_name: str = 'llama3.2:latest'):
        self.model_name = model_name
        print(f"[INFO] Initializing NewsAnalyzer with Ollama model: {self.model_name}")
        try:
            ollama.list()
        except Exception:
            raise RuntimeError("[ERROR] Could not connect to Ollama. Is the Ollama application running?")

    def _create_prompt(self, title: str, description: str) -> str:
        """Creates the precise prompt for the LLM."""
        return f"""
        Analyze the following business news article.
        Article Title: "{title}"
        Article Description: "{description}"

        Perform these tasks:
        1.  Determine the primary economic sector this news relates to. Choose from: green_energy, technology, healthcare, finance, aerospace_defense, real_estate, consumer_goods, energy_oil_gas, automotive, telecommunications, materials_chemicals, agriculture_food, utilities, education, logistics_transportation, industrial_manufacturing, media_entertainment, sports_recreation, retail_ecommerce, cybersecurity, or General Business.
        2.  Provide a sentiment score from -1.0 (extremely bearish/negative) to 1.0 (extremely bullish/positive).
        3.  Extract a list of 3-5 relevant keywords or entities (companies, people, products).

        Provide your response ONLY in this exact JSON format. Do not include any other text or explanations.
        {{
          "sector": "...",
          "sentiment_score": 0.0,
          "keywords": ["...", "...", "..."]
        }}
        """

    def _parse_llm_json_output(self, response_text: str) -> Optional[Dict]:
        """Robustly parses JSON from the LLM's raw output string."""
        match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                print(f"[WARNING] Found a JSON-like object but failed to parse: {match.group(0)}")
        return None

    def analyze_article(self, article: Dict, fetched_category: str) -> Optional[Dict]:
        """
        Analyzes a single article and returns a structured dictionary.
        """
        title = article.get('title')
        if not title or title == "[Removed]":
            return None

        description = article.get('description', "")

        prompt = self._create_prompt(title, description)
        
        try:
            response = ollama.chat(
                model=self.model_name,
                messages=[{'role': 'user', 'content': prompt}],
                format='json'
            )
            
            raw_output = response['message']['content']
            analyzed_data = self._parse_llm_json_output(raw_output)

            if not analyzed_data:
                print(f"[FAIL] Could not parse LLM output for title: {title}")
                return None

            # Combine original data with analyzed data
            final_document = {
                "title": title,
                "source": article.get('source', {}).get('name'),
                "published_at": article.get('publishedAt'),
                "url": article.get('url'),
                "fetched_category": fetched_category, # The category we used to find this article
                "llm_sector": analyzed_data.get("sector", "Unknown"),
                "sentiment_score": analyzed_data.get("sentiment_score", 0.0),
                "keywords": analyzed_data.get("keywords", []),
                "inserted_at": datetime.utcnow().isoformat()
            }
            return final_document

        except Exception as e:
            print(f"[ERROR] An error occurred during Ollama analysis for title '{title}': {e}")
            return None