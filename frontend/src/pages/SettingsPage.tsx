import { useEffect, useState, type InputHTMLAttributes, type ReactNode } from 'react'

import { api, billing, type ApiKey, type Billing, type AiProvider, type KeyTest, type OwnModel, type OwnModels, type CodeAddress, type Run, type Switches } from '../api/client'
import { errorText, money, planWords, STARTED_BY, when } from '../format'
import { useApp } from '../appContext'
import { useAuth } from '../authContext'
import AccountSection from './AccountSection'
import { followOtherTabs, isDark, savedTheme, setTheme, THEMES, type Theme } from '../theme'

const hhmm = (t: string) => t.slice(0, 5)

/** The IANA names to offer (U22): the browser's list where it has one, else enough of a
 * list to pick from. The zone already saved is always in it, even on a browser that has
 * since dropped the name, so a saved setting never silently reads as something else. */
function zones(saved: string | null): string[] {
  const supported = (Intl as { supportedValuesOf?: (k: string) => string[] }).supportedValuesOf
  const all = supported ? supported('timeZone') : [Intl.DateTimeFormat().resolvedOptions().timeZone, 'UTC']
  return saved && !all.includes(saved) ? [saved, ...all] : all
}

/** A setting you type rather than tick (JAP-6).
 *
 * Everything else on this page saves the moment it is clicked, and these did too — but only
 * when the field lost focus. With no button and no answer to Enter, a typed number looked
 * ignored until you happened to click somewhere else. Enter saves, so does the Save button
 * that appears as soon as the value differs from the saved one, Escape forgets it, and
 * leaving the field still saves so nothing typed is lost. What was typed stays on screen
 * until the save comes back, or a slow connection would show the old value again in between.
 */
function Typed({
  saved,
  commit,
  children,
  ...rest
}: {
  saved: string
  commit: (value: string) => Promise<void>
  children?: ReactNode
} & Omit<InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange' | 'onBlur' | 'onKeyDown' | 'children'>) {
  const [draft, setDraft] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const pending = draft !== null && draft !== saved
  const apply = async () => {
    if (!pending) {
      setDraft(null)
      return
    }
    setSaving(true)
    await commit(draft)
    setSaving(false)
    setDraft(null)
  }
  return (
    <>
      <input
        {...rest}
        value={draft ?? saved}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault()
            void apply()
          }
          if (e.key === 'Escape') setDraft(null)
        }}
        onBlur={() => void apply()}
      />
      {children}
      {pending && (
        // mousedown would blur the field first and take the button away before the click.
        <button type="button" className="btn-primary btn-sm" disabled={saving} onMouseDown={(e) => e.preventDefault()} onClick={() => void apply()}>
          {saving ? 'Saving…' : 'Save'}
        </button>
      )}
    </>
  )
}

function problems(run: Run): [string, string] {
  if (run.status === 'failed') return [run.error ?? 'The search failed', 'error-text']
  if (run.status === 'running') return ['Searching now…', 'muted']
  if (run.status === 'queued') return ['Waiting to start', 'muted']
  const c = run.counts
  const out: string[] = []
  if (c.board_errors?.length) out.push(...c.board_errors)
  else if (c.boards_failed) out.push(`${c.boards_failed} companies could not be read`)
  if (c.spend_cap_reached) out.push('AI limit reached')
  if (c.daily_cap_reached) out.push('Daily sending limit reached')
  if (c.draft_failed) out.push(`${c.draft_failed} answers not written (AI model failed)`)
  return out.length ? [out.join('; '), 'warn-text'] : ['None', 'muted']
}

const THEME_LABELS: Record<Theme, string> = { light: 'Light', dark: 'Dark', system: 'System' }
const THEME_ICONS: Record<Theme, ReactNode> = {
  light: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </>
  ),
  dark: <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />,
  system: (
    <>
      <rect x="3" y="4" width="18" height="12" rx="1" />
      <path d="M8 20h8M12 16v4" />
    </>
  ),
}

/** Light, Dark or System (UI-4). Kept on this device, not the account (decision 47), so it
 * applies at once, before sign-in too, and a phone can follow its own night setting. */
