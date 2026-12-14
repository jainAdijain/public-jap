// The front door (UI-5): what a signed-out visitor sees at the site's address before Sign in.
// It says what JAP does in plain words and asks for an invite by email, because live is
// invite-only (decision 35). Every claim here is something JAP does today; the tests in
// test_landing.py tie the wording to the README sections that say so. Light only for now, by
// Aditya's choice (decision 50): `.landing` sets the light tokens whatever the device says.
// It is also at /welcome for anyone, signed in or not, where the top button opens JAP instead.

export const INVITE_ADDRESS = 'jap-admin@tutorial.monster'
const INVITE_HREF = `mailto:${INVITE_ADDRESS}?subject=${encodeURIComponent('Invite request for JAP')}`

const FEATURES: { title: string; text: string; icon: string }[] = [
  {
    title: 'Follow the companies you want',
    text: "Paste a careers link or type a company's name. JAP reads its board on Greenhouse, Lever, Ashby, Workable, SmartRecruiters or Recruitee.",
    icon: 'M4 21V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16M9 8h6M9 12h6M9 16h3',
  },
  {
    title: 'See only the jobs that fit',
    text: 'Choose job titles, locations and remote or office. Each job shows how many of your skills it asks for.',
    icon: 'M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0zM20 20l-3.5-3.5',
  },
  {
    title: 'Spend less time applying',
    text: 'JAP fills in each application form for you with your details, your resume and your saved answers, so you stop typing the same things into every form.',
    icon: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM12 7v5l3 2',
  },
  {
    title: 'Answer once, reused next time',
    text: 'When a form asks something only you can answer, JAP asks you and saves your answer. The next form with the same question gets it filled in.',
    icon: 'M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8 8h8M8 12h8M8 16h5',
  },
  {
    title: 'You stay in charge',
    text: 'Every answer is shown and you can change it, and nothing is sent until you approve. JAP never solves a CAPTCHA: when a form has one, you finish that application yourself.',
    icon: 'm4 12 5 5L20 6',
  },
]

// The Jobs preview is a picture of the product, not data: made-up roles and companies, said so
// on the card. The statuses and their colours are the ones the Jobs screen uses.
const EXAMPLE_JOBS: { role: string; where: string; skills: string; status: string; tone: string }[] = [
  { role: 'Backend Engineer', where: 'Example Co · via Greenhouse', skills: '3 of 3 required', status: 'Ready to send', tone: 'ready' },
  { role: 'Platform Engineer', where: 'Sample Labs · via Lever', skills: '2 of 3 required', status: 'Needs you', tone: 'you' },
  { role: 'Software Engineer II', where: 'Demo Inc · via Ashby', skills: '3 of 3 required', status: 'Sent', tone: 'sent' },
  { role: 'Data Engineer', where: 'Acme · via Workable', skills: '2 of 3 required', status: 'New', tone: 'new' },
]

export default function LandingPage({ onSignIn, signedIn = false }: { onSignIn: () => void; signedIn?: boolean }) {
  return (
    <div className="landing">
      <div className="landing-band">
        <header className="landing-top">
          <span className="landing-brand">
            <img src="/favicon.svg" alt="" width="32" height="32" />
            JAP
          </span>
          <button type="button" className="landing-signin" onClick={onSignIn}>
            {signedIn ? 'Open JAP' : 'Sign in'}
          </button>
        </header>
        <section className="landing-hero">
          <div>
            <h1>Jobs from the companies you care about, with the applications ready for you to review.</h1>
            <p className="landing-lead">
              JAP watches the job boards of the companies you follow, lists the jobs that fit you, and fills in the
              application forms. Nothing is sent until you say so.
            </p>
            <a className="btn btn-primary landing-cta" href={INVITE_HREF}>
              Request an invite
            </a>
            <p className="landing-small">Invite-only for now: {INVITE_ADDRESS}</p>
          </div>
          <div className="landing-peek" aria-label="An example of the Jobs screen">
            <div className="landing-peek-head">
              <b>Jobs</b>
              <span className="muted">An example, not real jobs</span>
            </div>
            {EXAMPLE_JOBS.map((j) => (
              <div className="landing-peek-row" key={j.role}>
                <div>
                  <b>{j.role}</b>
                  <span className="muted">{j.where}</span>
                </div>
                <span className="muted landing-skills">{j.skills}</span>
                <span className={`landing-pill ${j.tone}`}>{j.status}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
      <section className="landing-features">
        {FEATURES.map((f) => (
          <div key={f.title}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d={f.icon} />
            </svg>
            <h2>{f.title}</h2>
            <p className="muted">{f.text}</p>
          </div>
        ))}
      </section>
      <footer className="landing-foot">
        <p className="muted">
          Your workspace is private to you. Your name, email and phone are never sent to an AI model, and you can
          download or delete your data at any time.
        </p>
        <a className="btn" href={INVITE_HREF}>
          Email for an invite
        </a>
      </footer>
    </div>
  )
}
