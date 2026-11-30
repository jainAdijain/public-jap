/**
 * The first-time setup walkthrough (UI-2, Phase 8, decision 41).
 *
 * SetupCard sits at the top of Jobs for a new account and lists the one flow that makes JAP
 * useful: resume, skills, job titles, a company, then the first search. Each step is ticked
 * from the account's own data (GET /api/setup), so it resumes on any device and a step done
 * some other way counts. A step opens its screen at #<view>?setup=<step>.
 *
 * SetupBar is the slim line at the top of that screen while a step is open: which step this
 * is, and the way back to the card. It also scrolls to the section the step is about and
 * lights it up for a moment. While it shows, the feedback pop-up waits (Feedback.tsx calm).
 *
 * Skip setup puts the card away for good, on the server. The × only hides it in this tab
 * until the next sign-in. Once every step is done the card says so and is put away as done,
 * which is when the one "Was setting up clear?" question becomes due (pipeline/feedback.py).
 */
import { useCallback, useEffect, useRef, useState } from 'react'

import { setup, type SetupState, type SetupStep } from '../api/client'
import { searching, useApp } from '../appContext'
import { useAuth } from '../authContext'
import { plural } from '../format'
import type { View } from '../nav'

type Step = { key: SetupStep; title: string; view: View }

// Each step's section carries data-setup="<key>" on its screen.
const STEPS: Step[] = [
  { key: 'resume', title: 'Upload your resume', view: 'profile' },
  { key: 'skills', title: 'Check your skills', view: 'prefs' },
  { key: 'roles', title: 'Add job titles and locations', view: 'prefs' },
  { key: 'company', title: 'Follow a company', view: 'prefs' },
  { key: 'search', title: 'Save and find your first jobs', view: 'prefs' },
]

const HIDDEN_KEY = 'jap.setup.hidden'
const hiddenFor = (): string | null => {
  try {
    return window.sessionStorage.getItem(HIDDEN_KEY)
  } catch {
    return null
  }
}

/** Where a step opens: the skills found in a fresh resume are chosen on Profile, by hand on Job preferences. */
const viewOf = (step: Step, skillsOnProfile: boolean): View => (step.key === 'skills' && skillsOnProfile ? 'profile' : step.view)

const openStep = (view: View, step: SetupStep) => {
  window.location.hash = `${view}?setup=${step}`
}

