/**
 * The trace that goes with a tester's feedback (Phase 8: FB-4): the last few things this
 * browser did, so the admin can see what happened just before someone wrote "it broke".
 *
 * Three kinds of step, and nothing else: a screen opened (its name, never what follows it in
 * the address), a button or link pressed (its label, cut short), and an API call (the method,
 * the route with every id replaced, and the status, plus the request id when it failed; a
 * read that worked is left out, being the screen loading rather than something done). Never
 * what anyone typed, never a query string, never an id. It lives only in this tab's memory and
 * leaves only inside a feedback entry, where the server scrubs it again
 * (backend/pipeline/feedback.py). Anything inside [data-no-trace] is not recorded at all.
 */

export type TraceStep = { at: string; kind: 'view' | 'click' | 'api'; what: string; status?: number; rid?: string }

const MAX = 20
const steps: TraceStep[] = []

const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi

/** An API path as a route: no query, no ids. */
export function route(path: string): string {
  return path.split('?')[0].replace(UUID, '{id}').replace(/\/\d+(?=\/|$)/g, '/{n}')
}

function push(step: Omit<TraceStep, 'at'>) {
  steps.push({ at: new Date().toISOString(), ...step })
  if (steps.length > MAX) steps.splice(0, steps.length - MAX)
}

export function traceApi(method: string, path: string, status: number, rid: string | null) {
  if (path.startsWith('/api/feedback')) return // asking about feedback is not something the person did
  // A read that worked is the screen loading or polling, not a step: it would push the
  // person's own presses out of the trace. Changes, and anything that failed, are kept.
  if (method.toUpperCase() === 'GET' && status < 400) return
  push({ kind: 'api', what: `${method.toUpperCase()} ${route(path)}`, status, ...(status >= 400 && rid ? { rid } : {}) })
}

export function traceView(hash: string) {
  push({ kind: 'view', what: hash.replace(/^#/, '').split(/[?&/]/)[0] || 'jobs' })
}

/** The steps so far, oldest first. */
export const snapshot = (): TraceStep[] => steps.slice()

let installed = false

/** Start recording screens and presses. Called once, when the signed-in app first shows. */
export function installTrace() {
  if (installed) return
  installed = true
  traceView(window.location.hash)
  window.addEventListener('hashchange', () => traceView(window.location.hash))
  document.addEventListener(
    'click',
    (e) => {
      const el = (e.target as Element | null)?.closest?.('button, a, [role="button"], [role="tab"]')
      if (!el || el.closest('[data-no-trace]')) return
      const label = (el.getAttribute('aria-label') || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40)
      // A label that is an address, a link or a number run is a person's data, not a button name.
      if (label && !/@|https?:|www\.|\d{5,}/i.test(label)) push({ kind: 'click', what: label })
    },
    true,
  )
}
