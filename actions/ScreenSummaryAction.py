import os

from loguru import logger as log
from PIL import Image, ImageDraw, ImageFont

from src.backend.PluginManager.ActionCore import ActionCore

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib

SCREEN_W, SCREEN_H = 248, 58
FONT_CANDIDATES = [
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "Assets", "Fonts", "Roboto-Regular.ttf"),
    "/usr/share/fonts/google-noto-vf/NotoSansMono[wght].ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
    "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf",
]


def _load_font(size: int):
    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_claude_summary(usage_today: dict, api_status: dict) -> Image.Image:
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    total_tok = usage_today.get("input_tokens", 0) + usage_today.get("output_tokens", 0)
    if total_tok >= 1_000_000:
        tok_str = f"{total_tok/1_000_000:.1f}M tok"
    elif total_tok >= 1_000:
        tok_str = f"{total_tok/1_000:.0f}K tok"
    else:
        tok_str = f"{total_tok} tok"

    indicator = api_status.get("indicator", "unknown")
    status_suffix = " OK" if indicator == "none" else f" {indicator.upper()}"
    text = f"{tok_str} today  |{status_suffix}"

    font_size = SCREEN_H - 16
    font = None
    while font_size > 8:
        font = _load_font(font_size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= SCREEN_W - 16:
            break
        font_size -= 1

    if font is None:
        font = _load_font(16)

    bbox = draw.textbbox((0, 0), text, font=font)
    x = (SCREEN_W - (bbox[2] - bbox[0])) // 2
    y = (SCREEN_H - (bbox[3] - bbox[1])) // 2 - bbox[1]

    color = (180, 255, 180) if indicator == "none" else (255, 180, 80)
    draw.text((x, y), text, font=font, fill=color)
    return img


class ScreenSummaryAction(ActionCore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._timer_id = None

    def on_ready(self):
        self._update_screen()
        self._timer_id = GLib.timeout_add_seconds(30, self._on_timer)

    def _on_timer(self):
        self._update_screen()
        return True

    def _update_screen(self):
        try:
            img = render_claude_summary(
                self.plugin_base.cache.get("usage_today", {}),
                self.plugin_base.cache.get("api_status", {}),
            )
            self.set_media(image=img)
        except Exception as e:
            log.error(f"Claude ScreenSummaryAction: {e}")

    def get_supported_inputs(self):
        from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
        from src.backend.DeckManagement.InputIdentifier import Input
        return {
            Input.Key: ActionInputSupport.UNSUPPORTED,
            Input.Dial: ActionInputSupport.UNSUPPORTED,
            Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            Input.TouchKey: ActionInputSupport.UNSUPPORTED,
            Input.Screen: ActionInputSupport.SUPPORTED,
        }

    def __del__(self):
        if self._timer_id is not None:
            try:
                GLib.idle_add(GLib.source_remove, self._timer_id)
            except Exception:
                pass
