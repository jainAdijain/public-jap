export type View = 'jobs' | 'profile' | 'prefs' | 'insights' | 'settings' | 'users' | 'system' | 'feedback'
export const VIEWS: View[] = ['jobs', 'profile', 'prefs', 'insights', 'settings', 'users', 'system', 'feedback']
/** Screens only the admin has (FB-4; the Users page, AUTH-12; the System page, AUTH-13); anyone else who types one in lands on Jobs. */
export const ADMIN_VIEWS: View[] = ['users', 'system', 'feedback']

export const go = (v: View) => {
  window.location.hash = v
}
