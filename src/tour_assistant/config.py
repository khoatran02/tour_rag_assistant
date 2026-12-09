"""Runtime configuration (env-overridable)."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (no extra dependency). Existing env vars win.
    CLAUDE_API_KEY is accepted as an alias of ANTHROPIC_API_KEY (the name the SDK reads)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.removeprefix("export ").split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)
    if os.environ.get("CLAUDE_API_KEY") and not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = os.environ["CLAUDE_API_KEY"]


_load_dotenv(ROOT / ".env")
RAW_DIR = Path(os.environ.get("TOUR_RAW_DIR", ROOT / "data" / "raw"))
KB_PATH = Path(os.environ.get("TOUR_KB_PATH", ROOT / "data" / "kb.json"))
ISSUES_PATH = ROOT / "docs" / "data_issues.md"

# "Today" for the assistant. Pinned in eval so results are reproducible.
AS_OF = dt.date.fromisoformat(os.environ.get("TOUR_AS_OF", dt.date.today().isoformat()))

# LLM settings. Haiku 5.5: cheap + fast, enough for phrasing grounded evidence.
LLM_MODEL = os.environ.get("TOUR_LLM_MODEL", "claude-haiku-5-5")
LLM_EFFORT = os.environ.get("TOUR_LLM_EFFORT", "low")
# "auto": use Claude when credentials exist, else offline. "off": never. "on": require.
LLM_MODE = os.environ.get("TOUR_LLM", "auto")

# USD per million tokens (input, output), prompts <= 100K tokens. Source: Anthropic pricing, cached 2026-11.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}

HOTLINE = "nhân viên tư vấn (hotline/Zalo OA của công ty)"

# Retrieval thresholds
MIN_BM25_SCORE = 4.0
MIN_COVERAGE = 0.66   # share of the question's content words that must appear in the top chunk
