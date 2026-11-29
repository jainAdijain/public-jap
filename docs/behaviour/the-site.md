# The site in a browser

**Requirements:** UI-1 ([requirements.md](../intent/requirements.md)). The tests that prove it
are in [traceability.md](traceability.md).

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
