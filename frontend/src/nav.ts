export type View = 'jobs' | 'profile' | 'prefs' | 'insights' | 'settings' | 'feedback'
export const VIEWS: View[] = ['jobs', 'profile', 'prefs', 'insights', 'settings', 'feedback']
/** Screens only the admin has (FB-4); anyone else who types one in lands on Jobs. */
export const ADMIN_VIEWS: View[] = ['feedback']

export const go = (v: View) => {
  window.location.hash = v
}
