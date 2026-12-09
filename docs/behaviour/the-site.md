# The site in a browser

**Requirements:** UI-1, UI-2 ([requirements.md](../intent/requirements.md)). The tests that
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

