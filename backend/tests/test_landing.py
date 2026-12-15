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
DOOR = ROOT / "frontend" / "src" / "door.ts"
SIGN_IN = ROOT / "frontend" / "src" / "pages" / "SignInPage.tsx"
CSS = ROOT / "frontend" / "src" / "styles.css"
README = ROOT / "README.md"
FLOW = ROOT / "backend" / "pipeline" / "apply" / "flow.py"


def _tokens(block: str) -> dict[str, str]:
    return {m[0]: m[1].strip() for m in re.findall(r"(--[\w-]+):\s*([^;]+);", block)}


def _block(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[css.index("{", start) + 1 : css.index("}", start)]


def test_a_stranger_at_the_bare_address_is_sent_to_the_front_door_at_welcome() -> None:
    app = APP.read_text(encoding="utf-8")
    door = re.search(r"const toDoor = (.+)\n", app)
    assert door is not None
    # Only the bare address, only once someone can invite, and only a browser new to JAP.
    for part in ("!state.user", "state.has_accounts", "cameToDoor", "path === '/'"):
        assert part in door[1]
    assert "!window.location.search && !window.location.hash && !accountHere()" in app
    # One address for the door: the bare address becomes /welcome rather than showing it.
    assert "window.history.replaceState(null, '', WELCOME_PATH)" in app
    assert app.count("<LandingPage") == 1


def test_a_browser_that_signed_in_before_and_an_invite_link_skip_the_door() -> None:
    app = APP.read_text(encoding="utf-8")
    door = DOOR.read_text(encoding="utf-8")
    admin = (ROOT / "frontend" / "src" / "pages" / "AdminPage.tsx").read_text(encoding="utf-8")
    assert "export const SIGNED_IN_HERE_KEY = 'jap.signedInHere'" in door
    assert "if (user) rememberSignedInHere()" in app
    # An account created here counts too, before its email link is opened.
    assert "has(SIGNED_IN_HERE_KEY) || has(REGISTERED_HERE_KEY)" in door
    # Only that a session opened here is kept, never who: the value is a bare flag.
    assert "window.localStorage.setItem(key, '1')" in door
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
    assert "doorAsk(!!state.user, state.sign_up_open, state.sign_up_by_invite)" in app
    assert "to === 'open' ? '/' : to === 'create' ? SIGN_UP_PATH : SIGN_IN_PATH" in app
    assert "open: 'Open JAP'" in page


def test_the_invite_button_writes_to_the_jap_admin_address() -> None:
    page = LANDING.read_text(encoding="utf-8")
    assert "export const INVITE_ADDRESS = 'jap-admin@tutorial.monster'" in page
    assert "const INVITE_HREF = `mailto:${INVITE_ADDRESS}" in page
    assert page.count("href={INVITE_HREF}") == 1  # inside DoorButton, for the invite ask
    assert "if (ask === 'invite')" in page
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


def _door_ask_body() -> str:
    door = DOOR.read_text(encoding="utf-8")
    start = door.index("export function doorAsk(")
    return door[start : door.index("\n}", start)]


def test_the_door_asks_one_thing_in_order_open_sign_in_create_then_invite() -> None:
    body = _door_ask_body()
    steps = [
        "if (signedIn) return 'open'",
        "if (accountHere()) return 'sign-in'",
        "if (signUpOpen) return 'create'",
        "if (signUpByInvite && has(INVITED_HERE_KEY)) return 'create'",
        "return 'invite'",
    ]
    places = [body.index(step) for step in steps]
    assert places == sorted(places)


def test_every_button_on_the_door_asks_for_the_same_thing() -> None:
    page = LANDING.read_text(encoding="utf-8")
    # The top, the band and the footer each draw the one DoorButton; no fixed label is left.
    assert page.count("<DoorButton ask={ask} onGo={onGo}") == 3
    for fixed in (">\n              Request an invite", "Email for an invite", "'Sign in'}"):
        assert fixed not in page
    labels = {
        "open: 'Open JAP'",
        "'sign-in': 'Sign in'",
        "create: 'Create your account'",
        "invite: 'Request an invite'",
    }
    assert all(label in page for label in labels)
    # The invite-only line and the small Sign in link show only on the invite door.
    invite_only = page.index("{ask === 'invite' && (")
    assert invite_only < page.index("Invite-only for now") < page.index("onGo('sign-in')")


def test_the_door_never_asks_the_server_who_an_address_belongs_to() -> None:
    door = DOOR.read_text(encoding="utf-8")
    page = LANDING.read_text(encoding="utf-8")
    # Nothing on the door calls the API: it goes by the browser and the sign-up setting.
    for source in (door, page):
        assert "fetch(" not in source and "from '../api/client'" not in source
        assert "from './api/client'" not in source
    # The flags are bare: no address or id is ever written.
    assert door.count("localStorage.setItem(") == 1


def test_an_invite_link_and_a_new_account_are_remembered_for_the_door() -> None:
    sign_in = SIGN_IN.read_text(encoding="utf-8")
    door = DOOR.read_text(encoding="utf-8")
    assert "export const INVITED_HERE_KEY = 'jap.invitedHere'" in door
    assert "export const REGISTERED_HERE_KEY = 'jap.registeredHere'" in door
    assert "if (invited) rememberInvitedHere()" in sign_in
    # Remembered as soon as sign-up answers, before the emailed link is opened.
    sign_up = sign_in.index("await auth.signUp(")
    assert (
        sign_up
        < sign_in.index("rememberRegisteredHere()", sign_up)
        < sign_in.index("else if (res.verify_email) go('verify-sent')", sign_up)
    )
    # Create your account opens Sign in on its create form, at /sign-up.
    assert "((invited || creating) && canCreate) ? 'create'" in sign_in
    assert "creating={path === SIGN_UP_PATH}" in APP.read_text(encoding="utf-8")


def test_sign_in_offers_an_invite_when_sign_up_is_paused_for_a_shared_computer() -> None:
    sign_in = SIGN_IN.read_text(encoding="utf-8")
    assert sign_in.count("New here? Request an invite") == 2
    assert sign_in.count("href={INVITE_HREF}") == 2
