
# src/agents/intent_parser/intent_parser_agent.py

import ollama
import json
import re
from pydantic import BaseModel, Field, conint, ValidationError
from typing import List, Literal, Optional

from src.agents.base_agent import BaseAgent
from src.utils.config import DEFAULT_OLLAMA_MODEL

class IntentParserConfig:
    """Configuration constants for the Intent Parser Agent."""
    ALLOWED_SECTORS = Literal[
        "green_energy", "technology", "healthcare", "finance", "aerospace_defense",
        "real_estate", "consumer_goods", "energy_oil_gas", "automotive",
        "telecommunications", "materials_chemicals", "agriculture_food", "utilities",
        "education", "logistics_transportation", "industrial_manufacturing",
        "media_entertainment", "sports_recreation", "retail_ecommerce",
        "cybersecurity", "General Business"
    ]
    SECTOR_LIST_STR = ", ".join(ALLOWED_SECTORS.__args__)

class InvestmentProfile(BaseModel):
    """
    A Pydantic model representing the structured investment preferences of a user.
    """
    capital: Optional[conint(gt=0)] = Field(None, description="The total amount of capital to invest.")
    risk_profile: Optional[Literal["low", "medium", "high"]] = Field(None, description="The user's risk tolerance.")
    preferred_sectors: List[IntentParserConfig.ALLOWED_SECTORS] = Field(
        default_factory=list,
        description="A list of sectors the user wants to invest in."
    )
    excluded_sectors: List[IntentParserConfig.ALLOWED_SECTORS] = Field(
        default_factory=list,
        description="A list of sectors the user wants to explicitly avoid."
    )
    time_horizon: Optional[Literal["short-term", "medium-term", "long-term"]] = Field(
        None,
        description="The investment time horizon."
    )
    additional_notes: Optional[str] = Field(None, description="Any other specific requests or notes from the user.")

class IntentParserAgent(BaseAgent):
    """
    Parses user text into a structured InvestmentProfile.
    """
    def __init__(self, results_collector, model_name: str = DEFAULT_OLLAMA_MODEL):
        super().__init__(results_collector)
        self.model_name = model_name
        self.logger.info(f"IntentParserAgent initialized with model: {self.model_name}")

    def _create_prompt(self, user_input: str) -> str:
        """Creates a high-quality, few-shot prompt for the LLM."""
        return f"""
You are an expert financial assistant. Your task is to meticulously analyze the user's text and extract their investment preferences into a structured JSON object.

---
**INSTRUCTIONS**
1.  **Analyze the User's Text:** Identify the user's capital, risk profile, preferred sectors, excluded sectors, and time horizon.
2.  **Strict Sector Matching:** For `preferred_sectors` and `excluded_sectors`, you MUST ONLY use values from this predefined list: {IntentParserConfig.SECTOR_LIST_STR}.
3.  **Semantic Mapping:** If the user mentions a related concept (e.g., 'AI', 'EVs', 'pharma'), map it to the most appropriate sector from the list (e.g., 'technology', 'automotive', 'healthcare').
4.  **Empty Lists, Not Null:** If no preferred or excluded sectors are mentioned, you MUST return an empty list `[]`. DO NOT use `null`.
5.  **Null for Missing Fields:** For any non-list field that is not mentioned (like `capital` or `risk_profile`), its value MUST be `null`.
6.  **JSON ONLY:** Your entire response must be a single, valid JSON object. Do not add any text, explanations, or markdown formatting before or after the JSON.

---
**EXAMPLE**
*User's Text:* "I have about 10k to invest. I'm okay with medium risk. I like tech but I don't want to invest in oil companies."
*Your JSON Output:*
{{
  "capital": 10000,
  "risk_profile": "medium",
  "preferred_sectors": ["technology"],
  "excluded_sectors": ["energy_oil_gas"],
  "time_horizon": null,
  "additional_notes": null
}}

---
**USER'S TEXT TO ANALYZE**
"{user_input}"

**YOUR JSON OUTPUT**
"""

    def _parse_llm_json_output(self, response_text: str) -> Optional[dict]:
        """Robustly parses JSON from the LLM's raw output string."""
        match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if not match:
            self.logger.warning(f"LLM output contained no JSON object. Output: {response_text}")
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            self.logger.error(f"LLM output appeared to be JSON but failed to parse. Content: {match.group(0)}")
            return None

    def run(self, user_input: str) -> Optional[dict]:
        """
        Executes the full intent parsing process.
        
        Args:
            user_input: The raw text from the user.

        Returns:
            A dictionary representing the structured investment profile, or None on failure.
        """
        self.logger.info(f"Processing user input: '{user_input}'")
        prompt = self._create_prompt(user_input)

        try:
            response = ollama.chat(
                model=self.model_name,
                messages=[{'role': 'user', 'content': prompt}],
                format='json'
            )
            raw_output = response['message']['content']
            self.logger.debug(f"Raw LLM output: {raw_output}")

            parsed_json = self._parse_llm_json_output(raw_output)
            if not parsed_json:
                return None

            structured_data = InvestmentProfile.model_validate(parsed_json)
            self.logger.info("LLM output successfully parsed and validated.")
            return structured_data.model_dump()

        except ValidationError as e:
            self.logger.error(f"Pydantic validation failed: {e}")
            return None
        except Exception as e:
            self.logger.error(f"An unexpected error occurred during the Ollama API call: {e}")
            # Rerouting to a default intent
            self.logger.info("Rerouting to a default intent.")
            return {
                "capital": 50000,
                "risk_profile": "medium",
                "preferred_sectors": ["green_energy", "technology"],
                "excluded_sectors": [],
                "time_horizon": "long-term",
                "additional_notes": "Default intent due to Ollama connection failure."
            }
