import { lazy, Suspense, useCallback, useEffect, useState } from 'react'

import { ADMIN_MODE_OFF_EVENT, auth, NEEDS_TERMS_EVENT, SIGNED_OUT_EVENT, type AuthState, type User } from './api/client'
import { AuthCtx, useAuth } from './authContext'
import { FeedbackButton, FeedbackNudge } from './components/Feedback'
import { SetupBar } from './components/Setup'
import { DeleteMyAccount, ExportMyData } from './components/YourData'
import { ago, errorText, plural } from './format'
import InsightsPage from './pages/InsightsPage'
import JobsPage from './pages/JobsPage'
import PreferencesPage from './pages/PreferencesPage'
import LandingPage from './pages/LandingPage'
import Legal from './pages/LegalPage'
import ProfilePage from './pages/ProfilePage'
import SettingsPage from './pages/SettingsPage'
import SignInPage, { TermsTick } from './pages/SignInPage'
import { googleOutcome } from './query'
import { searching, useApp } from './appContext'
import { ADMIN_PATH, go, VIEWS, type View } from './nav'
import { installTrace } from './trace'
import { AppProvider } from './store'

// The admin console (AUTH-14) is its own chunk: a member's browser never downloads it.
const AdminConsole = lazy(() => import('./admin/AdminConsole'))


