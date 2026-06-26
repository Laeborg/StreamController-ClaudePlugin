import shlex
import shutil
import subprocess

import gi
gi.require_version("Adw", "1")
from gi.repository import Adw

from src.backend.PluginManager.ActionCore import ActionCore
from src.backend.PluginManager.EventAssigner import EventAssigner
from src.backend.DeckManagement.InputIdentifier import Input


def _find_terminal():
    for t in ["alacritty", "kitty", "gnome-terminal", "xterm"]:
        if shutil.which(t):
            return t
    return None


class TriggerAgentAction(ActionCore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_event_assigner(EventAssigner(
            id="Key Short Up", ui_label="Key Short Up",
            default_events=[Input.Key.Events.SHORT_UP],
            callback=self._on_press,
        ))

    def on_ready(self):
        label = self.get_settings().get("label", "Agent")
        self.set_center_label(label, color=[200, 200, 200], font_size=14)
        self.set_background_color([30, 20, 50, 255])

    def _on_press(self, data=None):
        settings = self.get_settings()
        command = settings.get("command", "/code-review")
        work_dir = settings.get("work_dir", "~")
        terminal = _find_terminal()
        if terminal is None:
            return
        full_cmd = f"cd {shlex.quote(work_dir)} && claude {shlex.quote(command)}"
        if terminal == "alacritty":
            subprocess.Popen(["alacritty", "-e", "bash", "-c", full_cmd])
        elif terminal == "kitty":
            subprocess.Popen(["kitty", "bash", "-c", full_cmd])
        elif terminal == "gnome-terminal":
            subprocess.Popen(["gnome-terminal", "--", "bash", "-c", full_cmd])
        else:
            subprocess.Popen([terminal, "-e", f"bash -c '{full_cmd}'"])

    def get_config_rows(self):
        settings = self.get_settings()

        cmd_row = Adw.EntryRow(title="Claude command (e.g. /code-review)")
        cmd_row.set_text(settings.get("command", "/code-review"))

        label_row = Adw.EntryRow(title="Button label")
        label_row.set_text(settings.get("label", "Agent"))

        dir_row = Adw.EntryRow(title="Working directory")
        dir_row.set_text(settings.get("work_dir", "~"))

        def on_cmd(entry, *_):
            s = self.get_settings()
            s["command"] = entry.get_text().strip()
            self.set_settings(s)

        def on_label(entry, *_):
            s = self.get_settings()
            s["label"] = entry.get_text().strip()
            self.set_settings(s)
            self.set_center_label(s["label"], color=[200, 200, 200], font_size=14)

        def on_dir(entry, *_):
            s = self.get_settings()
            s["work_dir"] = entry.get_text().strip()
            self.set_settings(s)

        cmd_row.connect("notify::text", on_cmd)
        label_row.connect("notify::text", on_label)
        dir_row.connect("notify::text", on_dir)
        return [cmd_row, label_row, dir_row]

    def get_supported_inputs(self):
        from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
        return {
            Input.Key: ActionInputSupport.SUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.UNSUPPORTED,
        }
