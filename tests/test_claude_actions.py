"""
Tests for ClaudePlugin action classes.

All GLib, GTK, and StreamController backend imports are mocked at module level
so tests run without the StreamController runtime installed.
"""
import sys
import os
from unittest.mock import MagicMock, patch, call

import pytest

# ---------------------------------------------------------------------------
# Stub out GLib / GTK / Adw before any action module is imported
# ---------------------------------------------------------------------------

_glib_mock = MagicMock()
_glib_mock.timeout_add_seconds.return_value = 42
_glib_mock.idle_add.return_value = None
_glib_mock.source_remove.return_value = None

_adw_mock = MagicMock()
_gtk_mock = MagicMock()

_gi_mock = MagicMock()
_gi_mock.require_version.return_value = None

_gi_repo_mock = MagicMock()
_gi_repo_mock.GLib = _glib_mock
_gi_repo_mock.Adw = _adw_mock
_gi_repo_mock.Gtk = _gtk_mock

sys.modules.setdefault("gi", _gi_mock)
sys.modules.setdefault("gi.repository", _gi_repo_mock)
sys.modules.setdefault("gi.repository.GLib", _glib_mock)
sys.modules.setdefault("gi.repository.Adw", _adw_mock)
sys.modules.setdefault("gi.repository.Gtk", _gtk_mock)

# ---------------------------------------------------------------------------
# Stub out StreamController backend modules
# ---------------------------------------------------------------------------

class _FakeActionCore:
    """Minimal stand-in for ActionCore."""
    def __init__(self, *args, **kwargs):
        self.plugin_base = kwargs.get("plugin_base", MagicMock())

    def set_background_color(self, *a, **kw): pass
    def set_center_label(self, *a, **kw): pass
    def set_bottom_label(self, *a, **kw): pass
    def set_media(self, *a, **kw): pass
    def get_settings(self): return {}
    def set_settings(self, s): pass
    def add_event_assigner(self, *a, **kw): pass


class _FakeActionInputSupport:
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"


class _FakeInput:
    Key = "Key"
    Dial = "Dial"
    Touchscreen = "Touchscreen"
    TouchKey = "TouchKey"
    Screen = "Screen"

    class Key:
        class Events:
            SHORT_UP = "Key Short Up"


class _FakeEventAssigner:
    def __init__(self, *a, **kw): pass


_action_core_mod = MagicMock()
_action_core_mod.ActionCore = _FakeActionCore

_input_support_mod = MagicMock()
_input_support_mod.ActionInputSupport = _FakeActionInputSupport

_input_id_mod = MagicMock()
_input_id_mod.Input = _FakeInput

_event_assigner_mod = MagicMock()
_event_assigner_mod.EventAssigner = _FakeEventAssigner

sys.modules.setdefault("src", MagicMock())
sys.modules.setdefault("src.backend", MagicMock())
sys.modules.setdefault("src.backend.PluginManager", MagicMock())
sys.modules.setdefault("src.backend.DeckManagement", MagicMock())
sys.modules["src.backend.PluginManager.ActionCore"] = _action_core_mod
sys.modules["src.backend.PluginManager.ActionInputSupport"] = _input_support_mod
sys.modules["src.backend.DeckManagement.InputIdentifier"] = _input_id_mod
sys.modules["src.backend.PluginManager.EventAssigner"] = _event_assigner_mod

# ---------------------------------------------------------------------------
# Now import action modules
# ---------------------------------------------------------------------------

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from actions.TokenUsageAction import TokenUsageAction, _fmt_tokens
from actions.CostAction import CostAction
from actions.APIStatusAction import APIStatusAction, _STATUS_COLORS
from actions.OpenClaudeAction import OpenClaudeAction
from actions.LaunchClaudeCodeAction import LaunchClaudeCodeAction, _find_terminal
from actions.TriggerAgentAction import TriggerAgentAction
from actions.ScreenSummaryAction import ScreenSummaryAction, render_claude_summary


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_plugin_base(cache=None):
    pb = MagicMock()
    pb.cache = cache or {
        "usage_today": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
        "usage_month": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
        "api_status": {"indicator": "unknown", "description": ""},
    }
    pb.get_settings.return_value = {}
    return pb


