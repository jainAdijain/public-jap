// Cloudflare Email Worker for JAP's code domain (TEN-9, IDEA-16 route B).
//
// Cloudflare Email Routing on the code domain (for example codes.tutorial.monster) hands every
// message sent to jap+<token>@ there to this Worker: one routing rule for jap@ with the action
// "Send to a Worker", and Subaddressing turned on so the +<token> part matches that rule and
// is kept in message.to. (A catch-all rule works on the apex domain only.) The Worker posts the message, exactly as it arrived, to JAP's /api/inbound/email with the
// shared secret in X-JAP-Inbound. JAP reads it with Python's own mail parser, finds the
// account by the token, and either parks a job site's security code on the application that
// is waiting for it, or keeps Gmail's forwarding confirmation for that account's Settings.
//
// No library and no build step: paste this file into a Worker in the Cloudflare dashboard.
// It needs two settings on the Worker (Settings > Variables and Secrets):
//   JAP_URL              the site, e.g. https://jappilot.tutorial.monster (a plain variable)
//   JAP_INBOUND_SECRET   the same value as JAP_INBOUND_SECRET in JAP's env file (a secret)
//
// Nothing is stored here and nothing about a message is logged but the answer's status.
// Mail JAP does not want (a stranger's address, no code in it) is dropped quietly rather
// than bounced, so spam to random addresses on the domain never bounces back to anyone.

const MAX_BYTES = 2_000_000 // JAP's own limit on what it reads

export default {
  async email(message, env, ctx) {
    if (!env.JAP_URL || !env.JAP_INBOUND_SECRET) {
      console.log("JAP_URL or JAP_INBOUND_SECRET is not set on this Worker")
      return
    }
    if (message.rawSize > MAX_BYTES) {
      console.log(`dropped: ${message.rawSize} bytes is over the limit`)
      return
    }
    const raw = await new Response(message.raw).text()
    const resp = await fetch(new URL("/api/inbound/email", env.JAP_URL), {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "x-jap-inbound": env.JAP_INBOUND_SECRET,
      },
      body: JSON.stringify({ to: message.to, raw }),
    })
    console.log(`JAP answered ${resp.status}`)
  },
}
