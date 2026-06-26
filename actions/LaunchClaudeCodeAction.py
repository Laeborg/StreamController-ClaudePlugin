import shlex
import shutil
import subprocess

from src.backend.PluginManager.ActionCore import ActionCore
from src.backend.PluginManager.EventAssigner import EventAssigner
from src.backend.DeckManagement.InputIdentifier import Input


def _find_terminal():
    for t in ["alacritty", "kitty", "gnome-terminal", "xterm"]:
        if shutil.which(t):
            return t
    return None


class LaunchClaudeCodeAction(ActionCore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_event_assigner(EventAssigner(
            id="Key Short Up", ui_label="Key Short Up",
            default_events=[Input.Key.Events.SHORT_UP],
            callback=self._on_press,
        ))

    def on_ready(self):
        self.set_center_label("Claude\nCode", color=[200, 200, 200], font_size=14)
        self.set_background_color([30, 20, 50, 255])

    def _on_press(self, data=None):
        settings = self.get_settings()
        work_dir = settings.get("work_dir", "~")
        terminal = _find_terminal()
        if terminal is None:
            return
        cmd = f"cd {shlex.quote(work_dir)} && claude"
        if terminal == "alacritty":
            subprocess.Popen(["alacritty", "-e", "bash", "-c", cmd])
        elif terminal == "kitty":
            subprocess.Popen(["kitty", "bash", "-c", cmd])
        elif terminal == "gnome-terminal":
            subprocess.Popen(["gnome-terminal", "--", "bash", "-c", cmd])
        else:
            subprocess.Popen([terminal, "-e", f"bash -c '{cmd}'"])

    def get_supported_inputs(self):
        from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
        return {
            Input.Key: ActionInputSupport.SUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.UNSUPPORTED,
        }
