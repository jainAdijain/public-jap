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
| 2 | A provider registry and the OpenAI-style adapter: OpenAI, DeepSeek, Gemini, Mistral, Groq, Together, xAI, and Other. Each gets its own key check, model list and price table | written when built | Next |
| 3 | The Anthropic adapter: the Messages format, with JSON through a forced tool call | written when built | Planned |
| 4 | Admin controls (allow or block providers and models per account or for everyone, with a message the account sees) and a guard panel on Health | written when built | Planned |

Phase 7 closes when every requirement it delivers is Proved, a key from at least three providers
has been tried by hand on live, and Aditya agrees.

## What the user sees

The card under **Settings > Your plan** has four steps. Steps 2 to 4 are built for OpenRouter
since v0.27.0.

1. **Pick a provider.** The list holds every provider JAP has an adapter for. Nobody can list
   every provider in the world, so the last entry is **Other**. Almost every provider today
   accepts the OpenAI-style request format, so Other takes the provider's address and a key and
   works the same way. A provider that accepts neither format needs an adapter written first.
   (PR 2; today the card is OpenRouter only.)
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
   returns the JSON JAP needs. (PR 2.)

## Design

**The registry** (`backend/llm/providers.py`, PR 2) is plain data that describes each provider:

| Provider | Request format | Reports cost? | Structured JSON |
| --- | --- | --- | --- |
| OpenRouter | OpenAI-style | Yes | Yes |
| OpenAI | OpenAI-style | No, price table | Yes (json_schema) |
| DeepSeek | OpenAI-style | No, price table | JSON mode; schema in the prompt |
| Google Gemini | OpenAI-style (compatible endpoint) | No, price table | Yes |
| Mistral, Groq, Together, xAI | OpenAI-style | No, price table | Varies by model |
| Anthropic | Anthropic Messages (PR 3) | No, price table | Through a forced tool call |
| Other | OpenAI-style, the address the user gives | No | Best effort, marked untested |

Each row also carries default reading and writing models, the page to buy a key, and a link to
the provider's data policy. These capabilities are written from memory here, so they must be
checked against each provider's own docs when the registry is built.

**Two adapters, still one file.** `client.py` holds the OpenAI-style adapter, with the address
as a parameter, and one for Anthropic. `tests/test_isolation.py` grows to cover every provider's
address.

**Getting JSON back.** `call.py` already accepts JSON wrapped in a code fence and retries once.
Where a provider can't enforce a schema, the adapter puts the schema in the system prompt and
relies on that check. This is why a provider is only offered once its tests pass.

**Models.** `call.py` uses the account's model for the slot (`extract` or `write`), falling back
to `JAP_MODEL_EXTRACT` / `JAP_MODEL_WRITE`. The choice sits on the key's own `user_secret` row,
so it never runs on JAP's key or the admin's credit. Shared work (reading job descriptions for
everyone) stays on the admin's provider and models.

**Cost.** Use the provider's reported cost where there is one; otherwise tokens times the price
table, shown as "about". An unknown model is logged with no cost. Either way it is the user's
own money, outside JAP's budgets.

**Safety, checked on every call** (PRIV-4). Redaction and the personal-data guard run in
`call.py` before any adapter, and that is enforced, not trusted:

- **By the code's shape** (built). `client.chat()` takes only a `GuardedBody`, which only
  `llm.redact.guarded()` can make, after the guard passes. Code that hands it a plain request is
  refused at run time and by mypy.
- **On the record** (built). Every `llm_call` row stores `guarded` and `redactions`. PR 2 adds
  `provider`.
- **In tests and on screen.** One test per provider sends a resume full of names, emails and
  phone numbers through every adapter, and fails if any of it reaches the fake provider (PR 2
  and 3). Health shows guard passes and blocks per provider for the last 7 days (PR 4).

The Other address is checked like any outside URL (no private or local addresses, the IDEA-13
check), so nobody can point JAP's server at its own network. Keys are never logged, and provider
error messages are scrubbed before they reach logs or the screen.

**Admin controls** (PR 4). The admin can allow or block providers and models, for one account or
for everyone. A blocked provider shows greyed out in that user's list, with "Blocked on this
account by the admin" and an optional note from the admin. If the admin blocks a provider that a
user already uses, that user's AI stops, with the same message on Jobs and Settings rather than
failing quietly.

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
