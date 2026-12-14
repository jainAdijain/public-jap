"""The front door: what a signed-out visitor sees at the site's address (UI-5, decision 50).

There is no UI test runner, so these tests read the files the browser runs, as test_theme.py
does. The page makes promises to strangers, so each feature claim is tied to the code or the
README section that says JAP does it: a claim that stops being true fails here.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LANDING = ROOT / "frontend" / "src" / "pages" / "LandingPage.tsx"
APP = ROOT / "frontend" / "src" / "App.tsx"
CSS = ROOT / "frontend" / "src" / "styles.css"
README = ROOT / "README.md"
FLOW = ROOT / "backend" / "pipeline" / "apply" / "flow.py"


def _tokens(block: str) -> dict[str, str]:
    return {m[0]: m[1].strip() for m in re.findall(r"(--[\w-]+):\s*([^;]+);", block)}


def _block(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[css.index("{", start) + 1 : css.index("}", start)]


def test_a_signed_out_visitor_at_the_bare_address_sees_the_front_door() -> None:
    app = APP.read_text(encoding="utf-8")
    door = re.search(r"if \(!state\.user && (.+)\) return <LandingPage", app)
    assert door is not None
    # Only the bare address, only once someone can invite, and Sign in is one press away.
    assert "state.has_accounts" in door[1] and "cameToDoor" in door[1] and "path === '/'" in door[1]
    assert "!window.location.search && !window.location.hash && !signedInHereBefore()" in app
    assert "onSignIn={() => goTo(SIGN_IN_PATH)}" in app
    # The door comes before Sign in, which still answers every other signed-out address.
    assert app.index("<LandingPage") < app.index("if (!state.user) return <SignInPage")


def test_a_browser_that_signed_in_before_and_an_invite_link_skip_the_door() -> None:
    app = APP.read_text(encoding="utf-8")
    admin = (ROOT / "frontend" / "src" / "pages" / "AdminPage.tsx").read_text(encoding="utf-8")
    assert "export const SIGNED_IN_HERE_KEY = 'jap.signedInHere'" in app
    assert "if (user) rememberSignedInHere()" in app
    # Only that a session opened here is kept, never who: the value is a bare flag.
    assert "setItem(SIGNED_IN_HERE_KEY, '1')" in app
    # The admin's invite link carries ?invite=, so an invited person lands on Sign in.
    assert "/?invite=${encodeURIComponent(address)}" in admin


def test_anyone_signed_in_or_not_can_open_the_front_door_at_welcome() -> None:
    app = APP.read_text(encoding="utf-8")
    page = LANDING.read_text(encoding="utf-8")
    assert "export const WELCOME_PATH = '/welcome'" in app
    welcome = app.index("if (path === WELCOME_PATH)")
    # Before the signed-out branch, so a session does not hide it.
    assert (
        app.index("if (!state) return null")
        < welcome
        < app.index("if (!state.user) return <SignInPage")
    )
    assert "signedIn={!!state.user}" in app and "goTo(state.user ? '/' : SIGN_IN_PATH)" in app
    assert "{signedIn ? 'Open JAP' : 'Sign in'}" in page


def test_the_invite_button_writes_to_the_jap_admin_address() -> None:
    page = LANDING.read_text(encoding="utf-8")
    assert "export const INVITE_ADDRESS = 'jap-admin@tutorial.monster'" in page
    assert "const INVITE_HREF = `mailto:${INVITE_ADDRESS}" in page
    assert page.count("href={INVITE_HREF}") == 2
    # The address is shown as text too, for a visitor with no mail app.
    assert "{INVITE_ADDRESS}</p>" in page


def test_every_feature_claim_is_something_jap_does_today() -> None:
    page = LANDING.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    flow = FLOW.read_text(encoding="utf-8")
    sites = "Greenhouse, Lever, Ashby, Workable, SmartRecruiters or Recruitee"
    assert sites in page
    assert "Greenhouse, Lever, Ashby, Workable, SmartRecruiters and Recruitee" in readme
    # Forms filled from the profile, the resume and the answer bank; answers saved for next time.
    assert "come from My profile, by code" in readme
    assert "The resume field gets your active resume" in readme
    assert "the answers go to the" in readme and "answer bank" in readme
    assert "saves your answer" in page
    # Nothing is sent until the person approves (Review mode, the default).
    assert "Nothing is sent until you" in readme and "nothing is sent until you approve" in page
    # JAP never solves a CAPTCHA: the job stops and the person applies by hand.
    assert "does not solve" in flow and "apply by hand" in flow
    assert "JAP never solves a CAPTCHA" in page
    # No personal data reaches a model; the data can be downloaded or deleted.
    assert "No name, email, phone, address or profile link is sent to any model" in readme
    assert "never sent to an AI model" in page
    assert "**Download my data**" in readme and "download or" in page


def test_the_front_door_is_light_whatever_the_device_says() -> None:
    css = CSS.read_text(encoding="utf-8")
    light = _tokens(_block(css, ":root {"))
    door = _tokens(_block(css, ".landing {"))
    assert "color-scheme: light" in _block(css, ".landing {")
    colours = {k: v for k, v in door.items() if k in light}
    assert colours, "the front door sets no theme tokens"
    assert colours == {k: light[k] for k in colours}