const viewOf = (hash: string): View => {
  const v = hash.replace(/^#/, '').split('?')[0] as View
  return VIEWS.includes(v) ? v : 'jobs'
}

const inConsole = (path: string) => path === ADMIN_PATH || path.startsWith(`${ADMIN_PATH}/`)

const ICONS: Record<View, string> = {
  jobs: 'M3 9a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2',
  profile: 'M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM4 21c1-4 4-6 8-6s7 2 8 6',
  prefs: 'M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M14 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M8 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0M16 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  insights: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  settings: 'M12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1',
}
const LABELS: Record<View, string> = { jobs: 'Jobs', profile: 'Profile', prefs: 'Job preferences', insights: 'Insights', settings: 'Settings' }

function nextSearch(at: string): string {
  const [h, m] = at.split(':').map(Number)
  const now = new Date()
  const next = new Date(now)
  next.setHours(h, m, 0, 0)
  const today = next > now
  return `${today ? 'today' : 'tomorrow'} ${at.slice(0, 5)}`
}

function Shell({ onSwitchToAdmin }: { onSwitchToAdmin: () => void }) {
  const { profile, summary, runs, health, toast } = useApp()
  const { user, signOut } = useAuth()
  const [view, setView] = useState<View>(() => viewOf(window.location.hash))
  // What this tab does is remembered for a feedback entry: screens, presses, API routes (FB-4).
  useEffect(installTrace, [])
  // Back from Google while already signed in: Connect, from Settings (S16). Its answer
  // rides on ?google=, so it has to be read here or a refusal would pass unmentioned.
  useEffect(() => {
    const { problem, done } = googleOutcome()
    if (problem) toast({ text: problem, bad: true })
    else if (done === 'connected') toast('Google is connected to this account.')
  }, [toast])
  useEffect(() => {
    const onHash = () => {
      setView(viewOf(window.location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  // "/" jumps to the Jobs search box.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (document.activeElement?.tagName ?? '').toUpperCase()
      if (e.key === '/' && !['INPUT', 'SELECT', 'TEXTAREA'].includes(tag)) {
        e.preventDefault()
        go('jobs')
        setTimeout(() => document.getElementById('job-search')?.focus(), 0)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const needsYou = summary?.totals.needs_input ?? 0
  // The tab names the screen, and counts the jobs that need you so a background tab shows it (UI-1).
  useEffect(() => {
    document.title = `${needsYou > 0 ? `(${needsYou}) ` : ''}${LABELS[view]} · JAP`
    return () => {
      document.title = 'JAP'
    }
  }, [view, needsYou])
  const last = runs?.last
  const busy = searching(runs)
  return (
    <div className="app">
      <aside className="side">
        <div className="logo">
          <span className="logo-mark">JAP</span>
          <span className="logo-name">
            Job Application Pipeline
          </span>
          {health?.env && health.env !== 'prod' && (
            <span className={`env-badge env-${health.env}`} title={`This is the ${health.env} copy of JAP, not prod`}>
              {health.env.toUpperCase()}
            </span>
          )}
        </div>
        <nav aria-label="Sections">
          {VIEWS.map((v) => (
            <a key={v} href={`#${v}`} aria-current={view === v ? 'page' : undefined}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d={ICONS[v]} />
              </svg>
              {LABELS[v]}
              {v === 'jobs' && needsYou > 0 && (
                <span className="badge" title={`${plural(needsYou, 'job')} need you`}>
                  {needsYou}
                </span>
              )}
            </a>
          ))}
          {/* FB-1: always here, on every screen, for everyone */}
          <FeedbackButton />
          {/* AUTH-14: the admin's way into the console, one press, no code; nobody else has it. */}
          {user.is_admin && (
            <a
              href={ADMIN_PATH}
              className="side-switch"
              onClick={(e) => {
                e.preventDefault()
                onSwitchToAdmin()
              }}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6zM9 12l2 2 4-4" />
              </svg>
              Switch to admin
            </a>
          )}
        </nav>
        <div className="side-foot">
          <span>
            <span className={busy ? 'live busy' : 'live'} />
            <b>{busy ? 'Searching for new jobs…' : last ? `Updated ${ago(last.ended_at ?? last.created_at)}` : 'No search yet'}</b>
          </span>
          {profile && <span>{profile.daily_run ? `Next search ${nextSearch(profile.daily_run_at)}` : 'Daily search is off'}</span>}
          {profile && <span>Applying: {profile.apply_mode === 'automatic' ? 'JAP sends for you' : 'you send each one'}</span>}
          <span className="side-user">
            <span title={user.email}>{user.email}</span>
            <button type="button" className="btn-link side-signout" onClick={() => void signOut()}>
              Sign out
            </button>
          </span>
          {/* The version sits at the foot, out of the way of the name, for everyone to find */}
          <span className="side-version">Version 0.36.0</span>
        </div>
      </aside>
      <div className="work">
        {/* UI-2: while a setup step is open, which one, and the way back to the card */}
        <SetupBar />
        {view === 'jobs' && <JobsPage />}
        {view === 'profile' && <ProfilePage />}
        {view === 'prefs' && <PreferencesPage />}
        {view === 'insights' && <InsightsPage />}
        {view === 'settings' && <SettingsPage />}
      </div>
      <FeedbackNudge />
    </div>
  )
}

/**
 * The agreement screen (PRD S14), for an account made before this notice or before there
 * was one. New accounts tick the same box at sign-up, so this is only ever seen once.
 */
function TermsGate({ user, version, onAccepted, onSignOut }: { user: User; version: string; onAccepted: (u: User) => void; onSignOut: () => void }) {
  const [agreed, setAgreed] = useState(false)
  const [reading, setReading] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (reading) {
    return (
      <main className="auth">
        <div className="auth-card wide">
          <Legal />
          <button type="button" className="btn-primary auth-submit" onClick={() => setReading(false)}>
            Back
          </button>
        </div>
      </main>
    )
  }
  return (
    <main className="auth">
      <div className="auth-card">
        <h1>Before you carry on</h1>
        <p className="muted">
          JAP now says plainly what it stores about you, what it sends to an AI model, and what it does in your name. Nothing has changed about how it works; this is the first time it is written down.
        </p>
        <TermsTick checked={agreed} onChange={setAgreed} onRead={() => setReading(true)} />
        {error && (
          <p className="error-text small" role="alert">
            {error}
          </p>
        )}
        <button
          type="button"
          className="btn-primary auth-submit"
          disabled={busy || !agreed}
          onClick={() => {
            setBusy(true)
            setError(null)
            auth
              .acceptTerms(version)
              .then(onAccepted)
              .catch((err) => setError(errorText(err)))
              .finally(() => setBusy(false))
          }}
        >
          {busy ? 'One moment…' : 'Agree and carry on'}
        </button>
        <button type="button" className="btn-link" onClick={onSignOut}>
          Sign out instead
        </button>
        <hr className="rule" />
        {/* Not agreeing has to lead somewhere (S15), or the tick above is the only way out. */}
        <p className="help">Don't want to agree? Your data is still yours to take or delete.</p>
        {leaving ? (
          <DeleteMyAccount user={user} onDeleted={() => window.location.replace('/')} />
        ) : (
          <div className="inline">
            <ExportMyData onProblem={setError} />
            <button type="button" className="btn-link btn-danger" onClick={() => setLeaving(true)}>
              Delete my account
            </button>
          </div>
        )}
      </div>
    </main>
  )
}

/** Where the front door's Sign in goes (UI-5); Caddy serves index.html for any path. */
const SIGN_IN_PATH = '/sign-in'
/** The front door on its own address, for anyone, signed in or not (UI-5). */
export const WELCOME_PATH = '/welcome'
/** Set once a session opens in this browser; nothing about the account, only that it happened. */
export const SIGNED_IN_HERE_KEY = 'jap.signedInHere'
const signedInHereBefore = (): boolean => {
  try {
    return window.localStorage.getItem(SIGNED_IN_HERE_KEY) === '1'
  } catch {
    return false
  }
}
const rememberSignedInHere = (): void => {
  try {
    window.localStorage.setItem(SIGNED_IN_HERE_KEY, '1')
  } catch {
    // Private mode or storage off: this browser just sees the door again.
  }
}

/** Sign-in comes first (PRD S6): nothing else loads until there is a signed-in session. */
export default function App() {
  const [state, setState] = useState<AuthState | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [path, setPath] = useState(window.location.pathname)
  // The front door (UI-5) is for a stranger who typed the bare address. A link that carries
  // anything (the admin's ?invite= link, an emailed ?verify= or ?reset=, ?google=, a #screen)
  // goes straight to Sign in, and so does a browser that has signed in before. Decided once
  // here because Sign in takes those tokens back out of the address bar.
  const [cameToDoor] = useState(() => !window.location.search && !window.location.hash && !signedInHereBefore())
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname)
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])
  const goTo = useCallback((to: string) => {
    window.history.pushState(null, '', to)
    setPath(window.location.pathname)
  }, [])
  const load = useCallback(() => {
    auth.state().then(
      (s) => {
        setState(s)
        setFailed(null)
      },
      (err) => setFailed(errorText(err)),
    )
  }, [])
  useEffect(load, [load])
  // Any API call that finds the session gone (expired, or signed out elsewhere) returns here.
  useEffect(() => {
    const onSignedOut = () => setState((s) => (s && s.user ? { ...s, user: null, two_step_pending: false } : s))
    window.addEventListener(SIGNED_OUT_EVENT, onSignedOut)
    return () => window.removeEventListener(SIGNED_OUT_EVENT, onSignedOut)
  }, [])
  // The API refuses a notice that has changed under an open tab (S14): read the state
  // again, which brings back the current version and sends this browser to the tick.
  useEffect(() => {
    window.addEventListener(NEEDS_TERMS_EVENT, load)
    return () => window.removeEventListener(NEEDS_TERMS_EVENT, load)
  }, [load])
  const setUser = useCallback((user: User) => setState((s) => (s ? { ...s, user, has_accounts: true } : s)), [])
  // An admin call found admin mode off or lapsed (AUTH-14): read who we are again, so the
  // console shows the switch instead of failing call by call.
  useEffect(() => {
    const onOff = () => void auth.me().then(setUser, () => undefined)
    window.addEventListener(ADMIN_MODE_OFF_EVENT, onOff)
    return () => window.removeEventListener(ADMIN_MODE_OFF_EVENT, onOff)
  }, [setUser])
  const user = state?.user ?? null
  // A stranger at the bare address is sent to /welcome, so the front door has one address
  // for everyone (UI-5). Before the first account exists the operator signs up instead.
  const toDoor = !!state && !state.user && state.has_accounts && cameToDoor && path === '/'
  useEffect(() => {
    if (toDoor) {
      window.history.replaceState(null, '', WELCOME_PATH)
      setPath(WELCOME_PATH)
    }
  }, [toDoor])
  // Remember this browser, so its next signed-out visit skips the door (UI-5).
  useEffect(() => {
    if (user) rememberSignedInHere()
  }, [user])
  // Signed in from /sign-in: the app itself lives at /.
  useEffect(() => {
    if (user && path === SIGN_IN_PATH) {
      window.history.replaceState(null, '', `/${window.location.hash}`)
      setPath('/')
    }
  }, [user, path])
  const console_ = !!user && user.is_admin && inConsole(path)
  // Anyone but the admin who opens /admin is sent to Jobs; the page does not exist for them.
  useEffect(() => {
    if (user && !user.is_admin && inConsole(path)) {
      window.history.replaceState(null, '', '/')
      setPath('/')
    }
  }, [user, path])
  // The job-seeking app runs in member mode: arriving here in admin mode switches back first,
  // so nothing a member does ever runs as the admin of the service.
  const leavingAdmin = !!user && user.terms_accepted && !console_ && user.mode === 'admin'
  useEffect(() => {
    if (leavingAdmin) void auth.setMode('member').then(setUser, () => undefined)
  }, [leavingAdmin, setUser])
  const switchToAdmin = useCallback(() => {
    auth.setMode('admin').then(
      (u) => {
        setUser(u)
        goTo(`${ADMIN_PATH}#users`)
      },
      () => undefined,
    )
  }, [setUser, goTo])
  const backToJobs = useCallback(() => {
    auth.setMode('member').then(
      (u) => {
        setUser(u)
        goTo('/#jobs')
      },
      () => undefined,
    )
  }, [setUser, goTo])
  const signOut = useCallback(async (everywhere = false) => {
    await (everywhere ? auth.signOutEverywhere() : auth.signOut()).catch(() => undefined)
    setState((s) => (s ? { ...s, user: null, two_step_pending: false } : s))
  }, [])

  if (failed) {
    return (
      <main className="auth">
        <div className="auth-card">
          <h1>JAP is not answering</h1>
          <p className="muted">{failed}</p>
          <button type="button" className="btn-primary auth-submit" onClick={load}>
            Try again
          </button>
        </div>
      </main>
    )
  }
  if (!state) return null
  if (path === WELCOME_PATH)
    return <LandingPage signedIn={!!state.user} onSignIn={() => goTo(state.user ? '/' : SIGN_IN_PATH)} />
  // Before the first account exists there is no one to invite anyone: the operator signs up.
  if (toDoor) return null // a moment, while the address becomes /welcome
  if (!state.user) return <SignInPage state={state} onSignedIn={setUser} />
  if (!state.user.terms_accepted)
    return <TermsGate user={state.user} version={state.terms_version} onAccepted={setUser} onSignOut={() => void signOut()} />
  const ctx = { user: state.user, setUser, signOut, google: state.google }
  if (console_) {
    return (
      <AuthCtx.Provider value={ctx}>
        <Suspense fallback={null}>
          <AdminConsole onSwitchToAdmin={switchToAdmin} onBackToJobs={backToJobs} />
        </Suspense>
      </AuthCtx.Provider>
    )
  }
  if (leavingAdmin) return null // a moment, while the switch back to member mode lands
  return (
    <AuthCtx.Provider value={ctx}>
      <AppProvider>
        <Shell onSwitchToAdmin={switchToAdmin} />
      </AppProvider>
    </AuthCtx.Provider>
  )
}
