/**
 * The admin's Users page (AUTH-12, Aditya on 8 Dec 2026): every account and the invite list on
 * a screen of their own, instead of a card at the bottom of Settings. Two tabs:
 *
 * - Users: one row per account with its state, dates, plan and limits, whose money its AI runs
 *   on and whether it may use Automatic mode; search, filters, sorting, a CSV of what is shown,
 *   and the row's actions (limits and AI credit, Automatic, turn off or on, delete).
 * - Invites: the sign-up switch and the invite list (launch decision D4), with the date each
 *   address was added and a sign-up link to send the person. Send reminder emails one invite
 *   now, and a switch (off until the admin turns it on) has JAP remind unused invites by itself
 *   and let them lapse a few days later (AUTH-15).
 *
 * Only the admin sees this screen (nav.ts, ADMIN_VIEWS), and every call behind it is Not Found
 * to anyone else (api/admin.py, AdminUser). Nothing a user wrote is on it.
 */
import { useEffect, useMemo, useState } from 'react'

import { admin, type Account, type AccountLimits, type Accounts, type InviteExpiry } from '../api/client'
import { useApp } from '../appContext'
import { useAuth } from '../authContext'
import { errorText, money, plural, when } from '../format'

type Tab = 'users' | 'invites'
type Filter = 'all' | 'active' | 'unverified' | 'off' | 'idle' | 'never' | 'no_ai' | 'automatic'
type SortKey = 'email' | 'state' | 'joined' | 'last' | 'plan' | 'ai' | 'mode'

const DAY = 24 * 60 * 60 * 1000
const STATE: Record<Account['state'], string> = {
  active: 'Active',
  unverified: 'Email not confirmed',
  off: 'Turned off',
}
const STATE_CLASS: Record<Account['state'], string> = {
  active: 's-sent',
  unverified: 's-you',
  off: 's-fail',
}
const FILTERS: Record<Filter, string> = {
  all: 'Everyone',
  active: 'Active',
  unverified: 'Email not confirmed',
  off: 'Turned off',
  idle: 'Not signed in for 7 days',
  never: 'Never signed in',
  no_ai: 'No AI yet',
  automatic: 'May use Automatic',
}

/** What each tab tells and what it is for, shown at the top of it (Aditya, 8 Dec 2026). */
const TAB_INTROS: Record<Tab, string> = {
  users: 'Every account on this JAP: its state, plan and limits, and whose money its AI runs on. Use it to set limits, allow Automatic mode, or turn an account off.',
  invites: 'Who may sign up while sign-up is paused. Use it to let a named person in, and copy the sign-up link to send them.',
}
const tabOf = (hash: string): Tab => (new URLSearchParams(hash.split('?')[1] ?? '').get('tab') === 'invites' ? 'invites' : 'users')
const daysAgo = (iso: string | null) => (iso ? Math.floor((Date.now() - new Date(iso).getTime()) / DAY) : null)
const date = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })

/** Whose money an account's AI runs on (launch decision D1), short enough for a cell. */
function aiCell(a: Account): string {
  if (a.ai_source === 'own_key') return 'Own key'
  if (a.ai_source === 'none') return 'None'
  return `Credit ${money(a.spend.month_usd)} / ${money(a.spend.cap_usd)}`
}
const companies = (a: Account) => (a.plan.boards === null ? 'any' : String(a.plan.boards))
const planCell = (a: Account) => (a.is_admin ? 'Admin' : a.plan.custom ? `${a.plan.name}, your limits` : a.plan.name)
const modeCell = (a: Account) => (a.may_automatic ? 'Automatic allowed' : 'Review only')

function matches(a: Account, filter: Filter): boolean {
  const idle = a.last_sign_in_at === null || (daysAgo(a.last_sign_in_at) ?? 0) >= 7
  switch (filter) {
    case 'active':
    case 'unverified':
    case 'off':
      return a.state === filter
    case 'idle':
      return idle
    case 'never':
      return a.last_sign_in_at === null
    case 'no_ai':
      return a.ai_source === 'none'
    case 'automatic':
      return a.may_automatic
    default:
      return true
  }
}

function sortValue(a: Account, key: SortKey): string | number {
  switch (key) {
    case 'email':
      return a.email.toLowerCase()
    case 'state':
      return STATE[a.state]
    case 'joined':
      return new Date(a.joined_at).getTime()
    case 'last':
      return a.last_sign_in_at ? new Date(a.last_sign_in_at).getTime() : 0
    case 'plan':
      return planCell(a)
    case 'ai':
      return a.ai_source === 'jap' ? `jap ${a.spend.cap_usd.toFixed(2).padStart(8, '0')}` : a.ai_source
    case 'mode':
      return modeCell(a)
  }
}

