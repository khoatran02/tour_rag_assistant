"""Run the evaluation set and report accuracy, hallucination rate, latency, cost.

    python eval/run_eval.py                                   # dev set, offline (deterministic)
    python eval/run_eval.py --llm on                          # Claude phrasing (needs credentials)
    python eval/run_eval.py --questions eval/heldout_questions.jsonl --out eval/results/heldout

Grading rules: see src/tour_assistant/evaluation.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tour_assistant.assistant import Assistant  # noqa: E402
from tour_assistant.evaluation import EVAL_AS_OF, evaluate, load_questions, save  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", choices=["off", "on", "auto"], default="off")
    ap.add_argument("--questions", type=Path, default=ROOT / "eval" / "questions.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "eval" / "results")
    a = ap.parse_args(argv)

    bot = Assistant(as_of=EVAL_AS_OF, llm=a.llm)
    res = evaluate(load_questions(a.questions), bot, use_llm=a.llm != "off")
    save(res, a.out)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    for r in res["rows"]:
        if not r["correct"] or r["hallucination"]:
            print(f"\n--- {r['id']} [{r['status']} vs {r['expected_status']}] missing={r['missing']} forbidden={r['forbidden']} "
                  f"ungrounded={r['ungrounded']}\nQ: {r['question']}\nA: {r['answer'][:500]}")


if __name__ == "__main__":
    main()
