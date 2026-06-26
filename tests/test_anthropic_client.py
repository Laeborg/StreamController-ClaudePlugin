import pytest
from unittest.mock import patch, MagicMock
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from anthropic_client import AnthropicClient


def _mock_response(json_data, status_code=200):
    m = MagicMock()
    m.status_code = status_code
    m.json.return_value = json_data
    return m


class TestGetAPIStatus:
    def test_returns_operational(self):
        client = AnthropicClient(api_key="sk-ant-test")
        payload = {"status": {"description": "All Systems Operational", "indicator": "none"}}
        with patch("anthropic_client.requests.get") as mock_get:
            mock_get.return_value = _mock_response(payload)
            status = client.get_api_status()
        assert status["indicator"] == "none"
        assert "Operational" in status["description"]

    def test_returns_degraded_on_incident(self):
        client = AnthropicClient(api_key="sk-ant-test")
        payload = {"status": {"description": "Partial outage", "indicator": "minor"}}
        with patch("anthropic_client.requests.get") as mock_get:
            mock_get.return_value = _mock_response(payload)
            status = client.get_api_status()
        assert status["indicator"] == "minor"

    def test_returns_unknown_on_error(self):
        client = AnthropicClient(api_key="sk-ant-test")
        with patch("anthropic_client.requests.get", side_effect=Exception("timeout")):
            status = client.get_api_status()
        assert status["indicator"] == "unknown"


class TestGetUsageToday:
    def test_returns_token_and_cost(self):
        client = AnthropicClient(api_key="sk-ant-test")
        payload = {
            "data": [
                {
                    "input_tokens": 1000000,
                    "output_tokens": 200000,
                    "cache_read_input_tokens": 0,
                    "cache_creation_input_tokens": 0,
                }
            ]
        }
        with patch("anthropic_client.requests.get") as mock_get:
            mock_get.return_value = _mock_response(payload)
            result = client.get_usage_today()
        assert result["input_tokens"] == 1000000
        assert result["output_tokens"] == 200000
        assert "cost_usd" in result

    def test_returns_zeros_on_error(self):
        client = AnthropicClient(api_key="sk-ant-test")
        with patch("anthropic_client.requests.get", side_effect=Exception("timeout")):
            result = client.get_usage_today()
        assert result["input_tokens"] == 0
        assert result["cost_usd"] == 0.0