/** The rows shown, as a CSV the admin can keep. Addresses and dates only: nothing a user wrote. */
function csv(rows: Account[]): string {
  const cell = (v: string | number | null) => {
    const s = v === null ? '' : String(v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  const head = ['email', 'admin', 'status', 'joined', 'last_sign_in', 'plan', 'limits_custom', 'companies', 'applications_per_day', 'ai', 'ai_used_usd', 'ai_credit_usd', 'mode']
  const lines = rows.map((a) =>
    [
      a.email,
      a.is_admin ? 'yes' : 'no',
      STATE[a.state],
      a.joined_at,
      a.last_sign_in_at,
      a.plan.name,
      a.plan.custom ? 'yes' : 'no',
      companies(a),
      a.plan.applications_per_day,
      a.ai_source,
      a.spend.month_usd.toFixed(2),
      a.spend.cap_usd.toFixed(2),
      modeCell(a),
    ]
      .map(cell)
      .join(','),
  )
  return [head.join(','), ...lines].join('\n') + '\n'
}

/** One account's limits, for the admin to change (S12). An empty box means the plan's number;
 * AI credit is money on JAP's key, the only way an account without its own key gets AI (D1). */
function LimitsForm({ account, save, close }: { account: Account; save: (l: AccountLimits) => Promise<boolean>; close: () => void }) {
  const p = account.plan
  const [ai, setAi] = useState(p.custom ? String(p.ai_usd) : '')
  const [boards, setBoards] = useState(p.custom && p.boards !== null ? String(p.boards) : '')
  const [sends, setSends] = useState(p.custom ? String(p.applications_per_day) : '')
  const num = (v: string) => (v.trim() === '' ? null : Number(v))
  const box = (label: string, value: string, set: (v: string) => void, max: number, step: number) => (
    <label className="inline">
      {label}
      <input type="number" min={0} max={max} step={step} style={{ width: 80 }} value={value} placeholder="plan" onChange={(e) => set(e.target.value)} />
    </label>
  )
  return (
    <form
      className="limits"
      onSubmit={(e) => {
        e.preventDefault()
        void save({
          ai_usd: num(ai),
          boards: num(boards),
          applications_per_day: num(sends),
        }).then((ok) => ok && close())
      }}
    >
      {box('Companies', boards, setBoards, 10000, 1)}
      {box('Applications a day', sends, setSends, 100, 1)}
      {box('AI credit a month ($)', ai, setAi, 1000, 0.5)}
      <button type="submit" className="btn-primary">
        Save
      </button>
      <button type="button" className="btn-link" onClick={close}>
        Cancel
      </button>
      <span className="muted small">Leave a box empty for the plan's own number. AI credit is your money, on JAP's key: the plans include none.</span>
    </form>
  )
}

function UsersTab({ data, act, reload }: { data: Accounts; act: (fn: () => Promise<Accounts>, done: string) => Promise<boolean>; reload: () => void }) {
  const { toast } = useApp()
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [sort, setSort] = useState<{ key: SortKey; up: boolean }>({
    key: 'joined',
    up: false,
  })
  const [open, setOpen] = useState<{
    id: string
    what: 'limits' | 'delete'
  } | null>(null)

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase()
    const found = data.accounts.filter((a) => matches(a, filter) && (!q || a.email.toLowerCase().includes(q)))
    return [...found].sort((x, y) => {
      const a = sortValue(x, sort.key)
      const b = sortValue(y, sort.key)
      const order = a < b ? -1 : a > b ? 1 : 0
      return sort.up ? order : -order
    })
  }, [data.accounts, query, filter, sort])

  const head = (key: SortKey, label: string) => (
    <th aria-sort={sort.key === key ? (sort.up ? 'ascending' : 'descending') : undefined}>
      <button type="button" onClick={() => setSort({ key, up: sort.key === key ? !sort.up : key === 'email' })}>
        {label} <span className="arrow">{sort.key === key && sort.up ? '▲' : '▼'}</span>
      </button>
    </th>
  )
  const remove = async (a: Account) => {
    try {
      await admin.deleteAccount(a.id)
      setOpen(null)
      toast(`${a.email} is deleted, with everything private about it.`)
      reload()
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
  }
  const download = `data:text/csv;charset=utf-8,${encodeURIComponent(csv(rows))}`

  return (
    <>
      <div className="inline spread">
        <span className="inline">
          <input type="search" placeholder="Search by email" value={query} onChange={(e) => setQuery(e.target.value)} style={{ width: 240 }} aria-label="Search by email" />
          <select value={filter} onChange={(e) => setFilter(e.target.value as Filter)} style={{ width: 'auto' }} aria-label="Show">
            {Object.entries(FILTERS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
          <span className="muted small">{plural(rows.length, 'account')}</span>
        </span>
        <a className="btn" href={download} download={`jap-users-${new Date().toISOString().slice(0, 10)}.csv`}>
          Download CSV
        </a>
      </div>
      <div className="table-scroll admin-table" data-no-trace>
        <table className="users">
          <thead>
            <tr>
              {head('email', 'Account')}
              {head('state', 'Status')}
              {head('joined', 'Joined')}
              {head('last', 'Last sign-in')}
              {head('plan', 'Plan')}
              <th>
                <span className="th" title="Companies followed, applications a day">
                  Limits
                </span>
              </th>
              {head('ai', 'AI')}
              {head('mode', 'Mode')}
              <th>
                <span className="th">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={9} className="muted">
                  No account matches.
                </td>
              </tr>
            )}
            {rows.map((a) => {
              const shown = open?.id === a.id ? open.what : null
              return [
                <tr key={a.id}>
                  <td title={a.email}>
                    <b>{a.email}</b>
                    {a.is_admin && <span className="muted"> · admin</span>}
                  </td>
                  <td>
                    <span className={`pill ${STATE_CLASS[a.state]}`}>{STATE[a.state]}</span>
                  </td>
                  <td title={when(a.joined_at)}>{date(a.joined_at)}</td>
                  <td title={a.last_sign_in_at ? when(a.last_sign_in_at) : undefined}>{a.last_sign_in_at ? when(a.last_sign_in_at) : <span className="muted">Never</span>}</td>
                  <td className="wrap">{planCell(a)}</td>
                  <td title="Companies followed, applications a day">
                    {companies(a)} co · {a.plan.applications_per_day}/day
                  </td>
                  <td className={a.ai_source === 'none' ? 'muted' : undefined}>{aiCell(a)}</td>
                  <td className="wrap">{modeCell(a)}</td>
                  <td className="actions">
                    <div className="row-actions">
                      <button type="button" className="btn-link" onClick={() => setOpen(shown === 'limits' ? null : { id: a.id, what: 'limits' })}>
                        Limits
                      </button>
                      {!a.is_admin && (
                        <>
                          <button
                            type="button"
                            className="btn-link"
                            title="Automatic mode sends applications without the person seeing them first."
                            onClick={() =>
                              void act(() => admin.setAutomatic(a.id, !a.may_automatic), a.may_automatic ? `${a.email} is back on Review mode.` : `${a.email} may now use Automatic mode.`)
                            }
                          >
                            {a.may_automatic ? 'Stop auto' : 'Allow auto'}
                          </button>
                          {a.state === 'off' ? (
                            <button type="button" className="btn-link" onClick={() => void act(() => admin.turnOn(a.id), `${a.email} is on again.`)}>
                              Turn on
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="btn-link"
                              title="Signs the account out everywhere and stops its searches and applications. Its data is kept."
                              onClick={() => void act(() => admin.turnOff(a.id), `${a.email} is turned off and signed out.`)}
                            >
                              Turn off
                            </button>
                          )}
                          <button type="button" className="btn-link btn-danger" onClick={() => setOpen(shown === 'delete' ? null : { id: a.id, what: 'delete' })}>
                            Delete
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>,
                shown && (
                  <tr key={`${a.id}-open`} className="row-open">
                    <td colSpan={9}>
                      {shown === 'limits' ? (
                        <LimitsForm account={a} close={() => setOpen(null)} save={(l) => act(() => admin.setLimits(a.id, l), `Limits saved for ${a.email}.`)} />
                      ) : (
                        <div className="inline">
                          <span>
                            Delete <b>{a.email}</b> and everything private about it, at once and for good? Turning it off keeps the data instead.
                          </span>
                          <button type="button" className="btn-danger" onClick={() => void remove(a)}>
                            Delete for good
                          </button>
                          <button type="button" className="btn-link" onClick={() => setOpen(null)}>
                            Cancel
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ),
              ]
            })}
          </tbody>
        </table>
      </div>
    </>
  )
}

/** AUTH-15: the remind-and-lapse switch, off until the admin turns it on. The numbers save
 *  when the box loses focus; the switch saves at once. */
function ExpirySwitch({ data, act }: { data: Accounts; act: (fn: () => Promise<Accounts>, done: string) => Promise<boolean> }) {
  const rule = data.invite_expiry
  const [warn, setWarn] = useState(String(rule.warn_days))
  const [revoke, setRevoke] = useState(String(rule.revoke_days))
  useEffect(() => {
    setWarn(String(rule.warn_days))
    setRevoke(String(rule.revoke_days))
  }, [rule.warn_days, rule.revoke_days])
  const days = (text: string, fallback: number) => {
    const n = Math.round(Number(text))
    return Number.isFinite(n) && n >= 1 && n <= 90 ? n : fallback
  }
  const save = (next: InviteExpiry, done: string) => void act(() => admin.setInviteExpiry(next), done)
  const numbers = () => {
    const next = { ...rule, warn_days: days(warn, rule.warn_days), revoke_days: days(revoke, rule.revoke_days) }
    if (next.warn_days !== rule.warn_days || next.revoke_days !== rule.revoke_days) save(next, 'Saved.')
    else {
      setWarn(String(rule.warn_days))
      setRevoke(String(rule.revoke_days))
    }
  }
  return (
    <div>
      <label className="inline">
        <input
          type="checkbox"
          checked={rule.on}
          onChange={(e) =>
            save(
              { ...rule, on: e.target.checked },
              e.target.checked ? 'Unused invites will be reminded and then lapse by themselves.' : 'Invites wait until used or revoked. Nothing is sent by itself.',
            )
          }
        />
        Remind and lapse unused invites by themselves
      </label>
      <p className="help">
        Email one reminder to an invite unused after{' '}
        <input type="number" min={1} max={90} value={warn} onChange={(e) => setWarn(e.target.value)} onBlur={numbers} style={{ width: 56 }} aria-label="Days before the reminder" /> days,
        and take it off the list{' '}
        <input type="number" min={1} max={90} value={revoke} onChange={(e) => setRevoke(e.target.value)} onBlur={numbers} style={{ width: 56 }} aria-label="Days from reminder to lapse" /> days
        after a reminder. {rule.on ? (data.sign_up_paused ? 'On.' : 'On, but it waits while sign-up is open.') : 'Off: nothing is sent or removed unless you do it.'}
      </p>
    </div>
  )
}

function InvitesTab({ data, act }: { data: Accounts; act: (fn: () => Promise<Accounts>, done: string) => Promise<boolean> }) {
  const { toast } = useApp()
  const [email, setEmail] = useState('')
  const link = (address: string) => `${window.location.origin}/?invite=${encodeURIComponent(address)}`
  const copy = (address: string) =>
    navigator.clipboard?.writeText(link(address)).then(
      () => toast(`Sign-up link for ${address} copied. Send it to them yourself: JAP emails them nothing unless you send a reminder.`),
      () =>
        toast({
          text: 'Could not copy. Select the link and copy it by hand.',
          bad: true,
        }),
    )
  return (
    <>
      <label className="inline">
        <input
          type="checkbox"
          checked={!data.sign_up_paused}
          onChange={(e) => void act(() => admin.pauseSignUp(!e.target.checked), e.target.checked ? 'Anyone can create an account again.' : 'New accounts are paused. Existing ones carry on.')}
        />
        Anyone can create an account
      </label>
      <p className="help">
        {data.sign_up_paused
          ? 'Sign-up is paused, so only the addresses below can create an account, by password or with Google on that address. Each leaves this list once its account is made, and shows on Users.'
          : 'Sign-up is open, so anyone can create an account; this list matters once you pause it.'}
      </p>
      <ExpirySwitch data={data} act={act} />
      <form
        className="inline"
        onSubmit={(e) => {
          e.preventDefault()
          const address = email.trim()
          if (address) void act(() => admin.invite(address), `${address} may sign up now. Copy their link and send it to them.`).then((ok) => ok && setEmail(''))
        }}
      >
        <input type="email" placeholder="name@example.com" value={email} onChange={(e) => setEmail(e.target.value)} style={{ width: 280 }} aria-label="Address to invite" />
        <button type="submit" className="btn-primary">
          Invite
        </button>
      </form>
      <div className="table-scroll admin-table" data-no-trace>
        <table className="users">
          <thead>
            <tr>
              <th>
                <span className="th">Address</span>
              </th>
              <th>
                <span className="th">Status</span>
              </th>
              <th>
                <span className="th">Invited</span>
              </th>
              <th>
                <span className="th">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {data.invite_list.length === 0 && (
              <tr>
                <td colSpan={4} className="muted">
                  Nobody is waiting on an invite.
                </td>
              </tr>
            )}
            {data.invite_list.map((i) => {
              const waited = daysAgo(i.added_at)
              return (
                <tr key={i.email}>
                  <td className="mono">{i.email}</td>
                  <td>
                    {i.warned_at && i.lapses_at ? (
                      <span className="pill s-fail" title={`Reminder emailed ${date(i.warned_at)}`}>
                        Reminded, lapses {date(i.lapses_at)}
                      </span>
                    ) : i.warned_at ? (
                      <span className="pill s-you">Reminded {date(i.warned_at)}</span>
                    ) : (
                      <span className="pill s-you">Not signed up yet</span>
                    )}
                  </td>
                  <td>{i.added_at ? `${date(i.added_at)}${waited ? `, ${plural(waited, 'day')} ago` : ', today'}` : <span className="muted">Before dates were kept</span>}</td>
                  <td className="actions">
                    <div className="row-actions">
                      <button type="button" className="btn-link" onClick={() => void copy(i.email)}>
                        Copy sign-up link
                      </button>
                      <button type="button" className="btn-link" onClick={() => void act(() => admin.remind(i.email), `Reminder emailed to ${i.email}.`)}>
                        Send reminder
                      </button>
                      <button type="button" className="btn-link btn-danger" onClick={() => void act(() => admin.uninvite(i.email), `${i.email} is off the invite list.`)}>
                        Revoke
                      </button>
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </>
  )
}

export default function AdminPage() {
  const { toast } = useApp()
  const { user } = useAuth()
  const [tab, setTab] = useState<Tab>(() => tabOf(window.location.hash))
  const [data, setData] = useState<Accounts | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [round, setRound] = useState(0)
  useEffect(() => {
    const stop = new AbortController()
    admin.accounts(stop.signal).then(setData, (err) => {
      if (!stop.signal.aborted) setFailed(errorText(err))
    })
    return () => stop.abort()
  }, [round])
  useEffect(() => {
    const onHash = () => setTab(tabOf(window.location.hash))
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  const act = async (fn: () => Promise<Accounts>, done: string) => {
    try {
      setData(await fn())
      toast(done)
      return true
    } catch (err) {
      toast({ text: errorText(err), bad: true })
      return false
    }
  }
  const counts = useMemo(() => {
    const people = data?.accounts.filter((a) => a.id !== user.id) ?? []
    return {
      all: people.length,
      week: people.filter((a) => a.last_sign_in_at && (daysAgo(a.last_sign_in_at) ?? 99) < 7).length,
      off: people.filter((a) => a.state === 'off').length,
      noAi: people.filter((a) => a.ai_source === 'none').length,
    }
  }, [data, user.id])

  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1>Users</h1>
          <p>Everyone with an account on this JAP, and who may sign up next. Only you see this page.</p>
        </div>
      </div>
      {failed && (
        <p className="error-text" role="alert">
          {failed}
        </p>
      )}
      {!data && !failed && <p className="muted">Loading…</p>}
      {data && (
        <>
          <div className="tiles">
            <div className="tile">
              <span className="help">Accounts, not counting you</span>
              <b>{counts.all}</b>
            </div>
            <div className="tile">
              <span className="help">Signed in this week</span>
              <b>{counts.week}</b>
            </div>
            <div className="tile">
              <span className="help">Invites waiting</span>
              <b>{data.invite_list.length}</b>
            </div>
            <div className="tile">
              <span className="help">No AI yet</span>
              <b>{counts.noAi}</b>
            </div>
            <div className="tile">
              <span className="help">Turned off</span>
              <b>{counts.off}</b>
            </div>
            <div className="tile">
              <span className="help">AI this month, all accounts</span>
              <b className="mono">{money(data.spend_total.month_usd)}</b>
              <span className="help">
                of {money(data.spend_total.cap_usd)}; job reading {money(data.spend_shared.month_usd)}
              </span>
            </div>
          </div>
          <div className="tabs" role="tablist">
            {(['users', 'invites'] as Tab[]).map((t) => (
              <a key={t} role="tab" href={t === 'users' ? '#users' : '#users?tab=invites'} aria-selected={tab === t} className={tab === t ? 'tab on' : 'tab'}>
                {t === 'users' ? `Users (${data.accounts.length})` : `Invites (${data.invite_list.length})`}
              </a>
            ))}
          </div>
          <p className="tab-intro" role="note">
            {TAB_INTROS[tab]}
          </p>
          {tab === 'users' ? <UsersTab data={data} act={act} reload={() => setRound((r) => r + 1)} /> : <InvitesTab data={data} act={act} />}
        </>
      )}
    </section>
  )
}
