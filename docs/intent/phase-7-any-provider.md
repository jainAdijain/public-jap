# Phase 7: any AI provider

The detailed plan for Phase 7 in [plan.md](plan.md). It was agreed with Aditya on 29 Nov 2026
(decision 35), and this page is updated as each PR lands. If this page and the code disagree,
the code and [traceability.md](../behaviour/traceability.md) say what is built, and this page is
fixed.

**Goal.** An invited user brings an API key from any provider and picks the models that read and
write for them. A stronger writing model gives better answers and cover letters, paid for with
their own money.

**What stays the same.** Personal data is removed before anything leaves JAP (PRIV-1). Replies
are still checked against the expected format. `backend/llm/client.py` is still the only file
that talks to a model (PRIV-2). A key is still sealed and only its last four characters are
shown (BILL-3).

**Not in it.** Claude Pro, ChatGPT Plus, Devin and other subscriptions. They are not API keys,
and their terms don't let a service like JAP sign in with them (IDEA-25).

## Progress

| PR | What it builds | Requirements | State |
| --- | --- | --- | --- |
| 1 | The OpenRouter key is checked before it is saved; reading and writing models are picked from that key's own list; every model call records that the guard ran | BILL-3 (widened), BILL-7, PRIV-4 | Done, v0.27.0 (PR 27) |
| 2 | A provider registry and the OpenAI-style adapter: OpenAI, Gemini and xAI on by default; DeepSeek, Mistral, Groq, Together and Other built but off until the admin lists them. Each has its own key check and model list, plus a Test button | BILL-8 | Done, v0.28.0 |
| 3 | The Anthropic adapter: the Messages format, with the reply held to the schema by structured outputs (not a forced tool call, which current Claude models refuse); on by default | BILL-8 (widened) | Done, v0.29.0 |
| 4 | Admin controls (allow or block providers and models per account or for everyone, with a message the account sees) and a guard panel on Health | BILL-9, PRIV-4 (widened) | Done, v0.30.0 |

Phase 7 closes when every requirement it delivers is Proved, a key from at least three providers
has been tried by hand on live, and Aditya agrees.

**Done, 30 Nov 2026.** Aditya closed it with every requirement Proved against stand-ins and
running on live (v0.30.1). The hand test with real keys was not done, because he has no keys
from other providers: no own-key check or adapter has yet spoken to a real OpenRouter, OpenAI,
Gemini, xAI or Anthropic endpoint, and the first invited user who brings one is that test. Watch Health and the log for
a provider's first real calls.

## What the user sees

The card under **Settings > Your plan** has four steps, all built since v0.28.0.

1. **Pick a provider.** The list holds every provider JAP has an adapter for. Nobody can list
   every provider in the world, so the last entry is **Other**. Almost every provider today
   accepts the OpenAI-style request format, so Other takes the provider's address and a key and
   works the same way. A provider that accepts neither format needs an adapter written first.
2. **Paste the key. JAP checks it before saving.** Save first asks the provider about the key,
   using a call that runs no model and costs nothing. Only a key that passes is sealed and
   stored. Otherwise nothing is saved and the box says why: "OpenRouter says this key is not
   valid", "This key has no credit left", or "Couldn't reach OpenRouter to check this key". (Built.)
3. **Pick two models from the provider's own list.** Once the key passes, JAP fetches that
   provider's model list with the key and fills two dropdowns, with prices. Only models that can
   return the structured answers JAP needs are listed. The **reading** model pulls facts out of
   job descriptions and resumes, so a cheap, fast one is fine. The **writing** model drafts
   answers and cover letters, which is where quality shows. Each choice is checked against the
   list when it is saved. If the provider later drops a model, the card asks the user to pick
   again, and JAP's default is used meanwhile. (Built.)
4. **Test.** One tiny request with no personal data checks that the chosen writing model really
   returns the JSON JAP needs. (Built.)

## Design

**The registry** (`backend/llm/providers.py`, built in PR 2) is plain data that describes each
provider. Which ones are on by default follows the privacy promise (decision 36):

| Provider | On by default? | Why (API terms, read 29 Nov 2026) | Structured JSON |
| --- | --- | --- | --- |
| OpenRouter | Yes | JAP asks it only for providers that do not collect data | Schema |
| OpenAI | Yes | API data is not used for training unless the customer opts in | Schema |
| Google Gemini | Yes | The paid tier is not used to improve Google's products; the card says to use a billed project | Schema |
| xAI | Yes | "never trains on your API inputs or outputs without your explicit permission" | Schema |
| DeepSeek | No | The terms do not say either way | JSON mode, schema in the prompt |
| Mistral | No | Pay-as-you-go training is an opt-out | Schema |
| Groq, Together | No | Not checked yet | JSON mode, schema in the prompt |
| Anthropic | Yes (PR 3) | Its commercial terms do not train on API inputs or outputs by default | Schema, through structured outputs (`output_config.format`) |
| Other | No | JAP cannot check an unknown provider's terms | JSON mode, schema in the prompt |

