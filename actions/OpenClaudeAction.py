import webbrowser

from src.backend.PluginManager.ActionCore import ActionCore
from src.backend.PluginManager.EventAssigner import EventAssigner
from src.backend.DeckManagement.InputIdentifier import Input


class OpenClaudeAction(ActionCore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_event_assigner(EventAssigner(
            id="Key Short Up", ui_label="Key Short Up",
            default_events=[Input.Key.Events.SHORT_UP],
            callback=self._on_press,
        ))

    def on_ready(self):
        self.set_center_label("Claude.ai", color=[200, 200, 200], font_size=13)
        self.set_background_color([30, 20, 50, 255])

    def _on_press(self, data=None):
        webbrowser.open("https://claude.ai")

    def get_supported_inputs(self):
        from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
        return {
            Input.Key: ActionInputSupport.SUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.UNSUPPORTED,
        }
