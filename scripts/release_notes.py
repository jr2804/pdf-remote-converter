"""Draft release notes from the commits since the previous tag using Cohere's Chat API.

Talks to the native Cohere v2 endpoint (``POST {api_base}/chat``) by default.
Point ``COHERE_API_BASE`` at Cohere's OpenAI-compatible endpoint
(``https://api.cohere.ai/compatibility/v1``) to use the ``/chat/completions``
shape instead — both response layouts are understood.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from argparse import ArgumentParser
from pathlib import Path

DEFAULT_API_BASE = "https://api.cohere.com/v2"
# Command A (not A+): A+ is a reasoning model and spends tens of thousands of
# reasoning tokens on this prompt, which overruns the output limit and the
# request timeout. Command A answers the same prompt in seconds.
DEFAULT_MODEL = "command-a-03-2025"
MAX_LOG_CHARS = 12000
# Bound the answer so a runaway generation cannot hit the model's output cap
# (and with it the request timeout) before the notes are usable.
MAX_OUTPUT_TOKENS = 2000
RETRY_STATUSES = {429, 500, 502, 503, 504}
# The API key is a trial key with strict rate limits: wait at least this long
# between attempts, and honour a `Retry-After` header when the server sends one.
MIN_RETRY_DELAY = 30.0
RETRY_STEP_SECONDS = 30
# Git trailers ("Co-Authored-By:", "Signed-off-by:", ...) are metadata, not changes.
TRAILER_KEYS = frozenset(
    {
        "acked-by",
        "change-id",
        "closes",
        "co-authored-by",
        "fixes",
        "link",
        "reported-by",
        "resolves",
        "reviewed-by",
        "signed-off-by",
        "suggested-by",
        "tested-by",
    },
)

PROMPT = """You write GitHub release notes for the Python project pdf-remote-converter.
Input: commit subjects and bodies since the previous release, one commit per block.
Output: Markdown only, no preamble. Use these sections, omitting empty ones:
### Breaking changes, ### Features, ### Fixes, ### Documentation, ### Maintenance.
Each item is one short line in the present tense, without commit hashes.
Mention a breaking change only when a commit marks it (`!` after the type or a BREAKING CHANGE footer).
Do not invent changes that are not in the input."""


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--output", type=Path, help="Write the Markdown notes here")
    parser.add_argument("--head", default="HEAD", help="Revision treated as the release commit (defaults to HEAD; pass the tag itself to backfill)")
    parser.add_argument("--dry-run", action="store_true", help="Print the commit log and exit")
    args = parser.parse_args()

    log = commit_log(args.tag, head=args.head)
    if args.dry_run:
        print(log)
        return 0
    if not log:
        print("no commits since the previous tag", file=sys.stderr)
        return 1

    api_key = os.environ.get("COHERE_API_KEY") or os.environ.get("LLM_API_KEY", "")
    if not api_key:
        print("COHERE_API_KEY is not set", file=sys.stderr)
        return 1

    notes = draft_notes(
        log,
        api_key=api_key,
        api_base=os.environ.get("COHERE_API_BASE") or os.environ.get("LLM_API_BASE") or DEFAULT_API_BASE,
        model=os.environ.get("COHERE_MODEL") or os.environ.get("LLM_MODEL") or DEFAULT_MODEL,
    )
    if not notes:
        print("Cohere returned empty notes", file=sys.stderr)
        return 1
    if "###" not in notes:
        print("Cohere reply lacks the expected '###' sections:", file=sys.stderr)
        print(notes[:500], file=sys.stderr)
        return 1
    if args.output:
        args.output.write_text(notes + "\n", encoding="utf-8")
    else:
        print(notes)
    return 0


def commit_log(tag: str, *, head: str = "HEAD") -> str:
    previous = previous_tag(tag)
    revision = f"{previous}..{head}" if previous else head
    log = run_git("log", "--no-merges", "--format=%s%n%b%x1e", revision)
    blocks = [strip_trailers(block) for block in log.split("\x1e") if block.strip()]
    return "\n\n".join(blocks)[:MAX_LOG_CHARS]


def strip_trailers(block: str) -> str:
    """Drop git trailers such as `Co-Authored-By:` from a commit body."""
    kept = [line for line in block.splitlines() if not is_trailer(line)]
    return "\n".join(kept).strip()


def is_trailer(line: str) -> bool:
    """Return True when a line is a known git trailer."""
    key, separator, _ = line.partition(":")
    return bool(separator) and key.strip().lower() in TRAILER_KEYS


def previous_tag(tag: str) -> str | None:
    target = tag_version(tag)
    older = [t for t in run_git("tag", "--sort=-v:refname").split() if t != tag and tag_version(t) < target]
    return older[0] if older else None


def tag_version(tag: str) -> tuple[int, ...]:
    return tuple(int(part) for part in tag.removeprefix("v").split("."))


def run_git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout  # noqa: S603, S607


def draft_notes(log: str, *, api_key: str, api_base: str, model: str) -> str:
    body = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "stream": False,
        "messages": [
            {"role": "system", "content": PROMPT},
            {
                "role": "user",
                # Repeat the task in the user message: some routes drop or weaken
                # the system prompt, and a bare commit log then gets answered
                # with "please provide the data".
                "content": (f"Write the release notes for this release from the commit log below. {PROMPT}\n\n## Commit log\n\n{log}"),
            },
        ],
    }
    request = urllib.request.Request(  # noqa: S310
        f"{api_base.rstrip('/')}/chat",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    payload = post_chat(request)
    return extract_text(payload)


def extract_text(payload: dict) -> str:
    """Pull the generated text out of a Cohere v2 or OpenAI-compatible response."""
    message = payload.get("message")
    if isinstance(message, dict):
        content = message.get("content")
        if isinstance(content, list) and content and isinstance(content[0], dict):
            return str(content[0].get("text", "")).strip()
    choices = payload.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        return str(choices[0].get("message", {}).get("content", "")).strip()
    return ""


def post_chat(request: urllib.request.Request, *, attempts: int = 4) -> dict:
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                payload = json.load(response)
            finish_reason = payload.get("finish_reason")
            if finish_reason not in (None, "COMPLETE"):
                print(f"Cohere stopped with finish_reason={finish_reason}; the notes may be truncated.", file=sys.stderr)
            return payload
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:500].decode(errors="replace")
            print(f"HTTP {exc.code} from the Cohere endpoint (attempt {attempt}/{attempts}): {detail}", file=sys.stderr)
            if exc.status not in RETRY_STATUSES or attempt == attempts:
                raise
            time.sleep(retry_delay(exc, attempt))
    raise RuntimeError("unreachable")


def retry_delay(exc: urllib.error.HTTPError, attempt: int) -> float:
    """Return how long to wait before the next attempt.

    The API key in use is a trial key with strict rate limits, so a 429 is
    waited out for as long as the server asks (`Retry-After`), and other
    retryable failures back off by the attempt number.
    """
    retry_after = exc.headers.get("Retry-After") if exc.headers else None
    if retry_after:
        try:
            return max(float(retry_after), MIN_RETRY_DELAY)
        except ValueError:
            pass
    return max(attempt * RETRY_STEP_SECONDS, MIN_RETRY_DELAY)


if __name__ == "__main__":
    raise SystemExit(main())