export function SetupCard() {
  const { profile, resume, runs, summary, tick } = useApp()
  const { user } = useAuth()
  const [state, setState] = useState<SetupState | null>(null)
  const [hidden, setHidden] = useState(() => hiddenFor() === user.id)
  const [finished, setFinished] = useState(false)
  const ending = useRef(false)
  const busy = searching(runs)
  const lastRun = runs?.last?.id

  const load = useCallback((signal?: AbortSignal) => {
    setup.get(signal).then(setState, () => undefined) // no card is better than a broken one
  }, [])
  // Read again whenever the app refreshes or a search starts or ends.
  useEffect(() => {
    const ctl = new AbortController()
    load(ctl.signal)
    return () => ctl.abort()
  }, [load, tick, busy, lastRun])

  const allDone = !!state && Object.values(state.steps).every(Boolean)
  useEffect(() => {
    if (!state?.show || !allDone || ending.current) return
    ending.current = true
    setFinished(true)
    setup.end('done').catch(() => {
      ending.current = false
    })
  }, [state, allDone])

  if (user.is_admin || !state || hidden || (!state.show && !finished)) return null

  const close = () => {
    try {
      window.sessionStorage.setItem(HIDDEN_KEY, user.id)
    } catch {
      // private window: hidden for this page view only
    }
    setHidden(true)
  }

  if (finished) {
    const fits = summary?.totals.listings ?? 0
    return (
      <div className="setup" role="status">
        <div className="setup-head">
          <b>You&apos;re set up.</b>
          <button type="button" className="btn-quiet setup-x" aria-label="Close" onClick={() => setFinished(false)}>
            ×
          </button>
        </div>
        <p>
          {fits > 0 ? `${plural(fits, 'job fits', 'jobs fit')} your preferences so far.` : 'No jobs fit yet. Try more job titles or locations, or another company.'} JAP searches again whenever you save Job preferences, and every day if you turn on the daily search in Settings.
        </p>
      </div>
    )
  }

  const ai = profile?.ai_source !== 'none'
  const done = STEPS.filter((s) => state.steps[s.key]).length
  const next = STEPS.find((s) => !state.steps[s.key])
  const skillsOnProfile = ai && !!resume && resume.status === 'parsed' && !resume.accepted_at && resume.suggested_skills.length > 0
  const oneCompany = profile?.plan.boards === 1

  const help: Record<SetupStep, string> = {
    resume: ai
      ? 'PDF or Word. JAP reads your skills from it and attaches it to every application.'
      : "PDF or Word. It's attached to every application. Without AI, JAP can't read skills from it, so you'll add them by hand next.",
    skills: skillsOnProfile
      ? 'Choose which skills found in your resume are required or nice to have, then press Use these skills.'
      : 'Add your main skills under Required. Skills never hide a job: they show how well each one fits you.',
    roles: 'The job titles you want, like Platform Engineer, and the cities you would work in, or remote. A job shows when its title and location fit.',
    company: oneCompany
      ? 'Your plan follows 1 company, so pick the one you want most. Paste its careers page link or type its name.'
      : 'Paste a careers page link or type a company name. Greenhouse, Lever and Ashby are supported.',
    search: busy
      ? 'Searching for jobs now. This usually takes a minute or two.'
      : 'Optional: hide companies or words in a title you never want. Then press Save changes, or Find new jobs on this screen, and wait for the first search to finish.',
  }
  const action: Record<SetupStep, string> = {
    resume: 'Upload resume',
    skills: 'Check skills',
    roles: 'Add job titles',
    company: 'Follow a company',
    search: 'Open Job preferences',
  }

  return (
    <section className="setup" aria-labelledby="setup-title">
      <div className="setup-head">
        <b id="setup-title">Set up your job search</b>
        <span className="muted small">
          {done} of {STEPS.length} done
        </span>
        <button type="button" className="btn-quiet setup-x" aria-label="Hide setup until next time" title="Hide until next time" onClick={close}>
          ×
        </button>
      </div>
      <ol className="setup-steps">
        {STEPS.map((s, i) => {
          const ok = state.steps[s.key]
          const current = s === next
          const to = viewOf(s, skillsOnProfile)
          return (
            <li key={s.key} className={ok ? 'done' : current ? 'current' : undefined}>
              <span className="setup-dot" aria-hidden="true">
                {ok ? '✓' : i + 1}
              </span>
              <div>
                <button type="button" className="btn-link" onClick={() => openStep(to, s.key)}>
                  {s.title}
                </button>
                {ok && <span className="sr-only"> (done)</span>}
                {current && (
                  <>
                    <p className="muted small">{help[s.key]}</p>
                    {!(s.key === 'search' && busy) && (
                      <button type="button" className="btn-primary btn-sm" onClick={() => openStep(to, s.key)}>
                        {action[s.key]}
                      </button>
                    )}
                  </>
                )}
              </div>
            </li>
          )
        })}
      </ol>
      <div className="setup-foot">
        <button
          type="button"
          className="btn-link muted small"
          onClick={() => {
            setup.end('skipped').then(setState, () => undefined)
          }}
        >
          Skip setup, I&apos;ll find my way
        </button>
      </div>
    </section>
  )
}

/** The step this screen was opened for, from #<view>?setup=<step>. */
function stepInHash(): SetupStep | null {
  const q = window.location.hash.split('?')[1]
  const key = q ? new URLSearchParams(q).get('setup') : null
  return STEPS.find((s) => s.key === key)?.key ?? null
}

export function SetupBar() {
  const [anchor, setAnchor] = useState<string | null>(stepInHash)
  useEffect(() => {
    const onHash = () => setAnchor(stepInHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  // Bring the step's section into view and light it up for a moment.
  useEffect(() => {
    if (!anchor) return
    let lit: Element | null = null
    const t = window.setTimeout(() => {
      lit = document.querySelector(`[data-setup="${anchor}"]`)
      if (!lit) return
      lit.scrollIntoView({ behavior: 'smooth', block: 'start' })
      lit.classList.add('setup-flash')
    }, 80)
    const off = window.setTimeout(() => lit?.classList.remove('setup-flash'), 2600)
    return () => {
      window.clearTimeout(t)
      window.clearTimeout(off)
      lit?.classList.remove('setup-flash')
    }
  }, [anchor])
  if (!anchor) return null
  const n = STEPS.findIndex((s) => s.key === anchor)
  return (
    <div className="setup-bar" role="status">
      <span>
        <b>
          Setup, step {n + 1} of {STEPS.length}:
        </b>{' '}
        {STEPS[n].title}
      </span>
      <button type="button" className="btn-sm" onClick={() => (window.location.hash = 'jobs')}>
        Back to setup
      </button>
    </div>
  )
}
