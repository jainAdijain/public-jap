/* Light, Dark or System (UI-4).

   The dark colours were already in styles.css, switched on by the device's own setting
   (prefers-color-scheme). This adds the choice: Light and Dark put data-theme on <html>, which
   the stylesheet obeys whatever the device says; System takes it off and the device decides.

   The choice is kept per device in localStorage, not on the account (decision 47): a phone can
   follow its own night setting while a laptop stays light, the sign-in page already knows it,
   and no migration or route is needed. public/theme-boot.js applies it before the first paint;
   keep its key and values in step with these. */

export type Theme = 'light' | 'dark' | 'system'
export const THEMES: Theme[] = ['light', 'dark', 'system']
export const THEME_KEY = 'jap.theme'

export function savedTheme(): Theme {
  try {
    const t = window.localStorage.getItem(THEME_KEY)
    return t === 'light' || t === 'dark' ? t : 'system'
  } catch {
    return 'system'
  }
}

export function applyTheme(theme: Theme): void {
  const root = document.documentElement
  if (theme === 'system') root.removeAttribute('data-theme')
  else root.setAttribute('data-theme', theme)
}

export function setTheme(theme: Theme): void {
  try {
    if (theme === 'system') window.localStorage.removeItem(THEME_KEY)
    else window.localStorage.setItem(THEME_KEY, theme)
  } catch {
    // Storage blocked: the choice lasts until the tab closes.
  }
  applyTheme(theme)
}

/** Whether the page is dark right now, for System's "now dark" line. */
export function isDark(): boolean {
  const set = document.documentElement.getAttribute('data-theme')
  if (set) return set === 'dark'
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

/** Another tab changed the choice: follow it here too. */
export function followOtherTabs(onChange: (t: Theme) => void): () => void {
  const onStorage = (e: StorageEvent) => {
    if (e.key !== THEME_KEY && e.key !== null) return
    const t = savedTheme()
    applyTheme(t)
    onChange(t)
  }
  window.addEventListener('storage', onStorage)
  return () => window.removeEventListener('storage', onStorage)
}
