/**
 * Tester feedback (Phase 8, decision 40).
 *
 * FeedbackButton (FB-1): always in the sidebar. It opens a small box for a few words and an
 * optional tag; what is sent carries the screen, and the trace of what this tab did just before
 * (src/trace.ts), so "it broke" arrives with what broke.
 *
 * FeedbackNudge (FB-2, FB-3): the one short question the server says is due (a first step
 * done this week, or the check-in). It never interrupts: it waits until nothing is open (no
 * drawer, no dialog), no field has the cursor, no search is running, the tab is in view and the
 * person has not clicked or typed for a few seconds, and no first-time setup step is open
 * (UI-2). Closing it is an answer too, so the same question does not come back on this
 * device or any other.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

import { feedback, type FeedbackIn, type NextPrompt } from '../api/client'
import { searching, useApp } from '../appContext'
import { errorText } from '../format'
import { snapshot } from '../trace'

const TAGS = [
  { id: 'bug', label: 'Something broke' },
  { id: 'idea', label: 'An idea' },
  { id: 'praise', label: 'I like this' },
] as const

const send = (body: FeedbackIn) => feedback.send({ ...body, page: window.location.hash, trace: snapshot() })

export function FeedbackButton() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" className="nav-btn" onClick={() => setOpen(true)} data-no-trace>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 5h16v11H9l-5 4z" />
        </svg>
        Send feedback
      </button>
      {/* On body, so the dialog sits above the page and not inside the sidebar's layer. */}
      {open && createPortal(<FeedbackDialog onClose={() => setOpen(false)} />, document.body)}
    </>
  )
}

function FeedbackDialog({ onClose }: { onClose: () => void }) {
  const { toast } = useApp()
  const [message, setMessage] = useState('')
  const [tag, setTag] = useState<(typeof TAGS)[number]['id'] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  const submit = () => {
    setBusy(true)
    setError(null)
    send({ kind: 'button', tag, message })
      .then(() => {
        toast('Thank you. Every note is read.')
        onClose()
      })
      .catch((err) => setError(errorText(err)))
      .finally(() => setBusy(false))
  }
  return (
    <div className="modal-bg" onClick={onClose} data-no-trace>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="fb-title" onClick={(e) => e.stopPropagation()}>
        <div className="fb-body">
          <h2 id="fb-title">What's working, and what isn't?</h2>
          <div className="fb-tags" role="group" aria-label="What kind of feedback">
            {TAGS.map((t) => (
              <button key={t.id} type="button" className="btn-sm" aria-pressed={tag === t.id} onClick={() => setTag(tag === t.id ? null : t.id)}>
                {t.label}
              </button>
            ))}
          </div>
          <textarea rows={5} autoFocus maxLength={4000} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="A sentence or two is plenty." aria-label="Your feedback" />
          <p className="help">Sent with the screen you're on, the app version and the last few buttons you pressed, so a problem can be found. Never what you typed elsewhere.</p>
          {error && (
            <p className="error-text small" role="alert">
              {error}
            </p>
          )}
        </div>
        <div className="mfoot">
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn-primary" disabled={busy || !message.trim()} onClick={submit}>
            {busy ? 'Sending…' : 'Send'}
          </button>
        </div>
      </div>
    </div>
  )
}

// How quiet the screen must be before a question shows, and how often to look.
const QUIET_MS = 5000
const FIRST_LOOK_MS = 15000
const LOOK_EVERY_MS = 5 * 60 * 1000
const CALM_EVERY_MS = 3000

function calm(lastActive: number, busy: boolean): boolean {
  if (busy || document.visibilityState !== 'visible') return false
  if (Date.now() - lastActive < QUIET_MS) return false
  // A setup step in progress (UI-2) is a task too.
  if (document.querySelector('.drawer-bg, .modal-bg, .setup-bar')) return false
  const tag = (document.activeElement?.tagName ?? '').toUpperCase()
  return !['INPUT', 'SELECT', 'TEXTAREA'].includes(tag)
}

