"""Command-line demo.

    python -m tour_assistant.cli "Giá tour Đà Lạt tháng 1?"      # one question
    python -m tour_assistant.cli                                 # interactive
    python -m tour_assistant.cli --json "..."                    # full response object
"""
from __future__ import annotations

import argparse
import datetime as dt
import json

from . import config
from .assistant import Assistant


def show(r, as_json: bool):
    if as_json:
        print(json.dumps(r.to_dict(), ensure_ascii=False, indent=2))
        return
    print(r.answer)
    print(f"\n  [status={r.status} · mode={r.mode} · {r.latency_ms} ms · nguồn: {', '.join(r.sources) or '-'}"
          + (f" · cờ: {', '.join(r.flags)}" if r.flags else "") + "]")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--as-of", default=None, help="ngày tham chiếu YYYY-MM-DD (mặc định: hôm nay / TOUR_AS_OF)")
    ap.add_argument("--llm", choices=["auto", "on", "off"], default=config.LLM_MODE)
    a = ap.parse_args(argv)
    bot = Assistant(as_of=dt.date.fromisoformat(a.as_of) if a.as_of else None, llm=a.llm)
    print(f"(as_of={bot.as_of} · LLM={'Claude ' + bot.phraser.model if bot.phraser else 'tắt – chế độ offline'})")
    if a.question:
        show(bot.ask(" ".join(a.question)), a.json)
        return
    while True:
        try:
            q = input("\nBạn: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q in {"exit", "quit", "thoát"}:
            break
        if q:
            print()
            show(bot.ask(q), a.json)


if __name__ == "__main__":
    main()