function Appearance() {
  const [theme, pick] = useState<Theme>(savedTheme)
  const [dark, setDark] = useState(isDark)
  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onDevice = () => setDark(isDark())
    mq.addEventListener('change', onDevice)
    const off = followOtherTabs((t) => {
      pick(t)
      setDark(isDark())
    })
    return () => {
      mq.removeEventListener('change', onDevice)
      off()
    }
  }, [])
  const choose = (t: Theme) => {
    setTheme(t)
    pick(t)
    setDark(isDark())
  }
  return (
    <div className="sec">
      <div className="sec-l">
        <h2>Appearance</h2>
        <p>How JAP looks on this device. System follows your computer or phone, and switches with it.</p>
      </div>
      <div className="sec-r">
        <div className="seg" role="radiogroup" aria-label="Appearance">
          {THEMES.map((t) => (
            <label key={t} className={theme === t ? 'on' : undefined}>
              <input type="radio" name="theme" value={t} checked={theme === t} onChange={() => choose(t)} />
              <svg viewBox="0 0 24 24" aria-hidden="true">
                {THEME_ICONS[t]}
              </svg>
              {THEME_LABELS[t]}
            </label>
          ))}
        </div>
        <span className="muted small">
          {theme === 'system'
            ? `Now ${dark ? 'dark' : 'light'}, because this device is set to ${dark ? 'dark' : 'light'}.`
            : 'Kept on this device only. Your other devices keep their own choice.'}
        </span>
      </div>
    </div>
  )
}

