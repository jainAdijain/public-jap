"""The AI providers an account can bring its own key for (Phase 7, PR 2: BILL-8).

Plain data, no network: llm/client.py is still the only file that sends anything to a
provider (PRIV-2, tests/test_isolation.py), and it reads the address and the request shape
from here. Each entry says how to talk to the provider, how to check a key without running a
model, and whether the provider can hold a reply to a JSON schema.

**The privacy promise decides what is on by default** (decision 36). JAP tells people their
prompts go only where they are not logged for training. OpenRouter is asked for that on every
call (`provider.data_collection = deny`). A direct provider is on by default only where its
own API terms say it does not train on API data, as read on 29 Nov 2026:

- OpenAI: API data is not used for training unless the customer opts in.
- Anthropic (PR 3): its commercial terms do not train on API inputs or outputs by default.
- Google Gemini: the paid tier is not used to improve Google's products; the unpaid tier is.
  So it is on, and the card says a key must be on a project with billing turned on.
- xAI: "never trains on your API inputs or outputs without your explicit permission".

The rest are here, written and tested, but **off** until the admin lists them in
JAP_AI_PROVIDERS, because their terms either train by default (Mistral's pay-as-you-go is an
opt-out) or were not settled (DeepSeek, Groq, Together), and Other cannot be checked at all.
Turning one on is the admin's statement that its terms are acceptable.

Anthropic is the one provider with its own request shape (`api = "anthropic"`, the Messages
API); llm/client.py has an adapter for it beside the OpenAI-style one.

Model ids are the provider's own. The defaults are suggestions, each provider's general
models as known on 29 Nov 2026: one is picked for the person only when the provider lists it
for their key (api/profile.py), and otherwise they choose, so a renamed model never fails a
search unseen.
"""

from dataclasses import dataclass
from typing import Literal

SchemaMode = Literal["json_schema", "json_object"]
# The request shape: OpenAI-style chat completions, or Anthropic's Messages API (PR 3).
Api = Literal["openai", "anthropic"]


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    # The OpenAI-style API root (".../v1"), or "" for OpenRouter (llm/client.py holds its
    # address) and for Other (the person gives it).
    base_url: str
    # Where the person gets a key, shown on the card.
    key_url: str
    # json_schema: the provider holds the reply to the schema. json_object: it promises JSON
    # only, so the schema goes in the system prompt and llm/call.py validates the reply.
    schema_mode: SchemaMode
    default_extract: str
    default_write: str
    # On unless the admin's JAP_AI_PROVIDERS says otherwise (see the docstring).
    default_on: bool
    # A sentence the card shows under the picker, when the provider needs one.
    note: str = ""
    # The key placeholder, so a pasted key of the wrong kind looks wrong before it is sent.
    key_hint: str = ""
    # OpenAI's newer models take max_completion_tokens and only their default temperature.
    max_tokens_key: str = "max_tokens"
    send_temperature: bool = True
    api: Api = "openai"


OPENROUTER = "openrouter"
OTHER = "other"

