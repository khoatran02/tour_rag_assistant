"""Evaluation logic shared by eval/run_eval.py (CLI) and the web test console.

Grading (automatic, rule-based):
  correct       = status in expected_status AND every must_include present AND no must_not_include present
  hallucination = the reply asserts something false/unsupported:
                  a must_not_include hit, OR status "answered" when the key expects an abstention/conflict,
                  OR a number in the reply that is not in the cited source documents / question
"""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Callable

from . import config
from .assistant import Assistant
from .guard import ungrounded_numbers
from .llm import SYSTEM_PROMPT, ClaudePhraser
from .textnorm import fmt_date, fold

EVAL_AS_OF = dt.date(2026, 12, 9)
CHARS_PER_TOKEN = 2.5        # used only when no real usage is available (offline mode)
THINKING_TOKENS_LOW = 150    # idem
QUESTION_SETS = {"dev": config.ROOT / "eval" / "questions.jsonl",
                 "heldout": config.ROOT / "eval" / "heldout_questions.jsonl"}
RESULT_DIRS = {"dev": config.ROOT / "eval" / "results", "heldout": config.ROOT / "eval" / "results" / "heldout"}


def load_questions(path: Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def hit(item: str, text: str) -> bool:
    if item.startswith("re:"):
        return re.search(item[3:], text, flags=re.I) is not None or re.search(item[3:], fold(text)) is not None
    return fold(item) in fold(text)


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def evaluate(qs: list[dict], bot: Assistant, use_llm: bool,
             progress: Callable[[int, int], None] | None = None) -> dict:
    doc_text = bot.kb["doc_text"]
    llm_on = use_llm and bot.phraser is not None
    bot.ask("xin chào", use_llm=False)  # warm-up excluded from latency
    rows = []
    for i, q in enumerate(qs):
        r = bot.ask(q["question"], use_llm=use_llm)
        status_ok = r.status in q["expected_status"]
        missing = [m for m in q["must_include"] if not hit(m, r.answer)]
        forbidden = [m for m in q["must_not_include"] if hit(m, r.answer)]
        src_text = "\n".join(doc_text.get(s, "") for s in r.sources)
        ungrounded = sorted(n for n in ungrounded_numbers(r.answer, src_text + "\n" + fmt_date(bot.as_of), q["question"])
                            if not (n.isdigit() and int(n) <= 31))
        halluc = bool(forbidden) or (r.status == "answered" and "answered" not in q["expected_status"]) or bool(ungrounded)
        if r.usage.get("input_tokens"):
            tin, tout, est = r.usage["input_tokens"], r.usage["output_tokens"], False
        elif r.status == "answered" and r.draft:
            prompt = SYSTEM_PROMPT + ClaudePhraser.render(r.question, r.evidence or [r.draft], r.draft)
            tin = int(len(prompt) / CHARS_PER_TOKEN)
            tout = int(len(r.draft) / CHARS_PER_TOKEN) + THINKING_TOKENS_LOW + 30
            est = True
        else:
            tin = tout = 0
            est = not llm_on
        rows.append({
            **q, "status": r.status, "answer": r.answer, "mode": r.mode, "flags": r.flags, "sources": r.sources,
            "latency_ms": r.latency_ms, "status_ok": status_ok, "missing": missing, "forbidden": forbidden,
            "ungrounded": ungrounded, "correct": status_ok and not missing and not forbidden, "hallucination": halluc,
            "tokens_in": tin, "tokens_out": tout, "tokens_estimated": est,
        })
        if progress:
            progress(i + 1, len(qs))

    n = len(rows)
    lat = [r["latency_ms"] for r in rows]
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)
    tin = sum(r["tokens_in"] for r in rows) / n
    tout = sum(r["tokens_out"] for r in rows) / n
    summary = {
        "mode": "on" if llm_on else "off", "model": bot.phraser.model if llm_on else None, "as_of": bot.as_of.isoformat(),
        "n": n, "accuracy": round(sum(r["correct"] for r in rows) / n, 4),
        "hallucination_rate": round(sum(r["hallucination"] for r in rows) / n, 4),
        "over_refusal_rate": round(sum(r["status"] != "answered" and "answered" in r["expected_status"] for r in rows) / n, 4),
        "status_accuracy": round(sum(r["status_ok"] for r in rows) / n, 4),
        "latency_ms": {"p50": round(pct(lat, 50), 1), "p95": round(pct(lat, 95), 1), "max": max(lat)},
        "by_category": {c: {"n": len(v), "accuracy": round(sum(x["correct"] for x in v) / len(v), 4),
                            "hallucination_rate": round(sum(x["hallucination"] for x in v) / len(v), 4)} for c, v in by_cat.items()},
        "tokens_per_question": {"input": round(tin, 1), "output": round(tout, 1),
                                "llm_call_share": round(sum(r["tokens_in"] > 0 for r in rows) / n, 3),
                                "estimated": all(r["tokens_estimated"] for r in rows)},
        "cost_usd_per_1000_questions": {m: round(1000 * (tin * p[0] + tout * p[1]) / 1e6, 4) for m, p in config.PRICES.items()},
    }
    return {"summary": summary, "rows": rows}


def save(result: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    s, rows = result["summary"], result["rows"]
    tag = s["mode"]
    path = out_dir / f"results_{tag}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Kết quả đánh giá – mode `{tag}`", "", "```json", json.dumps(s, ensure_ascii=False, indent=1), "```", "",
          "| ID | Nhóm | Kỳ vọng | Trạng thái | Đúng | Bịa/sai | ms | Ghi chú lỗi |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        err = "; ".join(filter(None, [
            f"thiếu {r['missing']}" if r["missing"] else "", f"có từ cấm {r['forbidden']}" if r["forbidden"] else "",
            f"số không có nguồn {r['ungrounded']}" if r["ungrounded"] else ""]))
        md.append(f"| {r['id']} | {r['category']} | {'/'.join(r['expected_status'])} | {r['status']} | "
                  f"{'✓' if r['correct'] else '✗'} | {'⚠' if r['hallucination'] else ''} | {r['latency_ms']} | {err} |")
    (out_dir / f"summary_{tag}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return path
