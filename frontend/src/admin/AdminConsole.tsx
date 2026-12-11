/**
 * The admin console (AUTH-14): JAP for the person who runs it, apart from JAP for looking for
 * jobs. It lives at /admin, in its own chunk that a member's browser never downloads, with its
 * own sidebar and look, and it runs only in admin mode: the admin presses Switch to admin in
 * the job-seeking app (one press, no code: Aditya's choice, 11 Dec 2026) and Back to job
 * seeking here. Admin mode lapses after JAP_ADMIN_IDLE_MINUTES idle; the next call says so
 * and this page offers the switch again.
 *
 * It holds the pages that were the admin's in the job-seeking sidebar (Users and Invites,
 * AUTH-12; System, AUTH-13; Feedback, FB-4) and the Duplicates page, which took the
 * "Not the same job" button out of a job's drawer. None of them calls a job-seeking route:
 * those are Not Found in admin mode.
 */
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'

import { api, type Health, type Ops } from '../api/client'
import { Ctx, needsAttention, useApp, type Store, type Toast } from '../appContext'
import { useAuth } from '../authContext'
import AdminPage from '../pages/AdminPage'
import FeedbackPage from '../pages/FeedbackPage'
import SystemPage from '../pages/SystemPage'
import { ToastBox } from '../store'
import DuplicatesPage from './DuplicatesPage'

type Item = 'users' | 'invites' | 'system' | 'ai' | 'duplicates' | 'feedback'

const ITEMS: { key: Item; label: string; href: string; icon: string }[] = [
  { key: 'users', label: 'Users', href: '#users', icon: 'M9 4a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7zM2 20c.8-3.5 3.4-5.5 7-5.5s6.2 2 7 5.5M16 4.5a3 3 0 0 1 0 6M18 14.5c2 .6 3.4 2.6 4 5.5' },
  { key: 'invites', label: 'Invites', href: '#users?tab=invites', icon: 'M3 6h18v12H3zM3 7l9 6 9-6' },
  { key: 'system', label: 'System', href: '#system', icon: 'M3 4h18v12H3zM8 20h8M12 16v4M6 10h3l2-3 2 6 2-3h3' },
  { key: 'ai', label: 'AI rules', href: '#system?tab=ai', icon: 'M12 3v3M12 18v3M3 12h3M18 12h3M7 7h10v10H7zM10 10h4v4h-4z' },
  { key: 'duplicates', label: 'Duplicates', href: '#duplicates', icon: 'M8 8h11v11H8zM5 16V5h11' },
  { key: 'feedback', label: 'Feedback', href: '#feedback', icon: 'M4 4h16v12H8l-4 4zM8 9h8M8 12h5' },
]

/** Which sidebar item the address points at: the page, then the tab inside it. */
function itemOf(hash: string): Item {
  const [page, query] = hash.replace(/^#/, '').split('?')
  const tab = new URLSearchParams(query ?? '').get('tab')
  if (page === 'users') return tab === 'invites' ? 'invites' : 'users'
  if (page === 'system') return tab === 'ai' ? 'ai' : 'system'
  if (page === 'duplicates' || page === 'feedback') return page
  return 'users'
}

/**
 * What the admin pages read from the app's store: health, the System card's data, a toast.
 * Nothing about a person's own job search is loaded here.
 */
function ConsoleProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [ops, setOps] = useState<Ops | null>(null)
  const [tick, setTick] = useState(0)
  const [current, setToast] = useState<Toast | null>(null)
  const timer = useRef<number | undefined>(undefined)
  const check = useCallback(async () => {
    try {
      setHealth(await api.health())
      setHealthError(null)
    } catch (err) {
      setHealth(null)
      setHealthError(err instanceof Error ? err.message : String(err))
    }
    api.ops().then(setOps, () => setOps(null))
  }, [])
  useEffect(() => {
    void check()
    const t = setInterval(() => void check(), 10000)
    return () => clearInterval(t)
  }, [check])
  const toast = useCallback((t: Toast | string) => {
    setToast(typeof t === 'string' ? { text: t } : t)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setToast(null), 6000)
  }, [])
  const refresh = useCallback(async () => setTick((n) => n + 1), [])
  const store: Store = {
    profile: null,
    setProfile: () => undefined,
    summary: null,
    runs: undefined,
    health,
    healthError,
    ops,
    resume: null,
    setResume: () => undefined,
    tick,
    refresh,
    toast,
  }
  return (
    <Ctx.Provider value={store}>
      {children}
      <ToastBox current={current} clear={() => setToast(null)} />
    </Ctx.Provider>
  )
}

