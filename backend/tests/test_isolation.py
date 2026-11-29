from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def test_only_the_client_talks_to_openrouter() -> None:
    """Every model call must pass through llm.call() and its redact module. Only the client
    sends anything to a model provider; llm/providers.py holds their addresses as data and
    makes no request at all (PRIV-2, widened in Phase 7 to every provider)."""
    from urllib.parse import urlsplit

    from llm.providers import PROVIDERS

    hosts = {"openrouter.ai"} | {
        urlsplit(p.base_url).hostname or "" for p in PROVIDERS.values() if p.base_url
    }
    hosts.discard("")
    offenders = sorted(
        str(p.relative_to(BACKEND))
        for p in BACKEND.rglob("*.py")
        if "tests" not in p.parts and any(h in p.read_text() for h in hosts)
    )
    assert offenders == ["llm/client.py", "llm/providers.py"]
    data_only = (BACKEND / "llm" / "providers.py").read_text()
    for lib in ("httpx", "requests", "urllib.request", "aiohttp", "socket"):
        assert f"import {lib}" not in data_only and f"from {lib}" not in data_only
