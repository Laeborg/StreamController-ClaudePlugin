from src.backend.PluginManager.ActionCore import ActionCore

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import GLib, Adw


def _fmt_tokens(n: int) -> str:
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.0f}K"
    return str(n)


class TokenUsageAction(ActionCore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._timer_id = None

    def on_ready(self):
        self._update_display()
        self._timer_id = GLib.timeout_add_seconds(30, self._on_timer)

    def _on_timer(self):
        self._update_display()
        return True

    def _update_display(self):
        usage = self.plugin_base.cache.get("usage_today", {})
        total = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
        self.set_background_color([20, 20, 40, 255])
        self.set_center_label(_fmt_tokens(total), color=[180, 220, 255], font_size=24, outline_width=1)
        self.set_bottom_label("tokens today", color=[160, 160, 200], font_size=11)

    def get_config_rows(self):
        settings = self.plugin_base.get_settings()
        row = Adw.EntryRow(title="Anthropic API Key")
        row.set_text(settings.get("anthropic_api_key", ""))

        def on_changed(entry, *_):
            s = self.plugin_base.get_settings()
            s["anthropic_api_key"] = entry.get_text().strip()
            self.plugin_base.set_settings(s)
            self.plugin_base.force_poll()

        row.connect("notify::text", on_changed)
        return [row]

    def get_supported_inputs(self):
        from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
        from src.backend.DeckManagement.InputIdentifier import Input
        return {
            Input.Key: ActionInputSupport.SUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.UNSUPPORTED,
        }

    def __del__(self):
        if self._timer_id is not None:
            try:
                GLib.idle_add(GLib.source_remove, self._timer_id)
            except Exception:
                pass
