import json
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

MODEL_ID = "gemini-3.8-flash"
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def plan_experiment(user_prompt: str) -> dict:
    """Converts a plain-English idea into a structured Flagsmith flag + experiment plan."""
    prompt = f"""
You are a senior experimentation engineer. Convert this request into a Flagsmith multivariate feature flag plan.
Request: "{user_prompt}"

Return ONLY valid JSON with this exact schema:
{{
  "name": "snake_case_flag_name",
  "description": "Short description including hypothesis and target metric",
  "hypothesis": "Clear testable hypothesis with expected lift and timeframe",
  "control_value": "default_control_value",
  "variations": [
    {{"value": "treatment_value", "weight": 50}}
  ],
  "suggested_metric": "snake_case_event_name"
}}
Note: All variation weights must sum to <= 100 (control gets the remaining percentage).
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(response.text)


def generate_cleanup_code(source_code: str, flag_name: str, winner_value: str) -> str:
    """Removes the feature flag branch from source code, keeping only the winning path."""
    prompt = f"""
Refactor the following code to permanently roll out feature flag "{flag_name}" with winning value "{winner_value}".
Rules:
1. Remove the Flagsmith flag lookup for "{flag_name}" and any dead branches for losing values.
2. Keep only the behavior for "{winner_value}".
3. Preserve all other imports, comments, and unrelated code.
4. Return ONLY the raw refactored code. Do NOT wrap it in markdown code fences.

Source code:
{source_code}
"""
    response = client.models.generate_content(model=MODEL_ID, contents=prompt)
    cleaned = response.text.strip()
    # Strip markdown fences if the model adds them anyway
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
    return cleaned + "\n"