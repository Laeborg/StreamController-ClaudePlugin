import requests
from datetime import date
from loguru import logger as log

_STATUS_URL = "https://status.anthropic.com/api/v2/status.json"
_USAGE_URL = "https://api.anthropic.com/v1/usage"
_TIMEOUT = 10

# Pricing per million tokens - Claude Sonnet 4.6 as of 2026-06-26; update when pricing changes
_INPUT_PRICE_PER_M = 3.0
_OUTPUT_PRICE_PER_M = 15.0


class AnthropicClient:
    def __init__(self, api_key: str):
        self._headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }

    def get_api_status(self) -> dict:
        """Fetch Anthropic status page. No auth required.

        Returns dict with keys: indicator ("none"|"minor"|"major"|"critical"), description.
        Returns {"indicator": "unknown", ...} on any error.
        """
        try:
            r = requests.get(_STATUS_URL, timeout=_TIMEOUT)
            data = r.json()
            s = data.get("status", {})
            return {
                "indicator": s.get("indicator", "unknown"),
                "description": s.get("description", "Unknown"),
            }
        except Exception as e:
            log.error(f"ClaudePlugin: get_api_status: {e}")
            return {"indicator": "unknown", "description": "Error"}

    def get_usage_today(self) -> dict:
        """Fetch today's token usage from the Anthropic usage API.

        NOTE: /v1/usage is in beta and parameters are subject to change - verify against
        current docs before relying on this in production.
        Returns zeroed dict on any error or empty response.
        """
        empty = {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0,
            "cost_usd": 0.0,
        }
        try:
            today = date.today().isoformat()
            r = requests.get(
                _USAGE_URL,
                headers=self._headers,
                params={"start_date": today, "end_date": today},
                timeout=_TIMEOUT,
            )
            if r.status_code != 200:
                log.warning(f"ClaudePlugin: usage API HTTP {r.status_code}")
                return empty
            data = r.json().get("data", [])
            if not data:
                return empty
            row = data[0]
            input_tok = row.get("input_tokens", 0)
            output_tok = row.get("output_tokens", 0)
            cost = (
                input_tok / 1_000_000 * _INPUT_PRICE_PER_M
                + output_tok / 1_000_000 * _OUTPUT_PRICE_PER_M
            )
            return {
                "input_tokens": input_tok,
                "output_tokens": output_tok,
                "cache_read_input_tokens": row.get("cache_read_input_tokens", 0),
                "cache_creation_input_tokens": row.get("cache_creation_input_tokens", 0),
                "cost_usd": round(cost, 4),
            }
        except Exception as e:
            log.error(f"ClaudePlugin: get_usage_today: {e}")
            return empty

    def get_usage_month(self) -> dict:
        """Fetch current month's token usage from the Anthropic usage API.

        NOTE: /v1/usage is in beta - verify endpoint and params against current docs.
        Returns zeroed dict on any error or empty response.
        """
        empty = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
        try:
            today = date.today()
            month_start = today.replace(day=1).isoformat()
            r = requests.get(
                _USAGE_URL,
                headers=self._headers,
                params={
                    "start_date": month_start,
                    "end_date": today.isoformat(),
                    "granularity": "month",
                },
                timeout=_TIMEOUT,
            )
            if r.status_code != 200:
                log.warning(f"ClaudePlugin: usage month API HTTP {r.status_code}")
                return empty
            data = r.json().get("data", [])
            if not data:
                return empty
            row = data[0]
            input_tok = row.get("input_tokens", 0)
            output_tok = row.get("output_tokens", 0)
            cost = (
                input_tok / 1_000_000 * _INPUT_PRICE_PER_M
                + output_tok / 1_000_000 * _OUTPUT_PRICE_PER_M
            )
            return {
                "input_tokens": input_tok,
                "output_tokens": output_tok,
                "cost_usd": round(cost, 4),
            }
        except Exception as e:
            log.error(f"ClaudePlugin: get_usage_month: {e}")
            return empty
