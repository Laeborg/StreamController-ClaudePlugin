import threading
from loguru import logger as log

from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionHolder import ActionHolder
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
from src.backend.DeckManagement.InputIdentifier import Input

from .anthropic_client import AnthropicClient
from .actions.TokenUsageAction import TokenUsageAction
from .actions.CostAction import CostAction
from .actions.APIStatusAction import APIStatusAction
from .actions.OpenClaudeAction import OpenClaudeAction
from .actions.LaunchClaudeCodeAction import LaunchClaudeCodeAction
from .actions.TriggerAgentAction import TriggerAgentAction
from .actions.ScreenSummaryAction import ScreenSummaryAction

POLL_INTERVAL = 300  # seconds - Anthropic status changes infrequently


class ClaudePlugin(PluginBase):
    def __init__(self):
        super().__init__()

        self.cache = {
            "usage_today": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            "usage_month": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            "api_status": {"indicator": "unknown", "description": ""},
        }
        self._stop_event = threading.Event()
        self._polling = threading.Event()

        key_only = {
            Input.Key: ActionInputSupport.SUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.UNSUPPORTED,
        }
        screen_only = {
            Input.Key: ActionInputSupport.UNSUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.SUPPORTED,
        }

        self.add_action_holders([
            ActionHolder(plugin_base=self, action_base=TokenUsageAction,
                         action_id_suffix="TokenUsage", action_name="Token Usage Today",
                         action_support=key_only),
            ActionHolder(plugin_base=self, action_base=CostAction,
                         action_id_suffix="Cost", action_name="Cost This Month",
                         action_support=key_only),
            ActionHolder(plugin_base=self, action_base=APIStatusAction,
                         action_id_suffix="APIStatus", action_name="API Status",
                         action_support=key_only),
            ActionHolder(plugin_base=self, action_base=OpenClaudeAction,
                         action_id_suffix="OpenClaude", action_name="Open Claude.ai",
                         action_support=key_only),
            ActionHolder(plugin_base=self, action_base=LaunchClaudeCodeAction,
                         action_id_suffix="LaunchClaudeCode", action_name="Launch Claude Code",
                         action_support=key_only),
            ActionHolder(plugin_base=self, action_base=TriggerAgentAction,
                         action_id_suffix="TriggerAgent", action_name="Trigger Agent",
                         action_support=key_only),
            ActionHolder(plugin_base=self, action_base=ScreenSummaryAction,
                         action_id_suffix="ScreenSummary", action_name="Screen Summary",
                         action_support=screen_only),
        ])

        self.register(
            plugin_name="Claude Plugin (Laeborg)",
            github_repo="https://github.com/laeborg/StreamController-ClaudePlugin",
            plugin_version="0.1.0",
            app_version="1.5.0-beta.14",
        )

        self._start_poll_thread()

    def _get_client(self):
        key = self.get_settings().get("anthropic_api_key", "")
        if not key:
            return None
        return AnthropicClient(api_key=key)

    def _start_poll_thread(self):
        self._stop_event.clear()
        poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        poll_thread.start()

    def _poll_loop(self):
        while not self._stop_event.is_set():
            self._do_poll()
            self._stop_event.wait(POLL_INTERVAL)

    def _do_poll(self):
        self._polling.set()
        try:
            client = self._get_client()
            new_cache = {
                "usage_today": client.get_usage_today() if client else self.cache["usage_today"],
                "usage_month": client.get_usage_month() if client else self.cache["usage_month"],
                # Status page requires no auth - always fetch
                "api_status": AnthropicClient("").get_api_status() if not client else client.get_api_status(),
            }
            self.cache = new_cache
            log.info(f"ClaudePlugin: cache updated: api_status={self.cache['api_status']['indicator']}")
        finally:
            self._polling.clear()

    def force_poll(self):
        if self._polling.is_set():
            return
        threading.Thread(target=self._do_poll, daemon=True).start()

    def on_uninstall(self):
        self._stop_event.set()
        super().on_uninstall()
