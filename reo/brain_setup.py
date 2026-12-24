"""Give a new install reo's own trained brain, sized to the laptop it lands on.

    python -m reo.brain_setup            pick, download and switch reo to it
    python -m reo.brain_setup --check    say what it would do, change nothing

The brain is an Ollama model, so it only matters where Ollama is installed.
Without Ollama nothing is downloaded and reo thinks in the cloud only, as it
always has. With it:

  * a graphics card with room for it gets the 3B brain (0.5 s a reply there),
  * anything else gets the 1.5B brain, which is about twice as fast on a
    processor alone (1 s against 1.8 s on an i7-14650HX, and slower laptops
    are slower still).

A brain the person already chose is kept: if REO_OLLAMA_MODEL names a model
that is installed, this does nothing. Run it as often as you like.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from . import providers

# Where the published brains live in the Ollama library. Override with
# REO_BRAIN_SOURCE to try a fork or a test upload.
SOURCE = os.getenv("REO_BRAIN_SOURCE", "nandan2008/reo-brain").strip()
BIG, SMALL = "3b", "1.5b"
# The 3B brain is 3.3 GB at Q8_0 and wants a little room for its context.
# A card with less than this would spill onto the processor anyway.
BIG_NEEDS_VRAM_MB = 4096
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
ENV_KEY = "REO_OLLAMA_MODEL"


def gpu_memory_mb(run=subprocess.run) -> int:
    """Memory of the biggest NVIDIA card, in MB, or 0 when there is none.

    Ollama on Windows runs models on NVIDIA cards; an integrated chip shares
    the laptop's own memory and helps no more than the processor does, so it
    counts as no card here.
    """
    try:
        done = run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                   capture_output=True, text=True, timeout=10,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return 0
    if done.returncode != 0:
        return 0
    sizes = [int(float(line)) for line in done.stdout.split() if line.strip().replace(".", "", 1).isdigit()]
    return max(sizes, default=0)


def pick(vram_mb: int, source: str = SOURCE) -> str:
    """The brain for a laptop with this much graphics memory."""
    return f"{source}:{BIG if vram_mb >= BIG_NEEDS_VRAM_MB else SMALL}"


def installed(ask=providers._ollama) -> list[str] | None:
    """Model names Ollama has, or None when Ollama is not running here."""
    listed = ask("/api/tags", timeout=3.0)
    if listed is None:
        return None
    return [m["name"] for m in listed.get("models", []) if m.get("name")]


def has(names: list[str], wanted: str) -> bool:
    """Whether wanted is among names, allowing Ollama's implied ':latest'."""
    full = wanted if ":" in wanted else wanted + ":latest"
    return any(n == wanted or n == full for n in names)


def chosen_model(env_file: Path = ENV_FILE) -> str:
    """The brain .env already names, or ''."""
    if not env_file.exists():
        return ""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() == ENV_KEY:
            return value.strip().strip('"').strip("'")
    return ""


def remember(model: str, env_file: Path = ENV_FILE) -> None:
    """Point reo at model in .env, keeping every other line as it was."""
    lines = env_file.read_text(encoding="utf-8").splitlines() if env_file.exists() else []
    kept = [line for line in lines if line.partition("=")[0].strip() != ENV_KEY]
    kept.append(f"{ENV_KEY}={model}")
    env_file.write_text("\n".join(kept) + "\n", encoding="utf-8")


def download(model: str, say=print) -> bool:
    """Pull model through the local Ollama, showing progress. True if it arrived."""
    body = json.dumps({"model": model, "stream": True}).encode()
    request = urllib.request.Request(providers.OLLAMA + "/api/pull", data=body,
                                     headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    shown = -1
    try:
        with opener.open(request, timeout=60) as answer:
            for raw in answer:
                event = json.loads(raw or b"{}")
                if event.get("error"):
                    say(f"    could not download {model}: {event['error']}")
                    return False
                total, done = event.get("total") or 0, event.get("completed") or 0
                if total:
                    percent = int(done * 100 / total)
                    if percent >= shown + 10:
                        shown = percent - percent % 10
                        say(f"    {shown}% of {total / 1e9:.1f} GB")
                if event.get("status") == "success":
                    return True
    except (urllib.error.URLError, OSError, ValueError) as e:
        say(f"    could not download {model}: {e}")
    return False


def setup(*, check: bool = False, env_file: Path = ENV_FILE, ask=providers._ollama,
          vram=gpu_memory_mb, fetch=download, say=print) -> str:
    """Do the whole job and say what happened. Returns what was decided:
    'cloud' (no Ollama), 'kept', 'ready', 'would-download' or 'failed'."""
    names = installed(ask)
    if names is None:
        say("    Ollama is not installed or not running, so reo will think in the cloud only.")
        say("    For an offline brain too: install Ollama from https://ollama.com, then run")
        say("    .venv\\Scripts\\python.exe -m reo.brain_setup")
        return "cloud"

    current = chosen_model(env_file)
    if current and has(names, current):
        say(f"    keeping the brain you already use: {current}")
        return "kept"

    memory = vram()
    model = pick(memory)
    why = (f"graphics card with {memory / 1024:.0f} GB" if memory >= BIG_NEEDS_VRAM_MB
           else "no graphics card big enough, so the lighter one" if memory else "no graphics card, so the lighter one")
    say(f"    brain for this laptop: {model} ({why})")

    if check:
        if not has(names, model):
            say("    would download it and point reo at it")
            return "would-download"
        say("    already downloaded; would point reo at it")
        return "ready"

    if not has(names, model):
        say("    downloading (this happens once)...")
        if not fetch(model, say=say):
            say("    reo will think in the cloud only for now. Run this again to retry.")
            return "failed"
    remember(model, env_file)
    say(f"    reo will use {model} whenever the cloud is unavailable")
    return "ready"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m reo.brain_setup", description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="say what would happen, change nothing")
    outcome = setup(check=parser.parse_args(argv).check)
    return 1 if outcome == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