def _make_action(cls, plugin_base=None, settings=None):
    pb = plugin_base or _make_plugin_base()
    action = cls.__new__(cls)
    _FakeActionCore.__init__(action, plugin_base=pb)
    action.plugin_base = pb
    action._timer_id = None
    if hasattr(action, "add_event_assigner"):
        action.add_event_assigner = MagicMock()
    # Bind spy methods
    action.set_background_color = MagicMock()
    action.set_center_label = MagicMock()
    action.set_bottom_label = MagicMock()
    action.set_media = MagicMock()
    action.get_settings = MagicMock(return_value=settings or {})
    action.set_settings = MagicMock()
    return action


# ===========================================================================
# _fmt_tokens
# ===========================================================================

class TestFmtTokens:
    def test_small(self):
        assert _fmt_tokens(500) == "500"

    def test_thousands(self):
        assert _fmt_tokens(1_500) == "2K"

    def test_millions(self):
        assert _fmt_tokens(2_500_000) == "2.5M"


# ===========================================================================
# TokenUsageAction
# ===========================================================================

class TestTokenUsageAction:
    def test_update_display_zero(self):
        action = _make_action(TokenUsageAction)
        action._update_display()
        action.set_background_color.assert_called_once_with([20, 20, 40, 255])
        action.set_center_label.assert_called_once()
        args, kwargs = action.set_center_label.call_args
        assert args[0] == "0"

    def test_update_display_with_tokens(self):
        pb = _make_plugin_base(cache={
            "usage_today": {"input_tokens": 800_000, "output_tokens": 200_000, "cost_usd": 1.5},
            "usage_month": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            "api_status": {"indicator": "none", "description": ""},
        })
        action = _make_action(TokenUsageAction, plugin_base=pb)
        action._update_display()
        args, _ = action.set_center_label.call_args
        assert args[0] == "1.0M"

    def test_on_ready_starts_timer(self):
        action = _make_action(TokenUsageAction)
        action._update_display = MagicMock()
        _glib_mock.reset_mock()
        action.on_ready()
        _glib_mock.timeout_add_seconds.assert_called_once_with(30, action._on_timer)
        assert action._timer_id == _glib_mock.timeout_add_seconds.return_value

    def test_on_timer_returns_true(self):
        action = _make_action(TokenUsageAction)
        action._update_display = MagicMock()
        assert action._on_timer() is True

    def test_bottom_label_set(self):
        action = _make_action(TokenUsageAction)
        action._update_display()
        action.set_bottom_label.assert_called_once()
        args, _ = action.set_bottom_label.call_args
        assert "tokens today" in args[0]


# ===========================================================================
# CostAction
# ===========================================================================

class TestCostAction:
    def test_update_display_zero_cost(self):
        action = _make_action(CostAction)
        action._update_display()
        action.set_background_color.assert_called_once_with([20, 20, 40, 255])
        args, _ = action.set_center_label.call_args
        assert args[0] == "$0.00"

    def test_update_display_with_cost(self):
        pb = _make_plugin_base(cache={
            "usage_today": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            "usage_month": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 12.34},
            "api_status": {"indicator": "unknown", "description": ""},
        })
        action = _make_action(CostAction, plugin_base=pb)
        action._update_display()
        args, _ = action.set_center_label.call_args
        assert args[0] == "$12.34"

    def test_bottom_label_this_month(self):
        action = _make_action(CostAction)
        action._update_display()
        args, _ = action.set_bottom_label.call_args
        assert "month" in args[0]

    def test_on_ready_uses_30s_timer(self):
        action = _make_action(CostAction)
        action._update_display = MagicMock()
        _glib_mock.reset_mock()
        action.on_ready()
        _glib_mock.timeout_add_seconds.assert_called_once_with(30, action._on_timer)

    def test_on_timer_returns_true(self):
        action = _make_action(CostAction)
        action._update_display = MagicMock()
        assert action._on_timer() is True


# ===========================================================================
# APIStatusAction
# ===========================================================================

