"""Light, Dark or System, chosen in Settings and kept on the device (UI-4).

The dark colours were already in `styles.css` behind the device's own setting; v0.37.0 adds the
choice. There is no UI test runner, so these tests read the files the browser runs: the boot
script that applies the choice before the first paint, the module that saves it, the stylesheet
that obeys it and the Settings screen that offers it. A dark token missing from one of the two
dark blocks, or a key that the boot script and the app spell differently, fails here instead of
showing a page that is half light.
"""

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
INDEX = FRONTEND / "index.html"
BOOT = FRONTEND / "public" / "theme-boot.js"
THEME = FRONTEND / "src" / "theme.ts"
CSS = FRONTEND / "src" / "styles.css"
SETTINGS = FRONTEND / "src" / "pages" / "SettingsPage.tsx"


def _tokens(block: str) -> dict[str, str]:
    return {m[0]: m[1].strip() for m in re.findall(r"(--[\w-]+):\s*([^;]+);", block)}


def _block(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[css.index("{", start) + 1 : css.index("}", start)]


def test_the_saved_theme_is_applied_by_a_script_file_before_the_page_draws() -> None:
    html = INDEX.read_text(encoding="utf-8")
    head = html[: html.index("</head>")]
    assert '<script src="/theme-boot.js"></script>' in head
    # The CSP allows scripts from this site only, so the boot step cannot be inline.
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html)
    assert BOOT.exists()


def test_the_boot_script_and_the_app_read_the_same_key_and_values() -> None:
    boot = BOOT.read_text(encoding="utf-8")
    theme = THEME.read_text(encoding="utf-8")
    key = re.search(r"THEME_KEY = '([^']+)'", theme)
    assert key is not None
    assert f"getItem('{key[1]}')" in boot
    assert "t === 'light' || t === 'dark'" in boot
    assert "export type Theme = 'light' | 'dark' | 'system'" in theme
    # System is the absence of a choice: no attribute, so the device's setting decides.
    assert "removeAttribute('data-theme')" in theme


def test_dark_chosen_and_dark_from_the_device_use_the_same_colours_for_every_token() -> None:
    css = CSS.read_text(encoding="utf-8")
    light = _tokens(_block(css, ":root {"))
    from_device = _tokens(_block(css, ":root:not([data-theme='light'])"))
    chosen = _tokens(_block(css, ":root[data-theme='dark'] {"))
    assert from_device == chosen
    colours = {k for k, v in light.items() if v.startswith("#")}
    assert colours <= set(chosen), f"no dark value for {sorted(colours - set(chosen))}"


def test_every_colour_token_the_stylesheet_uses_is_defined() -> None:
    css = CSS.read_text(encoding="utf-8")
    defined = set(re.findall(r"(--[\w-]+):", css))
    used = set(re.findall(r"var\((--[\w-]+)", css))
    # An undefined token falls back to a light-only colour and stays light in dark.
    assert used <= defined, f"undefined: {sorted(used - defined)}"


def test_settings_offers_light_dark_and_system_on_this_device() -> None:
    page = SETTINGS.read_text(encoding="utf-8")
    assert "<Appearance />" in page
    assert "export const THEMES: Theme[] = ['light', 'dark', 'system']" in THEME.read_text(
        encoding="utf-8"
    )
    assert 'role="radiogroup" aria-label="Appearance"' in page
