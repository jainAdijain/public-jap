/**
 * The console's Duplicates page (AUTH-14, PRD 1.7, D5). Listings are shared, so a decision here
 * changes everyone's list (S7) and is remembered on later searches:
 *
 * - Possible duplicates: borderline pairs JAP was not sure of, to merge or keep apart.
 * - Joined jobs: listings JAP made from more than one posting, each posting with Not the same
 *   job. That button used to sit in a job's drawer on Jobs, for the admin only.
 */
import { useCallback, useEffect, useState } from 'react'

import { admin, type Duplicate, type Joined } from '../api/client'
import { useApp } from '../appContext'
import { atsLabel, errorText, plural } from '../format'

export default function DuplicatesPage() {
  const { toast } = useApp()
  const [pairs, setPairs] = useState<Duplicate[] | null>(null)
  const [joined, setJoined] = useState<Joined[] | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => {
    Promise.all([admin.duplicates(), admin.joined()]).then(
      ([p, j]) => {
        setPairs(p)
        setJoined(j)
        setFailed(null)
      },
      (err) => setFailed(errorText(err)),
    )
  }, [])
  useEffect(load, [load])
  const act = async (fn: () => Promise<unknown>, done: string) => {
    setBusy(true)
    try {
      await fn()
      toast(done)
      load()
    } catch (err) {
      toast({ text: errorText(err), bad: true })
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1>Duplicates</h1>
          <p>JAP joins the same job posted on several boards into one. Settle the pairs it was not sure of, and undo a join it got wrong. Every change applies to everyone's list.</p>
        </div>
      </div>
      {failed && <p className="note-box bad">{failed}</p>}
      <div className="card">
        <h2>Possible duplicates {pairs ? `(${pairs.length})` : ''}</h2>
        {pairs && pairs.length === 0 && <p className="muted small">None waiting. JAP settles most pairs on its own.</p>}
        {pairs?.map((d) => (
          <div key={d.id} className="dup-row">
            <div style={{ minWidth: 0 }}>
              <b>{d.company}</b>
              <div className="small">
                {d.a.title} <span className="muted">({d.a.platforms.map(atsLabel).join(', ')})</span>
              </div>
              <div className="small">
                {d.b.title} <span className="muted">({d.b.platforms.map(atsLabel).join(', ')})</span>
              </div>
              <div className="muted small">
                Titles {Math.round(d.title_similarity * 100)}% alike, descriptions {Math.round(d.description_similarity * 100)}%
              </div>
            </div>
            <div className="inline">
              <button type="button" className="btn-sm" disabled={busy} onClick={() => void act(() => admin.decide(d.id, 'merged'), 'Merged into one job.')}>
                Same job
              </button>
              <button type="button" className="btn-sm" disabled={busy} onClick={() => void act(() => admin.decide(d.id, 'kept_apart'), 'Kept as two jobs.')}>
                Not the same
              </button>
            </div>
          </div>
        ))}
      </div>
      <div className="card">
        <h2>Joined jobs {joined ? `(${joined.length})` : ''}</h2>
        <p className="muted small">The newest jobs JAP made from more than one posting. Not the same job makes that posting a job of its own.</p>
        {joined && joined.length === 0 && <p className="muted small">No job is joined from more than one posting.</p>}
        {joined?.map((j) => (
          <div key={j.listing_id} className="dup-row">
            <div style={{ minWidth: 0 }}>
              <b>{j.title}</b> <span className="muted">· {j.company} · {plural(j.postings.length, 'posting')}</span>
              {j.postings.map((p) => (
                <div key={p.posting_id} className="inline small">
                  <a href={p.url} target="_blank" rel="noreferrer">
                    {atsLabel(p.source)}
                  </a>
                  <span>{p.title === j.title ? 'same title' : p.title}</span>
                  <button
                    type="button"
                    className="btn-link"
                    disabled={busy}
                    title="JAP joined these by mistake: make this posting a job of its own, for everyone (remembered on later searches)"
                    onClick={() => void act(() => admin.split(p.posting_id), 'Split out as a job of its own.')}
                  >
                    Not the same job
                  </button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}