PROVIDERS: dict[str, Provider] = {
    p.id: p
    for p in [
        Provider(
            id=OPENROUTER,
            label="OpenRouter",
            base_url="",
            key_url="https://openrouter.ai/settings/keys",
            schema_mode="json_schema",
            default_extract="openai/gpt-5.6-luna",
            default_write="anthropic/claude-sonnet-4.5",
            default_on=True,
            note="One key for models from many companies. JAP asks only for providers that "
            "do not keep or train on what is sent.",
            key_hint="sk-or-v1-…",
        ),
        Provider(
            id="openai",
            label="OpenAI",
            base_url="https://api.openai.com/v1",
            key_url="https://platform.openai.com/api-keys",
            schema_mode="json_schema",
            default_extract="gpt-5-mini",
            default_write="gpt-5",
            default_on=True,
            key_hint="sk-…",
            max_tokens_key="max_completion_tokens",
            send_temperature=False,
        ),
        Provider(
            id="anthropic",
            label="Anthropic (Claude)",
            base_url="https://api.anthropic.com/v1",
            key_url="https://platform.claude.com/settings/keys",
            schema_mode="json_schema",
            default_extract="claude-haiku-5-5",
            default_write="claude-opus-5-5",
            default_on=True,
            key_hint="sk-ant-…",
            send_temperature=False,
            api="anthropic",
        ),
        Provider(
            id="gemini",
            label="Google Gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
            key_url="https://aistudio.google.com/app/apikey",
            schema_mode="json_schema",
            default_extract="gemini-2.5-flash",
            default_write="gemini-2.5-pro",
            default_on=True,
            note="Use a key from a Google Cloud project with billing turned on: Google uses "
            "what is sent on the free tier to improve its products.",
            key_hint="AIza…",
        ),
        Provider(
            id="xai",
            label="xAI (Grok)",
            base_url="https://api.x.ai/v1",
            key_url="https://console.x.ai",
            schema_mode="json_schema",
            default_extract="grok-4-fast",
            default_write="grok-4",
            default_on=True,
            key_hint="xai-…",
        ),
        Provider(
            id="deepseek",
            label="DeepSeek",
            base_url="https://api.deepseek.com/v1",
            key_url="https://platform.deepseek.com/api_keys",
            schema_mode="json_object",
            default_extract="deepseek-chat",
            default_write="deepseek-chat",
            default_on=False,
            key_hint="sk-…",
        ),
        Provider(
            id="mistral",
            label="Mistral",
            base_url="https://api.mistral.ai/v1",
            key_url="https://console.mistral.ai/api-keys",
            schema_mode="json_schema",
            default_extract="mistral-small-latest",
            default_write="mistral-large-latest",
            default_on=False,
            note="Turn off training on your data in Mistral's console before using this key.",
        ),
        Provider(
            id="groq",
            label="Groq",
            base_url="https://api.groq.com/openai/v1",
            key_url="https://console.groq.com/keys",
            schema_mode="json_object",
            default_extract="llama-3.3-70b-versatile",
            default_write="llama-3.3-70b-versatile",
            default_on=False,
            key_hint="gsk_…",
        ),
        Provider(
            id="together",
            label="Together AI",
            base_url="https://api.together.xyz/v1",
            key_url="https://api.together.ai/settings/api-keys",
            schema_mode="json_object",
            default_extract="meta-llama/Llama-3.3-70B-Instruct-Turbo",
            default_write="meta-llama/Llama-3.3-70B-Instruct-Turbo",
            default_on=False,
        ),
        Provider(
            id=OTHER,
            label="Other (OpenAI-compatible)",
            base_url="",
            key_url="",
            schema_mode="json_object",
            default_extract="",
            default_write="",
            default_on=False,
            note="Any provider that accepts OpenAI-style requests. JAP cannot check its "
            "terms, so make sure it does not train on what you send.",
        ),
    ]
}


# Model ids that are plainly not chat models, in the lists providers other than OpenRouter
# return without saying what each model does (llm/client.py list_models).
NOT_CHAT = ("embed", "whisper", "tts", "dall-e", "moderation", "image", "audio", "transcribe",
            "realtime", "speech", "imagen", "veo", "rerank", "babbage", "davinci")  # fmt: skip


def enabled(setting: str) -> list[Provider]:
    """The providers this JAP offers, in the registry's order. An empty JAP_AI_PROVIDERS
    means the defaults; otherwise it is the full list, comma-separated ids."""
    wanted = {p.strip().lower() for p in setting.split(",") if p.strip()}
    if not wanted:
        return [p for p in PROVIDERS.values() if p.default_on]
    return [p for p in PROVIDERS.values() if p.id in wanted]


def get(provider_id: str) -> Provider | None:
    return PROVIDERS.get(provider_id)
