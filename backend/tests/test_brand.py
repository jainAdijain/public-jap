"""The site names itself in the browser tab and in a shared link (UI-1).

A browser tab, a bookmark and a link pasted into a chat all show what `frontend/index.html`
says before any script runs: the title, the icon and the Open Graph tags. Until v0.26.0 that
was the bare word "JAP" and the browser's blank page icon. These tests read the page and the
files in `frontend/public/` it points at, so a renamed or deleted icon fails here instead of
showing a broken image in someone's tab.
"""

import re
import struct
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
INDEX = FRONTEND / "index.html"
PUBLIC = FRONTEND / "public"
APP = FRONTEND / "src" / "App.tsx"
NAME = "JAP Pilot"


class _Head(HTMLParser):
    """The title, the <link> tags and the <meta> tags of a page."""

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.links: list[dict[str, str]] = []
        self.meta: dict[str, str] = {}
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "link":
            self.links.append(a)
        elif tag == "meta" and "content" in a:
            self.meta[a.get("property") or a.get("name", "")] = a["content"]

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data


def _head() -> _Head:
    head = _Head()
    head.feed(INDEX.read_text(encoding="utf-8"))
    return head


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a PNG"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def _public(href: str) -> Path:
    """The file an absolute path or a URL on the site is served from."""
    return PUBLIC / re.sub(r"^https://[^/]+", "", href).lstrip("/")


def test_the_tab_says_jap_pilot_and_shows_its_icon() -> None:
    head = _head()
    assert head.title.strip() == NAME
    icons = {link["href"]: link for link in head.links if link.get("rel") == "icon"}
    assert set(icons) == {"/favicon.svg", "/favicon-32.png"}
    ET.parse(_public("/favicon.svg"))  # well-formed, or the browser shows nothing
    assert _png_size(_public("/favicon-32.png")) == (32, 32)
    touch = [link["href"] for link in head.links if link.get("rel") == "apple-touch-icon"]
    assert touch == ["/apple-touch-icon.png"]
    assert _png_size(_public(touch[0])) == (180, 180)


def test_a_shared_link_shows_the_name_a_line_and_a_picture() -> None:
    meta = _head().meta
    assert meta["og:title"] == NAME
    assert meta["og:site_name"] == NAME
    assert meta["og:description"] and meta["description"]
    assert meta["og:url"] == "https://jappilot.tutorial.monster/"  # decision 32
    assert meta["og:image"].startswith("https://jappilot.tutorial.monster/")
    image = _public(meta["og:image"])
    assert _png_size(image) == (int(meta["og:image:width"]), int(meta["og:image:height"]))
    assert meta["twitter:card"] == "summary_large_image"


def test_each_screen_puts_its_name_and_the_waiting_count_in_the_tab() -> None:
    app = APP.read_text(encoding="utf-8")
    assert "document.title = `${needsYou > 0 ? `(${needsYou}) ` : ''}${LABELS[view]} · " in app
    assert f"{NAME}`" in app
