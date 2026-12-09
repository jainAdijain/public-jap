"""Profile links show whose site they are on, and forms get the right one (UI-3).

Each link on the Profile page starts with a tile: the site's own logo in its colour when JAP
knows the site, a globe for any other, read from the address and never from the name. A known
site needs no name box, since its name is the site's; other sites keep the box, and a website
field on a job form takes the link whose name says what it asks for ("Portfolio") before
falling back to the first site that is not a profile somewhere else. The page is browser code
with no UI test runner, so its tests read the source the way test_brand.py reads index.html.
"""

import re
from pathlib import Path

from pipeline.apply import fields as rules
from pipeline.apply.form import FormField

SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"
BRANDS = SRC / "pages" / "linkBrands.ts"
PROFILE = SRC / "pages" / "ProfilePage.tsx"


class _P:
    full_name = "Asha Rao"
    email = None
    phone = None
    locations: list[str] = []

    def __init__(self, links: list[dict[str, str]]) -> None:
        self.links = links


def _website(label: str, links: list[dict[str, str]]) -> tuple[str, str] | None:
    field = FormField(key="k", label=label, type="text", required=False)
    return rules.contact_value(field, _P(links))  # type: ignore[arg-type]


def test_a_website_field_gets_the_link_named_for_what_it_asks() -> None:
    links = [
        {"label": "LinkedIn", "url": "https://linkedin.com/in/asha"},
        {"label": "Blog", "url": "https://asha.blog"},
        {"label": "Portfolio", "url": "https://asha.dev"},
    ]
    assert _website("Portfolio URL", links) == ("website", "https://asha.dev")
    assert _website("Blog", links) == ("website", "https://asha.blog")
    # Nothing named for it: the first of the person's own sites, as before.
    assert _website("Personal website", links) == ("website", "https://asha.blog")


def test_a_website_field_takes_my_own_site_over_a_profile_elsewhere() -> None:
    links = [
        {"label": "X", "url": "https://x.com/asha"},
        {"label": "LeetCode", "url": "https://leetcode.com/u/asha"},
        {"label": "", "url": "https://asha.dev"},
    ]
    assert _website("Website", links) == ("website", "https://asha.dev")
    # Only profiles elsewhere: one of them still beats leaving the field empty.
    assert _website("Website", links[:2]) == ("website", "https://x.com/asha")
    assert _website("Website", [{"label": "GitHub", "url": "https://github.com/asha"}]) is None


def test_every_known_site_has_hosts_a_colour_and_a_logo() -> None:
    text = BRANDS.read_text()
    rows = re.findall(r"\{ name: '([^']+)', hosts: \[([^\]]+)\], color: '(#[0-9A-F]{6})', "
                      r"ink: (true|false), (path|letter): '([^']+)' \}", text)  # fmt: skip
    names = [r[0] for r in rows]
    for wanted in ("LinkedIn", "GitHub", "X", "LeetCode", "Kaggle", "Stack Overflow", "Medium"):
        assert wanted in names
    hosts = [h for r in rows for h in re.findall(r"'([^']+)'", r[1])]
    assert len(hosts) == len(set(hosts)), "a host belongs to one site only"
    assert "twitter.com" in hosts and "x.com" in hosts
    for _, _, _, _, kind, shape in rows:
        assert (len(shape) == 1) if kind == "letter" else shape[0] in "Mm"
    assert text.count("{ name: '") == len(rows), "every site row parses"


def test_a_link_row_shows_its_icon_and_names_a_known_site_by_its_address() -> None:
    page = PROFILE.read_text()
    assert "<LinkIcon url={link.url} />" in page
    # The name box shows only for a site JAP does not know.
    name_box = r'\{!brandFor\(link\.url\) && \(\s*<input type="text" aria-label="Link name"'
    assert re.search(name_box, page)
    # Changing the address to a known site names the link after it.
    assert "const label = now ? now.name" in page
    # Links are a person's data: the feedback trace leaves the whole field out (FB-4).
    links_field = r'<div className="f" data-no-trace>\s*<span className="lab">Links</span>'
    assert re.search(links_field, page)
