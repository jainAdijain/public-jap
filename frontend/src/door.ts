// What the front door asks a visitor to do (UI-5, UI-5): one action, shown on every button of
// the page. A signed-out visitor is anonymous, so the page can only go by what this browser
// remembers and by the sign-up setting. JAP never asks the server whether an address is
// invited or has an account before sign-in: that would let anyone test an address.
//
// Each memory is a bare flag in localStorage, never an address or an id: only that something
// happened in this browser.

/** Set once a session opens in this browser. */
export const SIGNED_IN_HERE_KEY = 'jap.signedInHere'
/** Set once an account is created in this browser, before its email is confirmed. */
export const REGISTERED_HERE_KEY = 'jap.registeredHere'
/** Set when the admin's invite link (`/?invite=`) is opened in this browser. */
export const INVITED_HERE_KEY = 'jap.invitedHere'

const has = (key: string): boolean => {
  try {
    return window.localStorage.getItem(key) === '1'
  } catch {
    return false
  }
}

const remember = (key: string): void => {
  try {
    window.localStorage.setItem(key, '1')
  } catch {
    // Private mode or storage off: this browser just sees the door as a stranger would.
  }
}

export const rememberSignedInHere = (): void => remember(SIGNED_IN_HERE_KEY)
export const rememberRegisteredHere = (): void => remember(REGISTERED_HERE_KEY)
export const rememberInvitedHere = (): void => remember(INVITED_HERE_KEY)

/** An account belongs to this browser: it signed in here, or was created here. */
export const accountHere = (): boolean => has(SIGNED_IN_HERE_KEY) || has(REGISTERED_HERE_KEY)

/** open: go into JAP. sign-in, create: the Sign in screen in that form. invite: email the admin. */
export type DoorAsk = 'open' | 'sign-in' | 'create' | 'invite'

/**
 * The one thing the door asks, in order: signed in now, an account known here, anyone may
 * sign up, this browser opened an invite while invites are being taken, and otherwise ask
 * for an invite. A person with an account on a new device looks like a stranger here, which
 * is why the invite door keeps a small "Sign in" link under its button.
 */
export function doorAsk(signedIn: boolean, signUpOpen: boolean, signUpByInvite: boolean): DoorAsk {
  if (signedIn) return 'open'
  if (accountHere()) return 'sign-in'
  if (signUpOpen) return 'create'
  if (signUpByInvite && has(INVITED_HERE_KEY)) return 'create'
  return 'invite'
}