function SearchHistory() {
  const { tick } = useApp()
  const [runs, setRuns] = useState<Run[] | null>(null)
  useEffect(() => {
    api.runs().then(setRuns, () => setRuns([]))
  }, [tick])
  return (
    <div className="sec">
      <div className="sec-l">
        <h2>Search history</h2>
        <p>Every search for new jobs, what started it and what it found. JAP also searches after you save Job preferences or use the skills from a new resume.</p>
      </div>
      <div className="sec-r flush">
        {runs && runs.length === 0 ? (
          <p className="muted" style={{ padding: 20 }}>
            No searches yet.
          </p>
        ) : (
          <div className="table-scroll">
            <table className="hist">
              <colgroup>
                <col style={{ width: '16%' }} />
                <col style={{ width: '15%' }} />
                <col style={{ width: '18%' }} />
                <col style={{ width: '9%' }} />
                <col style={{ width: '8%' }} />
                <col style={{ width: '10%' }} />
                <col style={{ width: '24%' }} />
              </colgroup>
              <thead>
                <tr>
                  <th>When</th>
                  <th>Started by</th>
                  <th>Job titles</th>
                  <th>Found</th>
                  <th>New</th>
                  <th>Applied</th>
                  <th>Problems</th>
                </tr>
              </thead>
              <tbody>
                {(runs ?? []).map((r) => {
                  const [text, cls] = problems(r)
                  const roles = r.scope.roles?.length ? r.scope.roles.join(', ') : 'All'
                  return (
                    <tr key={r.id}>
                      <td className="mono">{when(r.started_at ?? r.created_at)}</td>
                      <td>
                        {STARTED_BY[r.trigger]}
                        {r.mode === 'find_and_apply' && <span className="muted"> · and apply</span>}
                      </td>
                      <td title={roles}>{roles}</td>
                      <td className="mono">{r.counts.fetched ?? '–'}</td>
                      <td className="mono">{r.counts.new_listings ?? r.counts.new ?? '–'}</td>
                      <td className="mono">{r.mode === 'find_and_apply' ? (r.counts.applied ?? 0) : '–'}</td>
                      <td className={cls} title={text}>
                        {text}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

/** Your own AI key (IDEA-19). Paste it and your work is billed to it instead of your JAP
 * allowance. It is write-only: once saved, only the last four characters come back,
 * because JAP keeps it encrypted and does not hand it out again.
 * Phase 7: the provider is checked with before the key is saved, so a wrong one is refused
 * here with the reason (BILL-3); the two models are picked from that key's own list (BILL-7);
 * and the key can be for any provider this JAP offers (BILL-8), with a Test of the writing model. */
function OwnKeyCard() {
  const [key, setKey] = useState<ApiKey | null>(null)
  const [offered, setOffered] = useState<AiProvider[]>([])
  const [provider, setProvider] = useState('openrouter')
  const [baseUrl, setBaseUrl] = useState('')
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [keyError, setKeyError] = useState('')
  const { toast } = useApp()
  useEffect(() => {
    api.apiKey().then(
      (k) => {
        setKey(k)
        if (k.set) setProvider(k.provider)
      },
      () => setKey(null),
    )
    api.aiProviders().then(setOffered, () => setOffered([]))
  }, [])
  const act = async (fn: () => Promise<ApiKey>, done: string) => {
    setBusy(true)
    setKeyError('')
    try {
      setKey(await fn())
      setDraft('')
      toast(done)
    } catch (err) {
      // Said beside the box, not only in a toast: the person is looking at the key they pasted.
      setKeyError(errorText(err))
    }
    setBusy(false)
  }
  if (!key?.available) return null
  const chosen = offered.find((p) => p.id === provider)
  const label = chosen?.label ?? 'OpenRouter'
  return (
    <>
      <div className="inline spread">
        <span>
          {key.set ? (
            <>
              Your own {key.provider_label} key is in use, ending <span className="mono">{key.hint}</span>. Your JAP allowance is not touched.
            </>
          ) : (
            <>Using JAP&apos;s key and the allowance above.</>
          )}
        </span>
        {key.set && (
          <button type="button" className="btn-link" disabled={busy} onClick={() => void act(api.clearApiKey, 'Key removed. Back to JAP’s key and your allowance.')}>
            Remove
          </button>
        )}
      </div>
      {key.set && key.stopped && (
        <span className="error-text small" role="alert">
          Your AI has stopped. {key.stopped}
        </span>
      )}
      {offered.length > 1 && (
        <label className="inline">
          AI provider
          <select
            value={provider}
            onChange={(e) => {
              setProvider(e.target.value)
              setKeyError('')
            }}
          >
            {offered.map((p) => (
              <option key={p.id} value={p.id} disabled={!!p.blocked && p.id !== provider}>
                {p.label}
                {p.blocked ? ' (blocked by the admin)' : ''}
              </option>
            ))}
          </select>
        </label>
      )}
      {chosen?.blocked && (
        <span className="error-text small" role="alert">
          {chosen.blocked}
        </span>
      )}
      {chosen?.note && <span className="muted small">{chosen.note}</span>}
      {chosen?.needs_base_url && (
        <label className="inline">
          API address
          <input type="url" placeholder="https://…/v1" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} style={{ width: 260 }} />
        </label>
      )}
      <label className="inline">
        {key.set ? 'Replace with' : 'Use my own key'}
        <input
          type="password"
          autoComplete="off"
          spellCheck={false}
          placeholder={chosen?.key_hint || 'API key'}
          value={draft}
          aria-invalid={keyError ? true : undefined}
          onChange={(e) => {
            setDraft(e.target.value)
            setKeyError('')
          }}
          style={{ width: 260 }}
        />
        <button
          type="button"
          disabled={busy || draft.trim().length < 16 || (!!chosen?.needs_base_url && !baseUrl.trim())}
          onClick={() => void act(() => api.saveApiKey(draft.trim(), provider, chosen?.needs_base_url ? baseUrl.trim() : null), `Key checked with ${label} and saved. Your work is billed to it now.`)}
        >
          {busy ? 'Checking…' : 'Save'}
        </button>
      </label>
      {keyError && (
        <span className="error-text small" role="alert">
          {keyError}
        </span>
      )}
      <span className="muted small">
        {chosen?.key_url ? (
          <>
            Get one at{' '}
            <a href={chosen.key_url} target="_blank" rel="noreferrer">
              {new URL(chosen.key_url).hostname}
            </a>
            .{' '}
          </>
        ) : null}
        JAP checks it with {label} before saving, stores it encrypted and never shows it again. Your own spending is yours to watch: JAP stops counting it against the limit above.
      </span>
      {key.set && <OwnModelsPicker key={`${key.provider}:${key.hint}`} apiKey={key} onSaved={setKey} />}
    </>
  )
}

/** The reading and writing models for work on the account's own key (BILL-7), chosen from
 * the models that key can use as its provider lists them. Empty means the default; a
 * provider with no default for this key needs a pick before its AI runs. */
function OwnModelsPicker({ apiKey, onSaved }: { apiKey: ApiKey; onSaved: (k: ApiKey) => void }) {
  const { toast } = useApp()
  const [list, setList] = useState<OwnModels | null>(null)
  const [failed, setFailed] = useState('')
  const [extract, setExtract] = useState(apiKey.model_extract ?? '')
  const [write, setWrite] = useState(apiKey.model_write ?? '')
  const [busy, setBusy] = useState(false)
  const [test, setTest] = useState<KeyTest | null>(null)
  useEffect(() => {
    api.ownModels().then(setList, (err) => setFailed(errorText(err)))
  }, [])
  if (failed) return <span className="error-text small">Your key&apos;s models could not be listed: {failed}</span>
  if (!list) return <span className="muted small">Asking {apiKey.provider_label} which models your key can use…</span>
  const ids = new Set(list.models.map((m) => m.id))
  const gone = [apiKey.model_extract, apiKey.model_write].filter((m): m is string => !!m && !ids.has(m))
  const price = (m: OwnModel) =>
    m.prompt_usd_per_mtok == null ? '' : ` · $${m.prompt_usd_per_mtok} in / $${m.completion_usd_per_mtok ?? '?'} out per 1M`
  const usesDefault = (fallback: string) => (fallback ? `JAP's default (${fallback})` : 'Pick a model')
  const picker = (label: string, hint: string, value: string, set: (v: string) => void, fallback: string) => (
    <label className="inline">
      {label}
      <select value={value} onChange={(e) => set(e.target.value)} style={{ maxWidth: 360 }}>
        <option value="">{usesDefault(apiKey.provider === 'openrouter' ? fallback : '')}</option>
        {list.models.map((m) => (
          <option key={m.id} value={m.id} disabled={!!m.blocked && m.id !== value} title={m.blocked || undefined}>
            {m.name}
            {m.blocked ? ' (blocked by the admin)' : price(m)}
          </option>
        ))}
      </select>
      <span className="muted small">{hint}</span>
    </label>
  )
  const changed = extract !== (apiKey.model_extract ?? '') || write !== (apiKey.model_write ?? '')
  const missing = apiKey.provider !== 'openrouter' && (!apiKey.model_extract || !apiKey.model_write)
  const save = async () => {
    setBusy(true)
    setTest(null)
    try {
      onSaved(await api.saveOwnModels(extract || null, write || null))
      toast('Models saved. Your next AI step uses them.')
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
    setBusy(false)
  }
  const runTest = async () => {
    setBusy(true)
    try {
      setTest(await api.testApiKey())
    } catch (err) {
      setTest({ ok: false, model: write, seconds: 0, message: errorText(err) })
    }
    setBusy(false)
  }
  return (
    <>
      {gone.length > 0 && (
        <span className="error-text small" role="alert">
          {gone.join(' and ')} is no longer offered for your key. Pick again.
        </span>
      )}
      {missing && !changed && (
        <span className="error-text small" role="alert">
          Pick both models: until then JAP can&apos;t use your {apiKey.provider_label} key.
        </span>
      )}
      {picker('Reading model', 'Pulls facts out of job descriptions and your resume. A fast, cheap model is fine.', extract, setExtract, list.default_extract)}
      {picker('Writing model', 'Drafts your answers and cover letters. This is where a stronger model shows.', write, setWrite, list.default_write)}
      <div className="inline">
        <button type="button" disabled={busy || !changed} onClick={() => void save()}>
          Save models
        </button>
        <button type="button" disabled={busy || changed || missing} onClick={() => void runTest()}>
          Test
        </button>
        <span className="muted small">
          {apiKey.provider === 'openrouter'
            ? 'Only models that can return the structured answers JAP needs are listed.'
            : 'Test checks that your writing model answers the way JAP needs. Cost is shown on your provider’s own dashboard.'}{' '}
          They run on your key only.
        </span>
      </div>
      {test && (
        <span className={test.ok ? 'small' : 'error-text small'} role="status">
          {test.ok ? `${test.model} answered as JAP needs, in ${test.seconds}s.` : `${test.model}: ${test.message}`}
        </span>
      )}
    </>
  )
}

/** The address this account's mail filter should forward security-code emails to
 * (IDEA-16). Greenhouse emails a code and holds the application until it is typed in;
 * with an address of their own, a code is matched to the person it was sent to and never
 * to whoever happened to submit last. Typing it in always works, so this is an
 * improvement rather than a requirement.
 *
 * On a code domain (TEN-9) nobody has a mailbox to read Gmail's "confirm this forwarding
 * address" email in, so JAP keeps it and shows it here. While the address is waiting for
 * one, the card looks again every 15 seconds for 10 minutes. */
function CodeAddressCard() {
  const { toast } = useApp()
  const [data, setData] = useState<CodeAddress | null>(null)
  useEffect(() => {
    api.codeAddress().then(setData, () => setData(null))
  }, [])
  const waiting = Boolean(data?.code_domain && data.address && !data.confirmation)
  useEffect(() => {
    if (!waiting) return
    let tries = 0
    const timer = window.setInterval(() => {
      tries += 1
      if (tries > 40) window.clearInterval(timer)
      api.codeAddress().then(setData, () => undefined)
    }, 15000)
    return () => window.clearInterval(timer)
  }, [waiting])
  if (!data?.mailbox) return null
  const confirmation = data.confirmation
  return (
    <>
      {data.address ? (
        <>
          <span>
            Forward security-code emails to <span className="mono">{data.address}</span>.
          </span>
          {data.code_domain ? (
            <span className="muted small">
              In Gmail: Settings, See all settings, Forwarding and POP/IMAP, Add a forwarding address, and paste this address. Gmail then sends a confirmation to it, which appears here within a minute. Leave forwarding itself off, and make one filter instead: from <span className="mono">greenhouse</span>, forward to this address. Until then, you can type each code in on the job.
            </span>
          ) : (
            <span className="muted small">
              Make one filter in your email: from the job site, forward to that address. JAP then knows a code is yours. Until you do, you can type each code in on the job instead.
            </span>
          )}
          {confirmation && (
            <div className="inline spread" data-no-trace>
              <span>
                Gmail asked to confirm this address
                {confirmation.code && (
                  <>
                    {' '}with code <span className="mono">{confirmation.code}</span>
                  </>
                )}
                .{' '}
                {confirmation.link && (
                  <a href={confirmation.link} target="_blank" rel="noopener noreferrer">
                    Confirm in Gmail
                  </a>
                )}
              </span>
              <button
                type="button"
                onClick={() =>
                  void api.clearForwardConfirmation().then(setData, (err) =>
                    toast({ text: errorText(err), bad: true }),
                  )
                }
              >
                Done
              </button>
            </div>
          )}
        </>
      ) : (
        <div className="inline spread">
          <span>Codes some employers email can reach JAP by themselves.</span>
          <button
            type="button"
            onClick={() =>
              void api.makeCodeAddress().then(
                (d) => {
                  setData(d)
                  toast(d.code_domain ? 'Address created. Add it in Gmail as a forwarding address.' : 'Address created. Add the filter in your email.')
                },
                (err) => toast({ text: errorText(err), bad: true }),
              )
            }
          >
            Get my address
          </button>
        </div>
      )}
    </>
  )
}

/** What is on offer and what this account is paying for (IDEA-21).
 *
 * Nothing at all shows while the service is not selling, which is what a stack with no
 * payment provider configured looks like, and what every stack looked like before this.
 * Upgrading leaves JAP: checkout is a page the provider hosts, so no card detail is typed
 * into these pages and no payment script runs in them. */
function PlanChoice() {
  const { toast } = useApp()
  const [data, setData] = useState<Billing | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const stop = new AbortController()
    billing.get(stop.signal).then(setData, (err) => {
      if (!stop.signal.aborted) setFailed(errorText(err))
    })
    return () => stop.abort()
  }, [])
  if (failed) return <span className="error-text small">Your plan could not be read: {failed}</span>
  if (!data) return null
  const sub = data.subscription
  const offers = data.plans.filter((p) => p.code !== 'free' && !p.current)
  const upgrade = async (code: string, provider: string) => {
    setBusy(true)
    try {
      // The provider's own page takes it from here, and its webhook tells JAP what came of it.
      window.location.href = (await billing.checkout(code, provider)).url
    } catch (err) {
      setBusy(false)
      toast({ text: errorText(err), bad: true })
    }
  }
  const stop = async () => {
    setBusy(true)
    try {
      setData(await billing.cancel())
      toast('Your plan will not renew. You keep it until the period you have paid for ends.')
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
    setBusy(false)
  }
  return (
    <>
      {sub?.status === 'past_due' && (
        <span className="error-text small">
          Your last payment did not go through. {sub.current_period_end ? `Your plan runs until ${when(sub.current_period_end)} while ${sub.provider} tries again.` : `${sub.provider} is trying again.`} Check the card or mandate with your bank.
        </span>
      )}
      {sub?.granting && sub.cancel_at_period_end && (
        <span className="muted small">
          {sub.plan_name} ends{sub.current_period_end ? ` on ${when(sub.current_period_end)}` : ''}. You keep it until then, and go back to Free after.
        </span>
      )}
      {sub?.granting && !sub.cancel_at_period_end && sub.status === 'active' && (
        <div className="inline spread">
          <span className="muted small">
            {sub.plan_name}, paid through {sub.provider}
            {sub.current_period_end ? `, renews on ${when(sub.current_period_end)}` : ''}.
          </span>
          <button type="button" className="btn-link" disabled={busy} onClick={() => void stop()}>
            Cancel my plan
          </button>
        </div>
      )}
      {sub?.status === 'pending' && <span className="muted small">A payment is being set up. This line changes once {sub.provider} confirms it.</span>}
      {data.selling &&
        offers.map((p) => (
          <div key={p.code} className="inline spread">
            <span>
              <b>{p.name}:</b> {planWords(p)}
              {p.price_inr ? ` — ₹${p.price_inr} a month` : ''}
            </span>
            {data.providers.map((provider) => (
              <button key={provider} type="button" disabled={busy} onClick={() => void upgrade(p.code, provider)}>
                {data.providers.length > 1 ? `Upgrade with ${provider}` : 'Upgrade'}
              </button>
            ))}
          </div>
        ))}
    </>
  )
}

/** Agreeing to JAP sending without showing you first (S14). Its own screen, because it is
 * a different thing to agree to than JAP applying at all. */
function AutoOptInModal({ onCancel, onAgree }: { onCancel: () => void; onAgree: () => Promise<void> }) {
  const [agreed, setAgreed] = useState(false)
  const [busy, setBusy] = useState(false)
  return (
    <div className="modal-bg" onClick={onCancel}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="auto-title" onClick={(e) => e.stopPropagation()}>
        <div>
          <h2 id="auto-title">Let JAP apply without asking</h2>
          <p style={{ marginTop: 10 }}>
            JAP will fill in forms and press Submit <b>in your name</b> without showing them to you first, for jobs it finds on its own as well as ones you pick. Only jobs with nothing unclear are sent; the rest
            still wait for you.
          </p>
          <p style={{ marginTop: 10 }}>You can turn this off again here at any time. Applications already sent cannot be unsent.</p>
          <label className="tick" style={{ marginTop: 12 }}>
            <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
            <span>I agree to JAP applying for jobs in my name, without asking me each time.</span>
          </label>
        </div>
        <div className="mfoot">
          <button type="button" onClick={onCancel}>
            Cancel
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={!agreed || busy}
            onClick={() => {
              setBusy(true)
              void onAgree().finally(() => setBusy(false))
            }}
          >
            {busy ? 'One moment…' : 'Turn it on'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default function SettingsPage() {
  const { profile, setProfile, toast } = useApp()
  const { user } = useAuth()
  const [askAuto, setAskAuto] = useState(false)
  const flip = async (s: Switches, done?: string) => {
    try {
      setProfile(await api.setSwitches(s))
      if (done) toast(done)
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    }
  }
  if (!profile) {
    return (
      <section className="page">
        <p className="muted">Loading…</p>
      </section>
    )
  }
  const automatic = profile.apply_mode === 'automatic'
  const spend = profile.spend
  const askAutoModal = askAuto && (
    <AutoOptInModal
      onCancel={() => setAskAuto(false)}
      onAgree={async () => {
        setAskAuto(false)
        await flip({ submit_opt_in: true, auto_opt_in: true, apply_mode: 'automatic' }, 'JAP now sends applications with nothing unclear.')
      }}
    />
  )
  const pct = Math.min(100, spend.cap_usd ? (spend.month_usd / spend.cap_usd) * 100 : 100)
  return (
    <section className="page">
      {askAutoModal}
      <div className="page-head">
        <div>
          <h1>Settings</h1>
          <p>How and when JAP works for you, and how you sign in. Changes save straight away.</p>
        </div>
      </div>

      <Appearance />

      <div className="sec">
        <div className="sec-l">
          <h2>Applying</h2>
          <p>What JAP does with jobs you choose to apply to, and with new jobs a search finds when it is asked to apply.</p>
        </div>
        <div className="sec-r">
          <div className="radio-list" role="radiogroup" aria-label="Applying">
            <label>
              <input type="radio" name="mode" checked={!automatic} onChange={() => void flip({ apply_mode: 'review' }, 'JAP prepares each application; you send it.')} />
              <span>
                <b>JAP prepares, I send</b>
              </span>
              <span className="d">JAP fills in each form. Nothing is sent until you press Send application.</span>
            </label>
            <label>
              <input
                type="radio"
                name="mode"
                checked={automatic}
                disabled={!profile.automatic_allowed}
                onChange={() => {
                  // Sending without showing you first is its own agreement (S14).
                  if (!profile.auto_opt_in) setAskAuto(true)
                  else void flip({ apply_mode: 'automatic' }, 'JAP now sends applications with nothing unclear.')
                }}
              />
              <span>
                <b>JAP applies for me</b>
              </span>
              <span className="d">
                {profile.automatic_allowed
                  ? 'Forms with nothing unclear are sent, at least 30 seconds apart. Jobs with questions, or no work mode stated, wait for you.'
                  : 'Not open to this account yet: the admin turns it on account by account.'}
              </span>
              {automatic && (
                <span className="more">
                  <span className="inline">
                    <label htmlFor="cap">Send at most</label>
                    <Typed
                      id="cap"
                      type="number"
                      min={0}
                      max={profile.plan.applications_per_day}
                      style={{ width: 80 }}
                      saved={String(profile.daily_cap)}
                      commit={async (v) => {
                        const n = Number(v)
                        if (Number.isInteger(n) && n >= 0 && n <= profile.plan.applications_per_day && n !== profile.daily_cap) await flip({ daily_cap: n }, `At most ${n} a day.`)
                      }}
                    >
                      <span>applications a day (your plan allows {profile.plan.applications_per_day})</span>
                    </Typed>
                  </span>
                  <span className="inline">
                    <label htmlFor="skills-bar">Only jobs with at least</label>
                    <Typed
                      id="skills-bar"
                      type="number"
                      min={0}
                      max={100}
                      step={5}
                      style={{ width: 80 }}
                      saved={String(profile.auto_apply_min_skills)}
                      commit={async (v) => {
                        const n = Number(v)
                        if (v !== '' && Number.isInteger(n) && n >= 0 && n <= 100 && n !== profile.auto_apply_min_skills)
                          await flip({ auto_apply_min_skills: n }, n ? `JAP sends only jobs with at least ${n}% of your required skills.` : 'JAP sends jobs whatever their skills match.')
                      }}
                    >
                      <span>% of my required skills</span>
                    </Typed>
                  </span>
                  <span className="d" style={{ gridColumn: 1 }}>
                    {profile.must_have_skills.length === 0
                      ? 'You have no required skills in Job preferences, so this is not used yet.'
                      : profile.auto_apply_min_skills === 0
                        ? 'Off: JAP sends jobs whatever their skills match.'
                        : 'Jobs below this, or with no skills stated, stay on your list for you to apply to yourself.'}
                  </span>
                </span>
              )}
            </label>
          </div>
          {/* What you have agreed JAP may do in your name (S14), and how to take it back. */}
          <p className="help">
            {profile.submit_opt_in ? (
              <>
                You have agreed that JAP may apply for jobs in your name
                {profile.auto_opt_in ? ', without asking you each time' : ''}.{' '}
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => void flip({ submit_opt_in: false }, 'JAP will not apply for you. Nothing more will be sent.')}
                >
                  Take that back
                </button>
                , and nothing more is sent.
              </>
            ) : (
              'You have not agreed to JAP applying in your name yet, so nothing can be sent. The first time you press Apply it asks.'
            )}
          </p>
          <div className="inline spread">
            <label className="inline" htmlFor="daily-at">
              Search for new jobs every day at
              <Typed
                id="daily-at"
                type="time"
                style={{ width: 'auto' }}
                saved={hhmm(profile.daily_run_at)}
                commit={async (v) => {
                  if (v) await flip({ daily_run_at: v }, `Daily search at ${v}.`)
                }}
              />
              {/* The zone that time is read in (U22), each account's own. */}
              <select
                aria-label="Time zone"
                style={{ width: 'auto' }}
                value={profile.tz ?? ''}
                onChange={(e) => void flip({ tz: e.target.value || null }, `Daily search in ${e.target.value || 'the JAP server time zone'}.`)}
              >
                <option value="">Server time zone</option>
                {zones(profile.tz).map((z) => (
                  <option key={z} value={z}>
                    {z}
                  </option>
                ))}
              </select>
            </label>
            <input
              type="checkbox"
              role="switch"
              className="sw"
              aria-label="Daily search"
              checked={profile.daily_run}
              onChange={(e) => void flip({ daily_run: e.target.checked }, e.target.checked ? `Daily search is on, at ${hhmm(profile.daily_run_at)}.` : 'Daily search is off.')}
            />
          </div>
          {/* IDEA-17: stop sending without withdrawing consent or turning the account
              off. Prepared applications wait, and go when it is turned back on. */}
          <div className="inline spread">
            <label className="inline" htmlFor="pause-sending">
              Pause sending
            </label>
            <input
              id="pause-sending"
              type="checkbox"
              role="switch"
              className="sw"
              checked={profile.submit_paused}
              onChange={(e) => void flip({ submit_paused: e.target.checked }, e.target.checked ? 'Sending paused. Nothing more goes out until you turn it back on.' : 'Sending is on again.')}
            />
          </div>
          <p className="help">
            {profile.submit_paused
              ? 'Paused: applications are still prepared, and wait instead of being sent. Nothing is lost.'
              : 'Applications are sent as usual. Pausing holds them without giving up what you have agreed to.'}
          </p>
          <CodeAddressCard />
          <p className="help">
            {profile.daily_run
              ? `Every day at ${hhmm(profile.daily_run_at)} ${profile.tz ?? 'server time'}, JAP searches every company you follow${automatic ? ' and sends what it can' : ''}. It runs only while this computer is awake.`
              : 'Off: JAP searches only when you press Find new jobs, save Job preferences or use a new resume.'}
          </p>
        </div>
      </div>

      <SearchHistory />

      <div className="sec">
        <div className="sec-l">
          <h2>Your plan</h2>
          <p>What this account can use. An AI model reads your resume and writes your answers and cover letters; that is the AI counted here.</p>
        </div>
        <div className="sec-r">
          <span>
            <b>{profile.plan.custom ? 'Your limits' : `${profile.plan.name} plan`}:</b> {planWords(profile.plan)}.
          </span>
          <PlanChoice />
          <div className="inline spread">
            <span>
              <span className="mono">{money(spend.month_usd)}</span> of <span className="mono">{money(spend.cap_usd)}</span> used this month
            </span>
            <label className="inline">
              Monthly limit ($)
              <Typed
                type="number"
                min={0}
                max={100}
                step={0.5}
                style={{ width: 90 }}
                saved={spend.cap_usd.toFixed(2)}
                commit={async (v) => {
                  const n = Number(v)
                  if (v.trim() !== '' && Number.isFinite(n) && n >= 0 && n <= 100 && n !== spend.cap_usd) await flip({ spend_cap_usd: n }, `Monthly limit set to ${money(n)}.`)
                }}
              />
            </label>
          </div>
          <div className={spend.reached ? 'meter full' : 'meter'} role="meter" aria-valuemin={0} aria-valuemax={spend.cap_usd} aria-valuenow={spend.month_usd} aria-label="AI spend this month">
            <span style={{ width: `${pct}%` }} />
          </div>
          <span className={spend.reached ? 'error-text small' : 'muted small'}>
            {profile.ai_source === 'own_key'
              ? 'Your AI runs on your own key, below, and is billed to you there. The limit above counts only credit on JAP’s key.'
              : profile.ai_source === 'none'
                ? 'No AI yet: add your own AI key below, or ask the admin for credit. Until then JAP finds and matches jobs, but cannot read your resume or write answers and cover letters.'
                : spend.reached
              ? 'Limit reached: JAP has stopped writing answers and cover letters for you until next month. Finding jobs carries on.'
              : user.is_admin
                ? 'When the limit is reached, JAP stops writing answers and letters for you until next month, and a banner shows on Jobs.'
                : 'When the limit is reached, JAP stops writing answers and letters for you until next month, and a banner shows on Jobs. You can lower the limit, not raise it above your plan.'}
          </span>
          <OwnKeyCard />
        </div>
      </div>

      <AccountSection />
      {/* The service as a whole (status, health, AI providers, capacity) is on the admin's
          System page (AUTH-13), so this page is only this account's own settings. */}
    </section>
  )
}
