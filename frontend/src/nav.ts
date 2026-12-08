export type View = 'jobs' | 'profile' | 'prefs' | 'insights' | 'settings' | 'users' | 'feedback'
export const VIEWS: View[] = ['jobs', 'profile', 'prefs', 'insights', 'settings', 'users', 'feedback']
/** Screens only the admin has (FB-4; the Users page, AUTH-12); anyone else who types one in lands on Jobs. */
export const ADMIN_VIEWS: View[] = ['users', 'feedback']

export const go = (v: View) => {
  window.location.hash = v
}