The admin turns on any of the "No" rows by listing it in `JAP_AI_PROVIDERS`, which is the
admin saying its terms are acceptable. Each row also carries suggested reading and writing
models, the page to get a key, and a note the card shows.

**Two adapters, still one file.** `client.py` holds the OpenAI-style adapter, with the address
as a parameter, and one for Anthropic's Messages API (built in PR 3): the key goes in
`x-api-key` with the API version, the system prompt on its own, and the schema as a structured
output. A forced tool call was the plan, but Claude's current models answer it with a 400, and
they refuse `temperature` too (decision 37). They also always think before answering, and the
thinking counts against the token cap, so Anthropic calls get at least 16,000 tokens. The
schema is sent without the keywords Anthropic does not take (lengths, ranges, patterns), which
`call.py` still checks on the reply. Plain httpx, not Anthropic's SDK, like every other
provider. `tests/test_isolation.py` grows to cover every provider's
address.

**Getting JSON back.** `call.py` already accepts JSON wrapped in a code fence and retries once.
Where a provider can't enforce a schema, the adapter puts the schema in the system prompt and
relies on that check. This is why a provider is only offered once its tests pass.

**Models.** `call.py` uses the account's model for the slot (`extract` or `write`), falling back
to `JAP_MODEL_EXTRACT` / `JAP_MODEL_WRITE`. The choice sits on the key's own `user_secret` row,
so it never runs on JAP's key or the admin's credit. Shared work (reading job descriptions for
everyone) stays on the admin's provider and models.

**Cost.** Only OpenRouter reports what a call cost. Other providers' calls are logged with tokens
and no cost, and the card points to the provider's own dashboard: a price table of every
provider's models would go stale within weeks, and it is the person's own money, outside JAP's
budgets either way (decision 36).

**Safety, checked on every call** (PRIV-4). Redaction and the personal-data guard run in
`call.py` before any adapter, and that is enforced, not trusted:

- **By the code's shape** (built). `client.chat()` takes only a `GuardedBody`, which only
  `llm.redact.guarded()` can make, after the guard passes. Code that hands it a plain request is
  refused at run time and by mypy.
- **On the record** (built). Every `llm_call` row stores `guarded`, `redactions` and `provider`.
- **In tests and on screen.** One test per provider sends a resume full of names, emails and
  phone numbers through every adapter, and fails if any of it reaches the fake provider (built
  for every provider, Anthropic included). Health shows guard passes and blocks per provider for the last 7 days (built in PR 4).

The Other address is checked like any outside URL (no private or local addresses, the IDEA-13
check), so nobody can point JAP's server at its own network. Keys are never logged, and provider
error messages are scrubbed before they reach logs or the screen.

**Admin controls** (built in PR 4, `backend/llm/rules.py`, Settings > AI providers). The admin
allows or blocks a provider, or one of its models, for one account or for everyone, with a note.
A blocked provider shows greyed out in that user's list, with "OpenAI is blocked on this account
by the admin: <note>." If the admin blocks a provider or model that a user already uses, that
user's AI stops with the same sentence on Settings, on Jobs and at the step itself, rather than
failing quietly or moving onto JAP's key. One account's rule wins over everyone's, so a provider
can be blocked for all and allowed for one person; an allow also offers a provider that
`JAP_AI_PROVIDERS` leaves off, without a restart. The rules bind only work on a person's own key
(decision 38). Health shows, per provider over the last 7 days, the calls that passed the guard
and the ones it stopped (`jap_guard_counts`, numbers only).

**Privacy promise.** The "no logging or training" promise stays. OpenRouter keeps asking for
providers that don't collect data, and a direct provider is offered only where its API terms
already say it does not train on API data. Aditya may revisit this later.

## Risks

- **Weak or unusual models.** A cheap model, or one behind Other, may fail to return the JSON JAP
  needs. That step then stops with a clear message instead of giving a bad answer.
- **Cost is an estimate** outside OpenRouter, and the price table goes stale.
- **More kinds of failure.** Each provider has its own errors. Each adapter maps them to JAP's
  existing three: a bad key, no credit, or try again.

## Decisions (29 Nov 2026)

- A new phase, Phase 7, started now; Phase 6 was split into 6a (done) and 6b (1.0.0).
- Providers: open to any. Known providers get an adapter, plus Other for anything OpenAI-compatible.
- The privacy promise is kept as it is.
- The admin can lock providers and models per account, and the account is told.
