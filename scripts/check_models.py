"""Connectivity check for every AI model named in config/models.yaml.

For each provider that has a key in .env it:
  1. lists the models the key can use (proves the key works, and shows exact model ids)
  2. sends one tiny message ("reply with OK") to every model the settings file names

It calls the AI directly, never the replay cache, so it is a real live test.
Keys are never printed; any key text inside an error message is blanked out.

Run from the Lunaryth-milestone1 folder:
    .venv\\Scripts\\python scripts\\check_models.py
    .venv\\Scripts\\python scripts\\check_models.py --also claude:claude-opus-5-5 --also openai:<model-id>
"""

from __future__ import annotations

import argparse
import concurrent.futures as futures
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)  # so config/models.yaml and .env are found wherever this is run from

from evobench.shared.config import KEY_ENV, ModelChoice, load_settings  # noqa: E402
from evobench.shared.llm.errors import AIUnavailableError, classify, with_retry  # noqa: E402

PING = "Reply with the single word OK and nothing else."
TIMEOUT_S = 300


def _redact(text: str) -> str:
    for env in KEY_ENV.values():
        key = os.environ.get(env)
        if key:
            text = text.replace(key, "***")
    return " ".join(text.split())[:300]


def _list_models(provider: str) -> list[str]:
    if provider == "gemini":
        from google import genai

        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        return sorted(m.name.removeprefix("models/") for m in client.models.list())
    if provider == "claude":
        import anthropic

        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        return sorted(m.id for m in client.models.list())
    if provider == "openai":
        import openai

        client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        return sorted(m.id for m in client.models.list())
    if provider == "deepseek":
        # The Azure gateway has no model list; the deployments named in .env are what we can use.
        names = (os.environ.get("DEEPSEEK_DEPLOYMENT", ""), os.environ.get("DEEPSEEK_FLASH_DEPLOYMENT", ""))
        return sorted(n.strip().strip('"') for n in names if n.strip())
    if provider == "openrouter":
        import openai

        client = openai.OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_KEY"])
        return sorted(m.id for m in client.models.list())
    raise ValueError(provider)


def _reason(err: Exception) -> tuple[str, str]:
    if isinstance(err, AIUnavailableError):
        return err.reason, err.meaning
    return classify(err)


def _ping(choice: ModelChoice):
    from evobench.shared.llm import _raw_client  # the same adapters the factory uses, without the cache

    client = _raw_client(choice)
    label = f"{choice.provider}/{choice.model}"
    # Same rule as the factory: retry only a busy server; quota/credit errors stop at once.
    return with_retry(lambda: client.complete(PING),
                      on_retry=lambda msg: print(f"         {label} {msg} ...", flush=True))


def _run(fn, *args):
    """Runs fn with a time limit. Returns (ok, value_or_error, seconds)."""
    start = time.perf_counter()
    pool = futures.ThreadPoolExecutor(1)
    job = pool.submit(fn, *args)
    try:
        value = job.result(timeout=TIMEOUT_S)
        return True, value, time.perf_counter() - start
    except futures.TimeoutError:
        return False, f"WHY: no answer within {TIMEOUT_S}s (server too busy or too slow)", time.perf_counter() - start
    except Exception as err:  # report every failure, keep going
        tag, meaning = _reason(err)
        return (False, f"WHY: {tag} - {meaning}\n         raw: {type(err).__name__}: {_redact(str(err))}",
                time.perf_counter() - start)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)  # do not wait for a hung call


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--also", action="append", default=[], metavar="PROVIDER:MODEL",
                   help="extra model to ping, e.g. claude:claude-opus-5-5 (can repeat)")
    p.add_argument("--no-list", action="store_true", help="skip listing the models each key can use")
    args = p.parse_args()

    settings = load_settings(require_keys=False)

    # Every distinct provider/model/temperature the settings file uses, and who uses it.
    wanted: dict[tuple, list[str]] = {}
    for agent, choice in settings.declared_models().items():
        for i, c in enumerate(choice if isinstance(choice, list) else [choice]):
            who = f"student{i + 1}" if agent == "fairness_students" else agent
            wanted.setdefault((c["provider"], c["model"], c["temperature"]), []).append(who)
    for item in args.also:
        provider, _, model = item.partition(":")
        if provider not in KEY_ENV or not model:
            p.error(f"--also needs PROVIDER:MODEL with provider in {list(KEY_ENV)}, got {item!r}")
        wanted.setdefault((provider, model, 0.2), []).append("--also")

    keys = {prov: bool(os.environ.get(env)) for prov, env in KEY_ENV.items()}
    print("Keys in .env:  " + "   ".join(f"{prov}={'set' if ok else 'MISSING'}" for prov, ok in keys.items()))

    # 1. Key check + list of models per provider.
    available: dict[str, list[str]] = {}
    if not args.no_list:
        print("\n== Models each key can use ==")
        for prov, has_key in keys.items():
            if not has_key:
                print(f"[skip] {prov}: no key")
                continue
            ok, value, secs = _run(_list_models, prov)
            if ok:
                available[prov] = value
                print(f"[ OK ] {prov}: key works, {len(value)} models ({secs:.1f}s)")
                for name in value:
                    print(f"         {name}")
            else:
                print(f"[FAIL] {prov}: {value}")

    # 2. Ping every model the settings use.
    print("\n== Live test: one short message to each model ==")
    failures = 0
    for (prov, model, temp), users in wanted.items():
        label = f"{prov}/{model} (temp {temp}) used by {', '.join(users)}"
        if not keys[prov]:
            print(f"[FAIL] {label}\n         no {KEY_ENV[prov]} in .env")
            failures += 1
            continue
        if prov in available and model not in available[prov]:
            print(f"[warn] {model} is not in {prov}'s model list; trying anyway")
        ok, value, secs = _run(_ping, ModelChoice(provider=prov, model=model, temperature=temp))
        if ok:
            reply = " ".join(value.text.split())[:60]
            print(f"[ OK ] {label}\n         replied {reply!r} in {secs:.1f}s "
                  f"({value.input_tokens} tokens in, {value.output_tokens} out)")
        else:
            print(f"[FAIL] {label}\n         {value}")
            failures += 1

    print(f"\n{len(wanted) - failures} of {len(wanted)} models answered.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