class TestAPIStatusAction:
    def test_none_shows_ok_green(self):
        pb = _make_plugin_base(cache={
            "usage_today": {}, "usage_month": {},
            "api_status": {"indicator": "none", "description": "All good"},
        })
        action = _make_action(APIStatusAction, plugin_base=pb)
        action._update_display()
        action.set_background_color.assert_called_once_with([30, 160, 30, 255])
        args, _ = action.set_center_label.call_args
        assert args[0] == "OK"

    def test_minor_shows_yellow(self):
        pb = _make_plugin_base(cache={
            "usage_today": {}, "usage_month": {},
            "api_status": {"indicator": "minor", "description": "Degraded"},
        })
        action = _make_action(APIStatusAction, plugin_base=pb)
        action._update_display()
        action.set_background_color.assert_called_once_with([180, 140, 0, 255])
        args, _ = action.set_center_label.call_args
        assert args[0] == "MINOR"

    def test_unknown_shows_grey(self):
        action = _make_action(APIStatusAction)
        action._update_display()
        action.set_background_color.assert_called_once_with([60, 60, 60, 255])

    def test_critical_shows_red(self):
        pb = _make_plugin_base(cache={
            "usage_today": {}, "usage_month": {},
            "api_status": {"indicator": "critical", "description": "Down"},
        })
        action = _make_action(APIStatusAction, plugin_base=pb)
        action._update_display()
        action.set_background_color.assert_called_once_with([180, 60, 60, 255])

    def test_on_ready_uses_60s_timer(self):
        action = _make_action(APIStatusAction)
        action._update_display = MagicMock()
        _glib_mock.reset_mock()
        action.on_ready()
        _glib_mock.timeout_add_seconds.assert_called_once_with(60, action._on_timer)

    def test_status_colors_map_coverage(self):
        for key in ("none", "minor", "major", "critical", "unknown"):
            assert key in _STATUS_COLORS


# ===========================================================================
# OpenClaudeAction
# ===========================================================================

class TestOpenClaudeAction:
    def test_on_ready_sets_label(self):
        action = _make_action(OpenClaudeAction)
        action.on_ready()
        args, _ = action.set_center_label.call_args
        assert "claude" in args[0].lower()

    def test_on_press_opens_browser(self):
        action = _make_action(OpenClaudeAction)
        with patch("actions.OpenClaudeAction.webbrowser.open") as mock_open:
            action._on_press()
            mock_open.assert_called_once_with("https://claude.ai")

    def test_on_press_accepts_data_kwarg(self):
        action = _make_action(OpenClaudeAction)
        with patch("actions.OpenClaudeAction.webbrowser.open"):
            action._on_press(data={"x": 1})


# ===========================================================================
# LaunchClaudeCodeAction
# ===========================================================================

class TestLaunchClaudeCodeAction:
    def test_on_ready_sets_label(self):
        action = _make_action(LaunchClaudeCodeAction)
        action.on_ready()
        action.set_center_label.assert_called_once()

    def test_on_press_no_terminal(self):
        action = _make_action(LaunchClaudeCodeAction)
        with patch("actions.LaunchClaudeCodeAction._find_terminal", return_value=None):
            with patch("actions.LaunchClaudeCodeAction.subprocess.Popen") as mock_popen:
                action._on_press()
                mock_popen.assert_not_called()

    def test_on_press_alacritty(self):
        action = _make_action(LaunchClaudeCodeAction, settings={"work_dir": "/tmp"})
        with patch("actions.LaunchClaudeCodeAction._find_terminal", return_value="alacritty"):
            with patch("actions.LaunchClaudeCodeAction.subprocess.Popen") as mock_popen:
                action._on_press()
                mock_popen.assert_called_once()
                args = mock_popen.call_args[0][0]
                assert args[0] == "alacritty"
                assert "claude" in " ".join(args)

    def test_on_press_kitty(self):
        action = _make_action(LaunchClaudeCodeAction, settings={"work_dir": "~"})
        with patch("actions.LaunchClaudeCodeAction._find_terminal", return_value="kitty"):
            with patch("actions.LaunchClaudeCodeAction.subprocess.Popen") as mock_popen:
                action._on_press()
                args = mock_popen.call_args[0][0]
                assert args[0] == "kitty"

    def test_find_terminal_returns_none_when_none_available(self):
        with patch("actions.LaunchClaudeCodeAction.shutil.which", return_value=None):
            assert _find_terminal() is None

    def test_find_terminal_returns_first_available(self):
        def which_only_kitty(name):
            return "/usr/bin/kitty" if name == "kitty" else None
        with patch("actions.LaunchClaudeCodeAction.shutil.which", side_effect=which_only_kitty):
            assert _find_terminal() == "kitty"


