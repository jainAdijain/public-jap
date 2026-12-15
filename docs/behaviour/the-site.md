# The site in a browser

**Requirements:** UI-1, UI-2, UI-3, UI-4, UI-5 ([requirements.md](../intent/requirements.md)). The tests that
prove them are in [traceability.md](traceability.md).

The long-form version is `README.md` (The screens). Code: `frontend/index.html`,
`frontend/public/`, `frontend/src/App.tsx`.

## Name, icon and link preview

- **The tab says JAP** (decision 34), not "JAP Pilot", even though the address is jappilot. Before anyone signs in, and on the sign-in screen,
  the title is `JAP`. Signed in, each screen names itself, with the count of jobs that
  need you in front when there are any: `(3) Jobs · JAP`, `Settings · JAP`.
  Signing out puts it back to `JAP`.
- **The icon is a white paper plane on JAP's teal** (`#0d7a6f`, the `--accent` colour),
  in a rounded square. `frontend/public/favicon.svg` is the source; `favicon-32.png` is for
  browsers without SVG icons and `apple-touch-icon.png` (180 by 180) is what a phone uses
  when the site is added to its home screen. Vite copies `frontend/public/` to the root of
  the build, and Caddy serves those files as they are; the Content-Security-Policy already
  allows images from the site itself.
