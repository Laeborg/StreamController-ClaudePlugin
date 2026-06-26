from src.backend.PluginManager.ActionCore import ActionCore

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib

_STATUS_COLORS = {
    "none": [30, 160, 30, 255],
    "minor": [180, 140, 0, 255],
    "major": [180, 60, 60, 255],
    "critical": [180, 60, 60, 255],
    "unknown": [60, 60, 60, 255],
}


class APIStatusAction(ActionCore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._timer_id = None

    def on_ready(self):
        self._update_display()
        self._timer_id = GLib.timeout_add_seconds(60, self._on_timer)

    def _on_timer(self):
        self._update_display()
        return True

    def _update_display(self):
        status = self.plugin_base.cache.get("api_status", {})
        indicator = status.get("indicator", "unknown")
        color = _STATUS_COLORS.get(indicator, _STATUS_COLORS["unknown"])
        label = "OK" if indicator == "none" else indicator.upper()
        self.set_background_color(color)
        self.set_center_label(label, color=[220, 220, 220], font_size=18, outline_width=1)
        self.set_bottom_label("API", color=[180, 180, 180], font_size=11)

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