export function FeedbackNudge() {
  const { runs } = useApp()
  const [due, setDue] = useState<NextPrompt | null>(null)
  const [showing, setShowing] = useState(false)
  const [thumbs, setThumbs] = useState<'up' | 'down' | null>(null)
  const [score, setScore] = useState<number | null>(null)
  const [message, setMessage] = useState('')
  const [done, setDone] = useState(false)
  const lastActive = useRef(Date.now())
  const busy = useRef(false)
  busy.current = searching(runs)

  const look = useCallback(() => {
    if (showing) return
    feedback.next().then(
      (n) => setDue(n.kind ? n : null),
      () => undefined, // a question that cannot be fetched is simply not asked
    )
  }, [showing])

  useEffect(() => {
    const active = () => {
      lastActive.current = Date.now()
    }
    const events = ['pointerdown', 'keydown', 'scroll'] as const
    events.forEach((e) => window.addEventListener(e, active, { passive: true }))
    const first = window.setTimeout(look, FIRST_LOOK_MS)
    const every = window.setInterval(look, LOOK_EVERY_MS)
    window.addEventListener('hashchange', look)
    return () => {
      events.forEach((e) => window.removeEventListener(e, active))
      window.clearTimeout(first)
      window.clearInterval(every)
      window.removeEventListener('hashchange', look)
    }
  }, [look])

  // Wait for a calm moment before showing what is due.
  useEffect(() => {
    if (!due || showing) return
    const t = window.setInterval(() => {
      if (calm(lastActive.current, busy.current)) setShowing(true)
    }, CALM_EVERY_MS)
    return () => window.clearInterval(t)
  }, [due, showing])

  if (!due || !showing || !due.kind) return null
  const kind = due.kind
  const answered = kind === 'moment' ? thumbs !== null : score !== null

  const finish = (body: Partial<FeedbackIn>) => {
    void send({ kind, prompt: due.prompt, ...body }).catch(() => undefined)
    setDone(true)
    window.setTimeout(() => {
      setDue(null)
      setShowing(false)
      setDone(false)
      setThumbs(null)
      setScore(null)
      setMessage('')
    }, 1800)
  }
  const close = () => (answered ? finish({ thumbs, score, message }) : finish({ skipped: true }))

  return (
    <div className="nudge" role="dialog" aria-labelledby="nudge-q" data-no-trace>
      <button type="button" className="nudge-x btn-quiet" aria-label="Close" onClick={close}>
        ×
      </button>
      {done ? (
        <p>Thank you.</p>
      ) : (
        <>
          <p id="nudge-q">
            <b>{due.question}</b>
          </p>
          {kind === 'moment' ? (
            <div className="inline" role="group" aria-label="Your answer">
              <button type="button" className="btn-sm" aria-pressed={thumbs === 'up'} onClick={() => setThumbs('up')} aria-label="Good">
                👍
              </button>
              <button type="button" className="btn-sm" aria-pressed={thumbs === 'down'} onClick={() => setThumbs('down')} aria-label="Not good">
                👎
              </button>
            </div>
          ) : (
            <>
              <div className="nudge-scores" role="group" aria-label="0 is not at all likely, 10 is extremely likely">
                {Array.from({ length: 11 }, (_, i) => (
                  <button key={i} type="button" aria-pressed={score === i} onClick={() => setScore(i)}>
                    {i}
                  </button>
                ))}
              </div>
              <div className="nudge-ends help">
                <span>Not likely</span>
                <span>Very likely</span>
              </div>
            </>
          )}
          {answered && (
            <>
              <textarea rows={2} maxLength={4000} value={message} onChange={(e) => setMessage(e.target.value)} placeholder={kind === 'checkin' ? 'What is the main reason? (optional)' : 'Anything to add? (optional)'} aria-label="Anything to add" />
              <div className="inline">
                <button type="button" className="btn-primary btn-sm" onClick={() => finish({ thumbs, score, message })}>
                  Send
                </button>
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}