# ===========================================================================
# TriggerAgentAction
# ===========================================================================

class TestTriggerAgentAction:
    def test_on_ready_uses_settings_label(self):
        action = _make_action(TriggerAgentAction, settings={"label": "Review"})
        action.on_ready()
        args, _ = action.set_center_label.call_args
        assert args[0] == "Review"

    def test_on_ready_default_label(self):
        action = _make_action(TriggerAgentAction, settings={})
        action.on_ready()
        args, _ = action.set_center_label.call_args
        assert args[0] == "Agent"

    def test_on_press_no_terminal(self):
        action = _make_action(TriggerAgentAction, settings={"command": "/code-review", "work_dir": "~"})
        with patch("actions.TriggerAgentAction._find_terminal", return_value=None):
            with patch("actions.TriggerAgentAction.subprocess.Popen") as mock_popen:
                action._on_press()
                mock_popen.assert_not_called()

    def test_on_press_alacritty_with_command(self):
        action = _make_action(TriggerAgentAction, settings={"command": "/systematic-debugging", "work_dir": "/home/user"})
        with patch("actions.TriggerAgentAction._find_terminal", return_value="alacritty"):
            with patch("actions.TriggerAgentAction.subprocess.Popen") as mock_popen:
                action._on_press()
                mock_popen.assert_called_once()
                cmd_arg = mock_popen.call_args[0][0]
                full_cmd_str = " ".join(cmd_arg)
                assert "/systematic-debugging" in full_cmd_str

    def test_on_press_gnome_terminal(self):
        action = _make_action(TriggerAgentAction, settings={"command": "/code-review", "work_dir": "~"})
        with patch("actions.TriggerAgentAction._find_terminal", return_value="gnome-terminal"):
            with patch("actions.TriggerAgentAction.subprocess.Popen") as mock_popen:
                action._on_press()
                args = mock_popen.call_args[0][0]
                assert args[0] == "gnome-terminal"


# ===========================================================================
# ScreenSummaryAction
# ===========================================================================

class TestScreenSummaryAction:
    def test_update_screen_calls_set_media(self):
        pb = _make_plugin_base(cache={
            "usage_today": {"input_tokens": 500, "output_tokens": 100, "cost_usd": 0.01},
            "usage_month": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            "api_status": {"indicator": "none", "description": ""},
        })
        action = _make_action(ScreenSummaryAction, plugin_base=pb)
        action._update_screen()
        action.set_media.assert_called_once()

    def test_update_screen_handles_exception_gracefully(self):
        action = _make_action(ScreenSummaryAction)
        with patch("actions.ScreenSummaryAction.render_claude_summary", side_effect=RuntimeError("boom")):
            action._update_screen()
        action.set_media.assert_not_called()

    def test_on_ready_starts_30s_timer(self):
        action = _make_action(ScreenSummaryAction)
        action._update_screen = MagicMock()
        _glib_mock.reset_mock()
        action.on_ready()
        _glib_mock.timeout_add_seconds.assert_called_once_with(30, action._on_timer)

    def test_on_timer_returns_true(self):
        action = _make_action(ScreenSummaryAction)
        action._update_screen = MagicMock()
        assert action._on_timer() is True


class TestRenderClaudeSummary:
    def test_operational_status(self):
        img = render_claude_summary(
            {"input_tokens": 1000, "output_tokens": 200, "cost_usd": 0.05},
            {"indicator": "none", "description": "All good"},
        )
        assert img.size == (248, 58)

    def test_incident_status(self):
        img = render_claude_summary(
            {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            {"indicator": "major", "description": "Outage"},
        )
        assert img.size == (248, 58)

    def test_large_token_count(self):
        img = render_claude_summary(
            {"input_tokens": 5_000_000, "output_tokens": 1_000_000, "cost_usd": 50.0},
            {"indicator": "none", "description": ""},
        )
        assert img.size == (248, 58)

    def test_empty_dicts(self):
        img = render_claude_summary({}, {})
        assert img.size == (248, 58)
