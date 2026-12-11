/** The job-seeking app's screens. The admin's Users, System and Feedback pages are in the admin
 * console at /admin (AUTH-14, admin/AdminConsole.tsx), never in this list. */
export type View = 'jobs' | 'profile' | 'prefs' | 'insights' | 'settings'
export const VIEWS: View[] = ['jobs', 'profile', 'prefs', 'insights', 'settings']

export const go = (v: View) => {
  window.location.hash = v
}

/** Where the admin console lives (AUTH-14). Caddy and Vite serve index.html for it like any path. */
export const ADMIN_PATH = '/admin'