- **A shared link previews.** `index.html` carries Open Graph and Twitter card tags: the
  name, one line on what JAP does, and `og-image.png` (1200 by 630, the icon and the
  name on the sidebar's navy). `og:url` and `og:image` are absolute and name live's address
  (decision 32), because chat apps fetch the picture from the address in the tag; a link to a
  local stack therefore previews with live's picture.
- **Nothing here is personal.** The title shows a count, never a job title or a company, so
  a shared screen or a screenshot of the tab bar gives nothing away.

The sidebar still shows the older `JAP` mark and "Job Application Pipeline"; bringing it in
line with the icon is not done yet.

The version number is not under "Job Application Pipeline": it sits at the very foot of the
sidebar, below the email address and Sign out, in small muted text, for every account. On a
phone the foot of the sidebar is hidden, as it was before, so the version is not shown there.

## The front door (UI-5)

The front door has one address, `/welcome`, for everyone (decision 50). A stranger who opens
the bare address (`/`, with no query and no `#screen`) is sent there before Sign in. Code: `frontend/src/pages/LandingPage.tsx`,
`frontend/src/door.ts`, the `toDoor` redirect and the `WELCOME_PATH` branch in
`frontend/src/App.tsx`, `.landing` in `frontend/src/styles.css`.

- **One action per visitor** (decision 51, Aditya, 15 Dec 2026). The button at the top, the
  main button in the band and the button in the footer all ask for the same one thing,
  chosen by `doorAsk` in `door.ts` in this order:

  | The visitor | Every button says | It goes to |
  | --- | --- | --- |
  | Signed in now | **Open JAP** | `/` |
  | This browser has signed in before, or created an account (even one whose email is not confirmed yet) | **Sign in** | `/sign-in` |
  | Anyone may sign up (sign-up not paused) | **Create your account** | `/sign-up`, Sign in on its create form |
  | This browser opened the admin's invite link, and invites are being taken | **Create your account** | `/sign-up` |
  | Anyone else | **Request an invite** | the `mailto:` below |

  The page is shown before sign-in, so JAP does not know who the visitor is. It goes only by
  three bare flags in `localStorage` (`jap.signedInHere`, `jap.registeredHere`,
  `jap.invitedHere`; none holds an address or an id) and the sign-up setting. It never asks
  the server whether an address is invited or has an account, because that would let anyone
  test an address. So someone with an account or an invite on a new device, or after clearing
  the browser, sees **Request an invite**, with a small line under it: "Already have an
  account or an invite? Sign in", a text link to `/sign-in`, where "I was invited: create an
  account" still is. On a shared computer the door says Sign in to everyone after the first
  person, so Sign in itself carries **New here? Request an invite** whenever sign-up is
  paused. A flag left behind by a deleted account or a withdrawn invite only changes the
  button; Sign in or Create account then says what is wrong.
- **What it says.** A navy band with one line on what JAP does, the button above
  and a small preview of the Jobs screen (made-up roles and companies, labelled "An example,
  not real jobs", in the Jobs screen's own status colours). Under it five features: follow
  companies on the six job sites, see only the jobs that fit, forms filled in for you, answers
  saved and reused, and you stay in charge (nothing sent without approval; JAP never solves a
  CAPTCHA, the person finishes that application). A footer says the workspace is private, no
  name, email or phone reaches a model, and the data can be downloaded or deleted.
- **The invite.** When the door asks for an invite, each button is `mailto:jap-admin@tutorial.monster` with the subject
  "Invite request for JAP", and the address is shown as text for a visitor with no mail app.
  The admin adds the address on the Invites tab by hand; nothing is stored by the page.
- **Its own address.** `/welcome` shows the same page to anyone, signed in or not (Aditya,
  14 Dec 2026), so it can be linked from anywhere. Signed in, every button says **Open JAP**
  and goes to `/`, and the invite asks are gone. The routes are: `/` the app (or the door for
  a stranger), `/welcome` the door, `/sign-in` Sign in, `/sign-up` Sign in opened on its
  create form, `/admin` the admin console. A stranger at `/` has the address
  replaced by `/welcome` (no new history entry), so Back leaves the site as before.
- **Sign in** and **Create your account** go to `/sign-in` and `/sign-up`, the same sign-in
  screen as before; Back returns to the door. Signed in there, the address becomes `/` again.
- **Who skips it.** The door is for strangers; JAP cannot know who someone is before they
  sign in, so it goes by the browser and the link. A browser that has had a session before, or
  where an account was created, skips it for good (`jap.signedInHere` or `jap.registeredHere`
  in `localStorage`, bare flags that say nothing about the account; Aditya, 14 and 15 Dec
  2026). An invited person arrives by the admin's
  `/?invite=<address>` link, and any address that carries something (that link, an emailed
  `?verify=` or `?reset=`, `?google=`, a `#screen` after a session ran out) goes straight to
  Sign in, decided once when the page loads because Sign in takes those tokens out of the
  address bar. Before the first account exists there is nobody to invite anyone, so the
  operator sees Sign in as before. A browser with storage off sees the door each time, as a
  stranger would.
- **Light only, for now.** `.landing` sets the light tokens whatever the device or the saved
  Appearance says. Sign in and the app still follow Appearance (UI-4).
- **Every claim is true today.** `test_landing.py` ties each feature line to the code or the
  README section that says JAP does it, so a claim that stops being true fails the build.

## First-time setup (UI-2)

A new account finds a **Set up your job search** card at the top of Jobs (decision 41). Code:
`backend/pipeline/setup.py`, `backend/api/setup.py`, `frontend/src/components/Setup.tsx`.

- **Five steps, ticked from the account's own data** (`GET /api/setup`): **Upload your
  resume** (a `resume_version` exists), **Check your skills** (a required or nice-to-have
  skill), **Add job titles and locations** (a job title), **Follow a company** (an active
  `board_follow`), and **Save and find your first jobs** (a search that succeeded after the
  first company was followed; one before it had nothing to look at). Nothing about the steps
  is stored, so the card resumes on any device, and a step done some other way counts.
- **The next step is open on the card**, with a line on what to do and a button. The words
  follow the account: with no AI, step 1 says skills will be added by hand and step 2 points
  at Job preferences; with AI and skills found in a fresh resume, step 2 opens Profile's
  "skills found" box. On a plan that follows one company, step 4 says so and asks for the one
  they want most. While a search runs, step 5 says it is searching.
- **A step opens its screen at `#<view>?setup=<step>`.** The section the step is about
  (`data-setup="<step>"` on Profile and Job preferences) is scrolled into view and lit up for
  a moment, and a bar says "Setup, step N of 5" with **Back to setup**. On a desktop the bar
  sits at the top of the screen; on a phone, where the sidebar is the top bar, it floats at
  the bottom and steps aside while Job preferences' Save bar is up.
- **Putting it away.** Once every step is done the card says "You're set up" with how many
  jobs fit, and `POST /api/setup` with `done` stores that on the account
  (`app_user.setup_outcome`, `setup_ended_at`); `done` is refused (409 `not_finished`) while a
  step is open. **Skip setup** stores `skipped` at any step. Either is for good, on every
  device, and a second one from another tab keeps the first. The **×** hides the card in this
  tab only (session storage), until the next sign-in.
- **Who sees it.** Not the admin. Accounts that already had a resume or followed a company when
  `0027_setup` ran are marked `before` and never see it; so do accounts made later only if
  they skip or finish it.
- **With the feedback questions** ([feedback.md](feedback.md)): while a step's bar is on the
  screen the question at a calm moment waits, and "first company" is not asked while the card
  shows; finishing setup asks "Was setting up clear?" in its place.

## Profile links show whose site they are on (UI-3)

Each link under Profile, Contact details, Links starts with a tile (decision 46). Code:
`frontend/src/pages/linkBrands.ts` (the sites), `frontend/src/pages/LinkIcon.tsx` (the tile),
`frontend/src/pages/ProfilePage.tsx`, `backend/pipeline/apply/fields.py`.

- **The site is read from the address, never from the name.** A host, or a subdomain of it,
  on the list shows that site's logo in its own colour: LinkedIn, GitHub, X (and twitter.com),
  GitLab, Stack Overflow, LeetCode, Kaggle, Hugging Face, Medium, Substack, DEV, Hashnode,
  Behance, Dribbble, YouTube, Instagram, Bluesky, Google Scholar and ORCID. Any other address
  shows a grey globe; an empty row a chain link. A `github.io` page is a person's own site, so
  it is a globe, not GitHub.
- **A known site needs no name box.** Its row is the tile, the address and Remove; typing or
  pasting a known address names the link after the site (that name is saved, and is what a
  form's "LinkedIn" or "GitHub" field reads besides the address). Moving the address to another
  site clears that name and brings the box back, labelled "Name (e.g. Portfolio, Blog)", since
  two globes look alike. A link saved before keeps the name it had.
- **The "Found in your resume" chips** carry the same icon, and adding one names it the same way.
- **The logos are inline SVG**, drawn from Simple Icons (CC0; LinkedIn's from Simple Icons 9,
  before LinkedIn had it taken out) and Bootstrap Icons (MIT) for the globe and chain. Nothing
  is fetched from another server. Kaggle and Medium are wordmarks too small to read at 18
  pixels, so they are a letter on the site's colour; black logos (GitHub, X, Medium, DEV) take
  the text colour, so they show in dark mode.
- **The whole Links field is `data-no-trace`**: addresses and names are a person's data, and a
  "+ linkedin.com/in/..." chip was a button label the feedback trace could pick up (FB-4).
- **A website field on a job form** ("Portfolio", "Blog", "Website") takes the link whose name
  says what it asks for, then the first link that is not a profile on one of the sites above,
  then, as before, the first that is not LinkedIn or GitHub.

## Light, Dark or System (UI-4)

Settings opens with **Appearance**: Light, Dark or System (decision 47). Code:
`frontend/src/theme.ts`, `frontend/public/theme-boot.js`, `frontend/src/pages/SettingsPage.tsx`,
`frontend/src/styles.css`.

- **System is the default** and follows the device's own setting, switching with it while the
  page is open; the line under the switch says which it is now ("Now dark, because this device
  is set to dark."). Light and Dark hold whatever the device says.
- **The colours are tokens** in `styles.css`: one light set on `:root`, and one dark set used
  both when the device is dark and nothing says `light`, and when `<html data-theme="dark">`.
  Light and Dark set that attribute; System removes it. A new colour goes in as a token in all
  three blocks; `test_theme.py` fails on a token with no dark value or one used but never set.
- **Kept on this device** in `localStorage` under `jap.theme` (nothing stored means System), not
  on the account, so the sign-in page already knows it and a phone keeps its own. Changing it in
  one tab changes every open tab.
- **No flash of light.** `public/theme-boot.js` runs in the `<head>` before the page draws and
  sets the attribute. It is a file, not an inline script, because the Content-Security-Policy
  allows scripts from this site only.

## The admin console (AUTH-14)

The site is two apps from one bundle. The job-seeking app at `/` has Jobs, Profile, Job
preferences, Insights, Settings and Send feedback, for everyone, the admin included; it has no
Users, System or Feedback page, no red "needs the admin" dot and no "Not the same job" in a
job's drawer. For the admin only, the sidebar ends with **Switch to admin**, outlined in amber,
which opens the **admin console** at `/admin` in one press. The console is a separate chunk
(`frontend/src/admin/AdminConsole.tsx`, loaded with `React.lazy`), so a member's browser never
downloads it. Its sidebar is purple with an amber JAP mark and items Users, Invites, System, AI
rules, Duplicates and Feedback (`#users`, `#users?tab=invites`, `#system`, `#system?tab=ai`,
`#duplicates`, `#feedback`); an amber bar at the top says admin mode is on, with **Back to job
seeking**. The tab's title reads "<page> · JAP Admin". Anyone but the admin who opens `/admin`
is sent to `/`; the admin in member mode sees a card with **Switch to admin** and **Back to job
seeking**. Caddy and Vite serve `index.html` for `/admin` like any other path.

