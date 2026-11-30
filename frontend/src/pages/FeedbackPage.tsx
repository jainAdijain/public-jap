/**
 * The admin's Feedback page (Phase 8: FB-4, decision 40): every entry from the sidebar button,
 * the pop-ups and the check-in, newest first, with who sent it, the screen, the version, the
 * trace of what they did just before and the request ids of their own recent errors (look
 * them up in Settings > Logs). Only the admin sees this screen; the API behind it is Not Found
 * to anyone else. No email is sent for an entry: this page is where they are read.
 */
import { useCallback, useEffect, useState } from 'react'

import { feedback, type FeedbackEntry, type FeedbackList, type FeedbackStatus } from '../api/client'
import { useApp } from '../appContext'
import { errorText, plural, when } from '../format'

const KINDS: Record<string, string> = { button: 'Feedback button', moment: 'Pop-up', checkin: 'Check-in' }
const MOMENTS: Record<string, string> = {
  first_company: 'after their first company',
  first_draft: 'after their first AI draft',
  first_sent: 'after their first application went out',
}
const TAGS: Record<string, string> = { bug: 'Something broke', idea: 'An idea', praise: 'I like this' }
const weekLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

function answer(e: FeedbackEntry): string {
  if (e.skipped) return 'Closed without answering'
  if (e.kind === 'button') return e.tag ? TAGS[e.tag] ?? e.tag : ''
  if (e.kind === 'moment') return e.thumbs === 'up' ? '👍' : e.thumbs === 'down' ? '👎' : ''
  return e.score === null ? '' : `${e.score} / 10`
}

function Entry({ e, onStatus, onUser }: { e: FeedbackEntry; onStatus: (s: FeedbackStatus) => void; onUser: () => void }) {
  return (
    <article className={`fb-entry${e.status === 'new' ? ' new' : ''}`}>
      <div className="inline">
        <b>{KINDS[e.kind]}</b>
        {e.kind === 'moment' && <span className="muted">{MOMENTS[e.prompt] ?? e.prompt}</span>}
        {answer(e) && <span>{answer(e)}</span>}
        <span className="muted" style={{ marginLeft: 'auto' }}>
          {when(e.created_at)}
        </span>
      </div>
      {e.message && <p className="fb-msg">{e.message}</p>}
      <div className="inline help">
        <button type="button" className="btn-link" onClick={onUser} title="Show only this account's entries">
          {e.email}
        </button>
        <span>on {e.page || 'an unknown screen'}</span>
        <span>Version {e.app_version || 'unknown'}</span>
      </div>
      {(e.trace.length > 0 || e.errors.length > 0) && (
        <details>
          <summary className="help">
            What they did just before ({plural(e.trace.length, 'step')}
            {e.errors.length > 0 ? `, ${plural(e.errors.length, 'error')}` : ''})
          </summary>
          {e.trace.length > 0 && (
            <ol>
              {e.trace.map((s, i) => (
                <li key={i} className={s.status && s.status >= 400 ? 'error-text' : undefined}>
                  {s.at.slice(11, 19)} {s.kind} {s.what}
                  {s.status ? ` → ${s.status}` : ''}
                  {s.rid ? ` (request ${s.rid})` : ''}
                </li>
              ))}
            </ol>
          )}
          {e.errors.length > 0 && (
            <>
              <p className="help">Their own warnings and errors in the 15 minutes before (find them in Settings, Logs):</p>
              <ol>
                {e.errors.map((x, i) => (
                  <li key={i}>
                    {x.at.slice(11, 19)} {x.level} {x.event} {x.rid && `(request ${x.rid})`}
                  </li>
                ))}
              </ol>
            </>
          )}
        </details>
      )}
      <div className="inline">
        {(['new', 'read', 'done'] as const)
          .filter((s) => s !== e.status)
          .map((s) => (
            <button key={s} type="button" className="btn-sm" onClick={() => onStatus(s)}>
              {s === 'new' ? 'Mark new' : s === 'read' ? 'Mark read' : 'Done'}
            </button>
          ))}
      </div>
    </article>
  )
}

export default function FeedbackPage() {
  const { toast } = useApp()
  const [kind, setKind] = useState('')
  const [status, setStatus] = useState('')
  const [skipped, setSkipped] = useState(false)
  const [user, setUser] = useState<{ id: string; email: string } | null>(null)
  const [data, setData] = useState<FeedbackList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(
    (signal?: AbortSignal) =>
      feedback.all({ kind, status, skipped, user_id: user?.id }, signal).then(
        (d) => {
          setData(d)
          setError(null)
        },
        (err) => !signal?.aborted && setError(errorText(err)),
      ),
    [kind, status, skipped, user],
  )
  useEffect(() => {
    const ctl = new AbortController()
    void load(ctl.signal)
    return () => ctl.abort()
  }, [load])
  const mark = (id: string, s: FeedbackStatus) =>
    feedback.setStatus(id, s).then(
      () => void load(),
      (err) => toast({ text: errorText(err), bad: true }),
    )

  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1>Feedback</h1>
          <p>What testers told you from the Feedback button, the pop-ups and the weekly check-in. Only you see this page.</p>
        </div>
        <div className="inline">
          <select value={kind} onChange={(e) => setKind(e.target.value)} style={{ width: 'auto' }} aria-label="Kind">
            <option value="">Every kind</option>
            <option value="button">Feedback button</option>
            <option value="moment">Pop-ups</option>
            <option value="checkin">Check-ins</option>
          </select>
          <select value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: 'auto' }} aria-label="Status">
            <option value="">New, read and done</option>
            <option value="new">New</option>
            <option value="read">Read</option>
            <option value="done">Done</option>
          </select>
          <label className="inline">
            <input type="checkbox" checked={skipped} onChange={(e) => setSkipped(e.target.checked)} /> Closed without answering
          </label>
        </div>
      </div>
      {user && (
        <p className="inline">
          Only {user.email}.
          <button type="button" className="btn-link" onClick={() => setUser(null)}>
            Show everyone
          </button>
        </p>
      )}
      {error && (
        <p className="error-text" role="alert">
          {error}
        </p>
      )}
      {!data && !error && <p className="muted">Loading…</p>}
      {data && (
        <>
          <div className="sec">
            <div className="sec-l">
              <h2>Would they recommend JAP?</h2>
              <p>The check-in answers of the last 12 weeks, each week from Monday. The score is the share who answered 9 or 10 minus the share who answered 0 to 6.</p>
            </div>
            <div className="sec-r">
              {data.weeks.length === 0 ? (
                <p className="muted">No check-in answers yet. The first one is asked a week after an account is made.</p>
              ) : (
                <div className="tiles">
                  {data.weeks.map((w) => (
                    <div className="tile" key={w.week}>
                      <span className="help">Week of {weekLabel(w.week)}</span>
                      <b>{w.average.toFixed(1)}</b>
                      <span className="help">
                        {plural(w.answers, 'answer')} · score {w.nps > 0 ? `+${w.nps}` : w.nps}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
          <p className="muted">{data.new === 0 ? 'Nothing new.' : `${plural(data.new, 'new entry', 'new entries')}.`}</p>
          {data.entries.length === 0 ? (
            <p className="muted">No feedback here yet.</p>
          ) : (
            <div className="fb-list">
              {data.entries.map((e) => (
                <Entry key={e.id} e={e} onStatus={(s) => void mark(e.id, s)} onUser={() => setUser({ id: e.user_id, email: e.email })} />
              ))}
            </div>
          )}
        </>
      )}
    </section>
  )
}