/** Admin mode is off (never switched on here, lapsed, or switched back in another tab). */
function SwitchPrompt({ onSwitchToAdmin, onBackToJobs }: { onSwitchToAdmin: () => void; onBackToJobs: () => void }) {
  return (
    <main className="auth">
      <div className="auth-card">
        <h1>Admin console</h1>
        <p className="muted">
          Admin mode is off in this browser. It ends by itself when the console is left idle, or when you go back to looking for jobs.
        </p>
        <button type="button" className="btn-primary auth-submit" onClick={onSwitchToAdmin}>
          Switch to admin
        </button>
        <button type="button" className="btn-link" onClick={onBackToJobs}>
          Back to job seeking
        </button>
      </div>
    </main>
  )
}

function Console({ onBackToJobs }: { onBackToJobs: () => void }) {
  const { user, signOut } = useAuth()
  const [item, setItem] = useState<Item>(() => itemOf(window.location.hash))
  useEffect(() => {
    const onHash = () => {
      setItem(itemOf(window.location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  const label = ITEMS.find((i) => i.key === item)?.label ?? 'Admin'
  useEffect(() => {
    document.title = `${label} · JAP Admin`
    return () => {
      document.title = 'JAP'
    }
  }, [label])
  return (
    <ConsoleProvider>
      <ConsoleBody item={item} onBackToJobs={onBackToJobs} email={user.email} onSignOut={() => void signOut()} />
    </ConsoleProvider>
  )
}

function ConsoleBody({ item, onBackToJobs, email, onSignOut }: { item: Item; onBackToJobs: () => void; email: string; onSignOut: () => void }) {
  return (
    <div className="app">
      <aside className="side side-admin">
        <div className="logo">
          <span className="logo-mark">JAP</span>
          <span className="logo-name">JAP Admin</span>
        </div>
        <nav aria-label="Admin sections">
          {ITEMS.map((i) => (
            <a key={i.key} href={i.href} aria-current={item === i.key ? 'page' : undefined}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d={i.icon} />
              </svg>
              {i.label}
              {i.key === 'system' && <SystemDot />}
            </a>
          ))}
        </nav>
        <div className="side-foot">
          <span className="side-user">
            <span title={email}>{email}</span>
            <button type="button" className="btn-link side-signout" onClick={onSignOut}>
              Sign out
            </button>
          </span>
        </div>
      </aside>
      <div className="work work-admin">
        <div className="mode-bar" role="note">
          <span>
            <b>Admin mode.</b> You are running JAP for everyone. Nothing here looks for jobs or applies.
          </span>
          <button type="button" className="btn-sm" onClick={onBackToJobs}>
            Back to job seeking
          </button>
        </div>
        {(item === 'users' || item === 'invites') && <AdminPage />}
        {(item === 'system' || item === 'ai') && <SystemPage />}
        {item === 'duplicates' && <DuplicatesPage />}
        {item === 'feedback' && <FeedbackPage />}
      </div>
    </div>
  )
}

/** Something on the System page needs the admin: a service down, no backup today, a failed form check. */
function SystemDot() {
  const { health, healthError, ops } = useApp()
  return needsAttention(health, healthError, ops) ? <span className="alert-dot" title="Something on the System page needs attention" /> : null
}

export default function AdminConsole({ onSwitchToAdmin, onBackToJobs }: { onSwitchToAdmin: () => void; onBackToJobs: () => void }) {
  const { user } = useAuth()
  if (user.mode !== 'admin') return <SwitchPrompt onSwitchToAdmin={onSwitchToAdmin} onBackToJobs={onBackToJobs} />
  return <Console onBackToJobs={onBackToJobs} />
}
