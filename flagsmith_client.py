import os
import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://api.flagsmith.com/api/v1"


class FlagsmithAdminClient:
    def __init__(self):
        self.api_key = os.environ["FLAGSMITH_ORG_API_KEY"]
        self.project_id = os.environ["FLAGSMITH_PROJECT_ID"]
        self.headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "Content-Type": "application/json",
        }

    def list_features(self) -> list[dict]:
        url = f"{BASE_URL}/projects/{self.project_id}/features/"
        resp = requests.get(url, headers=self.headers, timeout=15)
        resp.raise_for_status()
        return resp.json().get("results", [])

    def create_multivariate_feature(
        self,
        name: str,
        description: str,
        control_value: str,
        variations: list[dict],
    ) -> dict:
        """Creates a multivariate feature flag in Flagsmith."""
        url = f"{BASE_URL}/projects/{self.project_id}/features/"
        payload = {
            "name": name,
            "description": description,
            "type": "MULTIVARIATE",
            "initial_value": control_value,
            "default_enabled": True,
            "multivariate_options": [
                {
                    "type": "unicode",
                    "string_value": v["value"],
                    "default_percentage_allocation": v["weight"],
                }
                for v in variations
            ],
        }
        resp = requests.post(url, json=payload, headers=self.headers, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def archive_feature(self, feature_id: int) -> dict:
        """Archives a feature flag after code cleanup is approved."""
        url = f"{BASE_URL}/projects/{self.project_id}/features/{feature_id}/"
        resp = requests.patch(
            url, json={"is_archived": True}, headers=self.headers, timeout=15
        )
        resp.raise_for_status()
        return resp.json()