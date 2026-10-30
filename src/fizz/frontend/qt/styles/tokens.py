"""Fizz desktop tokens aligned with modern desktop developer tools."""

from pathlib import Path

BG_MAIN = "#F8FAFC"
BG_CARD = "#FFFFFF"
BG_SIDEBAR = "#F1F5F9"
BG_SUBTLE = "#F1F5F9"
BG_HOVER = "#E2E8F0"
BORDER = "#E2E8F0"
BORDER_DARK = "#CBD5E1"
TEXT_MAIN = "#0F172A"
TEXT_SUB = "#475569"
TEXT_MUTED = "#94A3B8"
PRIMARY = "#2563EB"
PRIMARY_HOVER = "#1D4ED8"
PRIMARY_SOFT = "#EFF6FF"
DANGER = "#EF4444"
FONT_FAMILY = (
    '"Microsoft YaHei UI", "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'
)
FONT_MONO = 'Consolas, "Cascadia Code", Menlo, monospace'
FONT_SIZE_BODY = 13
CONTROL_HEIGHT = 40
ICON_SIZE = 16
NAV_EXPANDED_WIDTH = 260
NAV_COLLAPSED_WIDTH = 56
PANEL_ANIMATION_DURATION = 200
ICON_DIR = Path(__file__).resolve().parents[1] / "assets/icons"

QSS_TOKENS = {
    "bg_main": BG_MAIN,
    "bg_card": BG_CARD,
    "bg_sidebar": BG_SIDEBAR,
    "bg_subtle": BG_SUBTLE,
    "bg_hover": BG_HOVER,
    "border": BORDER,
    "border_dark": BORDER_DARK,
    "text_main": TEXT_MAIN,
    "text_sub": TEXT_SUB,
    "text_muted": TEXT_MUTED,
    "primary": PRIMARY,
    "primary_hover": PRIMARY_HOVER,
    "primary_soft": PRIMARY_SOFT,
    "danger": DANGER,
    "font_family": FONT_FAMILY,
    "font_mono": FONT_MONO,
    "font_size_body": f"{FONT_SIZE_BODY}px",
    "control_height": f"{CONTROL_HEIGHT}px",
}
