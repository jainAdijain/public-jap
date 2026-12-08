/**
 * The admin's System page (AUTH-13, Aditya on 8 Dec 2026): how JAP is running for everyone,
 * on a screen of its own instead of four cards at the bottom of Settings, so Settings is only
 * an account's own settings. Four tabs, each with a line saying what it tells and what it is
 * for:
 *
 * - Status: whether each part is up right now (app server, database, job search, local AI),
 *   the last backup and the weekly form check (PRD O Part B, Hardening).
 * - Health: problems building up over the last day or week (PRD O5): the Daily search, stuck
 *   searches, errors, slow pages, disk, the personal-data guard and the alerts sent.
 * - AI providers: the allow and block rules for the keys people bring (BILL-9).
 * - Capacity: how long applying takes and what each site did with it (IDEA-15, IDEA-17).
 *
 * Nothing here is new data: every card reads the same admin-only calls it read in Settings
 * (/api/ops, /api/ops/status, /api/ops/capacity, /api/admin/ai-rules), which are Not Found to
 * anyone else (main.py, admin_user). Only the admin sees the screen (nav.ts, ADMIN_VIEWS).
 */
import { useEffect, useState, type ReactNode } from 'react'

import { admin, api, type Account, type AiRuleIn, type AiRules, type Capacity, type Run, type Status } from '../api/client'
import { useApp } from '../appContext'
import { ATS_LIST, atsLabel, errorText, STARTED_BY, when } from '../format'

const size = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : bytes < 1024 ** 3 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${(bytes / 1024 ** 3).toFixed(1)} GB`

type Tab = 'status' | 'health' | 'ai' | 'capacity'
const TABS: Tab[] = ['status', 'health', 'ai', 'capacity']
const TAB_LABELS: Record<Tab, string> = { status: 'Status', health: 'Health', ai: 'AI providers', capacity: 'Capacity' }
/** What each tab tells and what it is for, shown at the top of it (Aditya, 8 Dec 2026). */
const TAB_INTROS: Record<Tab, string> = {
  status: 'Is each part of JAP up right now? Checks the app server, database, job search, AI and backups. Use it to spot an outage quickly.',
  health: 'Problems building up over time: stuck searches, recent errors, slow pages and disk space. Use it to catch issues before users notice.',
  ai: 'Which AI providers users are allowed to use. Use it to control cost and quality across all accounts.',
  capacity: 'How long applying takes and how each job site responds, over the last 30 days. Use it to plan server size and to spot sites that block JAP.',
}
const tabOf = (hash: string): Tab => {
  const t = new URLSearchParams(hash.split('?')[1] ?? '').get('tab') as Tab | null
  return t && TABS.includes(t) ? t : 'status'
}

function SystemStatus() {
  const { health, healthError, ops, toast } = useApp()
  const [shot, setShot] = useState<string | null>(null)
  const start = async (what: 'backup' | 'forms') => {
    try {
      await (what === 'backup' ? api.backupNow() : api.formCheckNow())
      toast(what === 'backup' ? 'Backing up. The file shows here in a few seconds.' : 'Checking one real form on each system. Nothing is submitted.')
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
  }
  const check = (k: string, name: string, okText: string, badText: string) => {
    const c = health?.checks[k]
    const ok = healthError ? false : c ? c.ok : null
    const detail = healthError ? (k === 'api' ? `Not answering: ${healthError}` : 'Unknown while the app server is down') : c ? (c.ok ? okText : `${badText}${c.detail ? ` (${c.detail})` : ''}`) : 'Checking…'
    return (
      <div key={k} className="hrow">
        <i className={ok === null ? '' : ok ? 'ok' : 'bad'} />
        <b>{name}</b>
        <span className="hd muted">{detail}</span>
      </div>
    )
  }
  const checks = ops ? new Map(ops.form_checks.map((c) => [c.ats, c])) : null
  const failed = ops?.form_checks.filter((c) => !c.ok) ?? []
  const lastCheck = ops?.form_checks.map((c) => c.checked_at).sort().pop()
  return (
    <div className="sec">
      <div className="sec-l">
        <h2>System status</h2>
        <p>Checked every few seconds.</p>
      </div>
      <div className="sec-r">
        <div className="health">
          {check('api', 'App server', 'Running', 'Not running')}
          {check('database', 'Database', 'Connected', 'Not connected')}
          {check('inngest', 'Job search', 'Ready', 'Not ready')}
          {check('ollama', 'Local AI', 'Running', 'Not running. Start Ollama.')}
          <div className="hrow">
          <i className={ops ? (ops.backup_today ? 'ok' : 'bad') : ''} />
          <b>Backup</b>
          <span className="hd muted">
            {!ops
              ? 'Checking…'
              : ops.last_backup
                ? `${ops.backup_today ? 'Today' : 'None today yet; last'}: ${ops.last_backup.file} (${size(ops.last_backup.bytes)}, ${when(ops.last_backup.at)}). ${ops.backups} kept for 14 days.`
                : 'No backup yet'}
          </span>
          <button type="button" onClick={() => void start('backup')}>
            Back up now
          </button>
          </div>
          <div className="hrow">
          <i className={!checks || checks.size === 0 ? '' : failed.length ? 'bad' : 'ok'} />
          <b>Form check</b>
          <span className="hd muted">
            {!checks || checks.size === 0
              ? 'Weekly, Mondays 07:00. Not run yet.'
              : ATS_LIST.map((a) => a.key)
                  .map((a) => {
                    const c = checks.get(a)
                    return c ? `${atsLabel(a)} ${c.ok ? `OK (${c.fields} fields)` : `failed: ${c.error ?? 'unknown'}`}` : `${atsLabel(a)} not checked`
                  })
                  .join(' · ') + (lastCheck ? `. Checked ${when(lastCheck)}.` : '')}
            {failed
              .filter((c) => c.has_screenshot)
              .map((c) => (
                <button key={c.id} type="button" className="btn-link" style={{ marginLeft: 8 }} onClick={() => setShot(shot === c.id ? null : c.id)}>
                  {shot === c.id ? 'Hide screenshot' : `${atsLabel(c.ats)} screenshot`}
                </button>
              ))}
          </span>
          <button type="button" onClick={() => void start('forms')}>
            Check now
          </button>
          </div>
        </div>
        {shot && <img className="shot" style={{ maxWidth: '100%' }} src={api.formCheckShotUrl(shot)} alt="The form page when the check failed" />}
      </div>
    </div>
  )
}

const ALERT_NAMES: Record<string, string> = {
  'daily-missed': 'Daily search did not start',
  'stuck-run': 'A search was stuck',
  errors: 'Many errors in an hour',
  'spend-80': '80% of the AI limit used',
  'spend-100': 'AI limit reached',
  disk: 'Disk nearly full',
}

/** Health (PRD O5): the Daily search, stuck searches, errors, slow pages, disk and alerts. */
function Health() {
  const { tick, toast } = useApp()
  const [status, setStatus] = useState<Status | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const load = () =>
      api.status().then(
        (s) => {
          setStatus(s)
          setFailed(null)
        },
        (err) => setFailed(errorText(err)),
      )
    load()
    const t = window.setInterval(load, 60000)
    return () => window.clearInterval(t)
  }, [tick])
  const checkNow = async () => {
    try {
      await api.healthCheckNow()
      toast('Checking now. Any alert that is due is emailed to you.')
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
  }
  const row = (ok: boolean | null, name: string, detail: string, extra?: ReactNode) => (
    <div className="hrow">
      <i className={ok === null ? '' : ok ? 'ok' : 'bad'} />
      <b>{name}</b>
      <span className="hd muted">{detail}</span>
      {extra ?? <span />}
    </div>
  )
  if (!status) {
    return (
      <div className="sec">
        <div className="sec-l">
          <h2>Health</h2>
        </div>
        <div className="sec-r">
          <p className={failed ? 'error-text' : 'muted'}>{failed ?? 'Checking…'}</p>
        </div>
      </div>
    )
  }
  const d = status.daily
  const last = d.last
  const daily = !d.on
    ? 'Off'
    : d.missed
      ? `Today's ${d.at} search has not started.`
      : last
        ? `Last ${when(last.started_at)}: ${last.status === 'failed' ? `failed (${last.error ?? 'no reason'})` : last.status}`
        : `Set for ${d.at}. Not run yet.`
  const disk = status.disk
  return (
    <div className="sec">
      <div className="sec-l">
        <h2>Health</h2>
        <p>Problems from the last 24 hours. JAP checks every hour and emails you once a day about anything below that needs you.</p>
      </div>
      <div className="sec-r">
        <div className="health">
          {row(!d.on ? null : !d.missed && last?.status !== 'failed', 'Daily search', daily)}
          {row(
            status.stuck_runs.length === 0,
            'Stuck searches',
            status.stuck_runs.length === 0
              ? 'None'
              : status.stuck_runs.map((r) => `${STARTED_BY[r.trigger as Run['trigger']] ?? r.trigger}, started ${when(r.started_at)}, still ${r.status}`).join('; '),
          )}
          {row(
            status.errors_24h === 0,
            'Errors',
            status.errors_24h === 0 ? 'None in the last 24 hours' : `${status.errors_24h} in the last 24 hours`,
            status.error_groups.length > 0 ? (
              <button type="button" className="btn-link" onClick={() => setOpen(!open)}>
                {open ? 'Hide' : 'Show'}
              </button>
            ) : undefined,
          )}
          {open && status.error_groups.length > 0 && (
            <div className="table-scroll">
              <table className="hist">
                <thead>
                  <tr>
                    <th>What</th>
                    <th>Times</th>
                    <th>Last</th>
                    <th>Latest message</th>
                  </tr>
                </thead>
                <tbody>
                  {status.error_groups.map((g) => (
                    <tr key={g.event}>
                      <td className="mono">{g.event}</td>
                      <td className="mono">{g.count}</td>
                      <td className="mono">{when(g.last_at)}</td>
                      <td title={g.request_id ? `Request ${g.request_id}` : undefined}>{g.last_message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {row(
            status.slow_routes.every((r) => r.avg_ms < 2000),
            'Slowest pages',
            status.slow_routes.length === 0
              ? 'No requests yet'
              : status.slow_routes
                  .slice(0, 3)
                  .map((r) => `${r.method} ${r.route.replace(/^\/api/, '')} ${r.avg_ms} ms on average (${r.count})`)
                  .join(' · '),
          )}
          {row(
            disk.used_pct <= 85,
            'Disk',
            disk.total_bytes
              ? `${disk.used_pct}% used, ${size(disk.free_bytes)} free. JAP's files: ${size(disk.data_bytes)}, of which backups ${size(disk.backups_bytes)}.`
              : 'Data folder not found',
          )}
          {row(
            status.guard_7d.every((g) => g.blocked === 0),
            'Personal-data guard',
            status.guard_7d.length === 0
              ? 'No AI calls in the last 7 days'
              : `Last 7 days: ${status.guard_7d.map((g) => `${g.label} ${g.passed} passed, ${g.blocked} stopped`).join(' · ')}. A stop means redaction missed something, and that request never left.`,
          )}
          {row(
            status.alerts.length === 0,
            'Alerts sent',
            status.alerts.length === 0
              ? 'None in the last 7 days'
              : status.alerts.map((a) => `${ALERT_NAMES[a.key.split(':')[0]] ?? a.detail ?? a.key} (${when(a.sent_at)})`).join('; '),
            <button type="button" onClick={() => void checkNow()}>
              Check now
            </button>,
          )}
        </div>
      </div>
    </div>
  )
}

/** How long applying takes, for the admin (IDEA-15). The per-application figure is the one
 * to plan with: a submit that is only waiting on the cap returns before opening a browser,
 * which drags that step's median down. */
function CapacityCard() {
  const [data, setData] = useState<Capacity | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  useEffect(() => {
    api.capacity().then(setData, (err) => setFailed(errorText(err)))
  }, [])
  const secs = (ms: number | null) => (ms === null ? '—' : `${(ms / 1000).toFixed(1)} s`)
  return (
    <div className="sec">
      <div className="sec-l">
        <h2>How long applying takes</h2>
        <p>Measured from the steps JAP already records, over the last {data?.days ?? 30} days. It is what decides how many applications can run side by side.</p>
      </div>
      <div className="sec-r">
        {failed && <p className="error-text">{failed}</p>}
        {data && data.applications === 0 && <p className="muted">No applications yet, so there is nothing to measure.</p>}
        {data && data.applications > 0 && (
          <>
            <div className="table-scroll">
              <table className="hist">
                <thead>
                  <tr>
                    <th>Step</th>
                    <th>Ran</th>
                    <th>Median</th>
                    <th>90th</th>
                    <th>Worst</th>
                  </tr>
                </thead>
                <tbody>
                  {data.steps.map((s) => (
                    <tr key={s.step}>
                      <td>{s.step}</td>
                      <td>{s.n}</td>
                      <td>{secs(s.median_ms)}</td>
                      <td>{secs(s.p90_ms)}</td>
                      <td>{secs(s.worst_ms)}</td>
                    </tr>
                  ))}
                  <tr>
                    <td>
                      <b>Per application</b>
                    </td>
                    <td>{data.applications}</td>
                    <td>{secs(data.median_ms)}</td>
                    <td>{secs(data.p90_ms)}</td>
                    <td>{secs(data.worst_ms)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <span className="muted small">One browser gets through about {data.per_browser_hour} applications an hour; capacity is that times the browsers running at once.</span>
          </>
        )}
        {data && data.sites.length > 0 && (
          <>
            <h3>What each site did with them</h3>
            <div className="table-scroll">
              <table className="hist">
                <thead>
                  <tr>
                    <th>Site</th>
                    <th>Sent</th>
                    <th>Confirmed</th>
                    <th>Refused</th>
                    <th>Asked for a code</th>
                  </tr>
                </thead>
                <tbody>
                  {data.sites.map((s) => (
                    <tr key={s.ats}>
                      <td>{atsLabel(s.ats)}</td>
                      <td>{s.submissions}</td>
                      <td>{s.confirmed}</td>
                      <td>{s.rejected}</td>
                      <td>{s.needs_code}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <span className="muted small">Refusals or code requests climbing on a site means it is reading JAP as a bot rather than as the people using it.</span>
          </>
        )}
      </div>
    </div>
  )
}

/** The admin's allow and block rules for AI providers and models (BILL-9): for one account or
 * everyone, with a note the account is shown when it is blocked. One account's rule wins over
 * everyone's; an allow offers a provider JAP_AI_PROVIDERS leaves off. */
function AiRulesCard() {
  const { toast } = useApp()
  const [data, setData] = useState<AiRules | null>(null)
  const [people, setPeople] = useState<Account[]>([])
  const [failed, setFailed] = useState<string | null>(null)
  const blank: AiRuleIn = { account_id: null, provider: 'openai', model: null, effect: 'block', note: '' }
  const [draft, setDraft] = useState<AiRuleIn>(blank)
  useEffect(() => {
    const stop = new AbortController()
    admin.aiRules(stop.signal).then(setData, (err) => {
      if (!stop.signal.aborted) setFailed(errorText(err))
    })
    admin.accounts(stop.signal).then((a) => setPeople(a.accounts), () => setPeople([]))
    return () => stop.abort()
  }, [])
  const act = async (fn: () => Promise<AiRules>, done: string) => {
    try {
      setData(await fn())
      toast(done)
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
  }
  const add = () =>
    act(async () => {
      const saved = await admin.setAiRule({ ...draft, model: draft.model?.trim() || null })
      setDraft(blank)
      return saved
    }, 'Rule saved. It applies from the next AI step.')
  return (
    <div className="sec">
      <div className="sec-l">
        <h2>AI providers</h2>
        <p>Allow or block a provider, or one of its models, for one account or for everyone. A blocked account sees your note, and its AI stops until it chooses another. Only keys people bring are affected; JAP&apos;s own key is not.</p>
      </div>
      <div className="sec-r">
        {failed && <span className="error-text small">{failed}</span>}
        {!data && !failed && <span className="muted">Loading…</span>}
        {data && (
          <>
            <span className="muted small">
              On for everyone now: {data.providers.filter((p) => p.on_here).map((p) => p.label).join(', ')} (JAP_AI_PROVIDERS).
            </span>
            <div className="health accounts">
              {data.rules.length === 0 && <span className="muted">No rules yet.</span>}
              {data.rules.map((r) => (
                <div key={r.id} className="hrow">
                  <i className={r.effect === 'allow' ? 'ok' : 'bad'} />
                  <b>
                    {r.effect === 'allow' ? 'Allow' : 'Block'} {r.model ? `${r.model} on ${r.provider_label}` : r.provider_label}
                  </b>
                  <span className="hd muted">
                    {r.email ?? 'Everyone'}
                    {r.note ? ` · “${r.note}”` : ''}
                  </span>
                  <button type="button" className="btn-link" onClick={() => void act(() => admin.removeAiRule(r.id), 'Rule removed.')}>
                    Remove
                  </button>
                </div>
              ))}
            </div>
            <div className="inline">
              <select value={draft.effect} onChange={(e) => setDraft({ ...draft, effect: e.target.value as AiRuleIn['effect'] })} aria-label="Allow or block">
                <option value="block">Block</option>
                <option value="allow">Allow</option>
              </select>
              <select value={draft.provider} onChange={(e) => setDraft({ ...draft, provider: e.target.value })} aria-label="Provider">
                {data.providers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
              <input placeholder="Model id (empty: the whole provider)" value={draft.model ?? ''} onChange={(e) => setDraft({ ...draft, model: e.target.value })} style={{ width: 240 }} aria-label="Model" />
              <select value={draft.account_id ?? ''} onChange={(e) => setDraft({ ...draft, account_id: e.target.value || null })} aria-label="For whom">
                <option value="">Everyone</option>
                {people.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.email}
                  </option>
                ))}
              </select>
            </div>
            <div className="inline">
              <input placeholder="Note the account sees (optional)" maxLength={300} value={draft.note} onChange={(e) => setDraft({ ...draft, note: e.target.value })} style={{ width: 360 }} aria-label="Note" />
              <button type="button" onClick={() => void add()}>
                Save rule
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export default function SystemPage() {
  const [tab, setTab] = useState<Tab>(() => tabOf(window.location.hash))
  useEffect(() => {
    const onHash = () => setTab(tabOf(window.location.hash))
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1>System</h1>
          <p>How JAP is running for everyone. Only admins can see this page.</p>
        </div>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <a key={t} role="tab" href={t === 'status' ? '#system' : `#system?tab=${t}`} aria-selected={tab === t} className={tab === t ? 'tab on' : 'tab'}>
            {TAB_LABELS[t]}
          </a>
        ))}
      </div>
      <p className="tab-intro" role="note">
        {TAB_INTROS[tab]}
      </p>
      {tab === 'status' && <SystemStatus />}
      {tab === 'health' && <Health />}
      {tab === 'ai' && <AiRulesCard />}
      {tab === 'capacity' && <CapacityCard />}
    </section>
  )
}
