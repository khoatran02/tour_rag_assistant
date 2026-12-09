"""Web test console + JSON API (standard library only).

    python -m tour_assistant.server --port 8000        # then open http://localhost:8000
    curl -s localhost:8000/api/ask -H 'Content-Type: application/json' -d '{"question":"Giá tour Huế?"}'

The page (web/index.html) exercises every function of the system: chat with pipeline trace, offline vs Claude
comparison, tour catalogue, policy view + fee calculator, data-issue report, re-ingest / upload, evaluation runs and
architecture diagrams. Bind to 127.0.0.1 (default): rebuild/upload/eval endpoints are meant for local testing only.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import datetime as dt
import json
import re
import threading
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, evaluation
from .assistant import Assistant
from .build_kb import build, write_issue_report
from .parse_policy import SCOPE_BY_CLAUSE, FeeRule, fee_for
from .textnorm import fmt_money, is_tet_window

WEB_DIR = Path(__file__).with_name("web")
DIAGRAM_DIR = config.ROOT / "docs" / "diagrams"
UPLOAD_EXT = {".docx", ".pdf", ".txt", ".md"}
UPLOAD_FOLDERS = {"tours", "chinh_sach"}
MAX_BODY = 15 * 1024 * 1024
SCOPE_TO_CLAUSE = {v: k for k, v in SCOPE_BY_CLAUSE.items()}
DIAGRAM_TITLES = {"1_overview": "1. Tổng quan thành phần", "2_ingest": "2. Luồng ingest & kiểm tra dữ liệu",
                  "3_query": "3. Pipeline xử lý câu hỏi", "4_sequence": "4. Trình tự một câu hỏi chính sách",
                  "5_datamodel": "5. Mô hình dữ liệu"}


class State:
    """Holds one Assistant per as_of date; rebuilt atomically when the KB changes."""

    def __init__(self, as_of: dt.date, llm: str):
        self.as_of, self.llm = as_of, llm
        self.lock = threading.RLock()
        self.bots: dict[tuple[str, bool], Assistant] = {}
        self.jobs: dict[str, dict] = {}
        self.eval_running = False

    def bot(self, as_of: dt.date | None = None, llm: bool = True) -> Assistant:
        as_of = as_of or self.as_of
        key = (as_of.isoformat(), llm)
        with self.lock:
            if key not in self.bots:
                self.bots[key] = Assistant(as_of=as_of, llm=self.llm if llm else "off")
            return self.bots[key]

    def rebuild(self, as_of: dt.date) -> str:
        with self.lock:
            kb = build(config.RAW_DIR, as_of)
            config.KB_PATH.write_text(json.dumps(kb, ensure_ascii=False, indent=1), encoding="utf-8")
            write_issue_report(kb, config.ISSUES_PATH)
            self.bots.clear()
            self.as_of = as_of
        n_err = sum(i["severity"] == "error" for i in kb["issues"])
        return (f"Đã ingest {kb['n_files']} file (as_of {as_of.isoformat()}): {len(kb['tours'])} tour, "
                f"{len(kb['policy'])} điều khoản, {len(kb['issues'])} vấn đề ({n_err} lỗi).")


def _date(s, default: dt.date) -> dt.date:
    try:
        return dt.date.fromisoformat(str(s)) if s else default
    except ValueError:
        raise ValueError("as_of phải có dạng YYYY-MM-DD")


# ------------------------------------------------------------------ handlers (pure functions: state, params -> dict)
def h_health(st: State, q: dict) -> dict:
    b = st.bot()
    return {"as_of": b.as_of.isoformat(), "tours": len(b.tours), "clauses": len(b.policy), "issues": len(b.kb["issues"]),
            "llm_available": b.phraser is not None, "model": b.phraser.model if b.phraser else None,
            "kb_built_at": b.kb.get("built_at", "")}


def h_ask(st: State, body: dict) -> dict:
    question = str(body.get("question", "")).strip()[:500]
    if not question:
        raise ValueError("question is required")
    as_of = _date(body.get("as_of"), st.as_of)
    use_llm = bool(body.get("use_llm", True))
    bot = st.bot(as_of)
    out = {"primary": bot.ask(question, use_llm=use_llm).to_dict()}
    if body.get("compare") and use_llm and bot.phraser is not None:
        out["offline"] = bot.ask(question, use_llm=False).to_dict()
    return out


def _min_upcoming(t: dict, as_of: dt.date) -> tuple[int | None, str, int]:
    up = [p for p in t["prices"] if p["date"] and dt.date.fromisoformat(p["date"]) >= as_of and p["adult"]]
    if not up:
        return None, "", 0
    best = min(up, key=lambda p: p["adult"])
    return best["adult"], best["currency"], len(up)


def _duration(t: dict) -> str:
    d, n = t.get("duration_days"), t.get("duration_nights")
    return f"{d} ngày {n} đêm" if d else "–"


def h_tours(st: State, q: dict) -> dict:
    b = st.bot()
    rows = []
    for t in b.tours.values():
        mp, cur, n_up = _min_upcoming(t, b.as_of)
        rows.append({"code": t["code"], "name": t["name"], "region": t["region"], "duration": _duration(t),
                     "price_conflict": bool(t["price_conflict"]), "min_price": mp, "currency": cur, "n_upcoming": n_up,
                     "price_status": t["price_status"], "n_issues": len(t["issues"])})
    rows.sort(key=lambda r: (r["region"], r["name"]))
    return {"tours": rows}


def h_tour(st: State, q: dict) -> dict:
    b = st.bot()
    code = (q.get("code") or [""])[0]
    t = b.tours.get(code)
    if not t:
        raise KeyError(f"không có tour {code}")
    t = dict(t)
    prices = []
    for p in t["prices"]:
        d = dt.date.fromisoformat(p["date"]) if p["date"] else None
        prices.append({**p, "state": "invalid" if d is None else "past" if d < b.as_of else "",
                       "tet": bool(d and is_tet_window(d))})
    t["prices"] = prices
    t["duration"] = _duration(t)
    t["raw_text"] = b.kb["doc_text"].get(t["source"], "")
    return t


def h_policy(st: State, q: dict) -> dict:
    b = st.bot()
    docs = [{k: d[k] for k in ("path", "doc_id", "kind", "effective", "status", "targets")} for d in b.policy_docs]
    clauses = []
    for c in b.policy.values():
        inactive = [f"{Path(d['path']).name} ({d['status']})" for d in b._inactive_amendments(c["clause"])]
        clauses.append({**c, "inactive": inactive})
    return {"docs": docs, "clauses": clauses}


def h_fee(st: State, body: dict) -> dict:
    b = st.bot()
    scope = str(body.get("scope", "domestic"))
    cid = SCOPE_TO_CLAUSE.get(scope)
    if cid is None:
        raise ValueError("scope phải là domestic | international | tet")
    try:
        days = int(body.get("days"))
    except (TypeError, ValueError):
        raise ValueError("days phải là số nguyên")
    if days < 0:
        raise ValueError("days phải ≥ 0")
    price = body.get("price")
    v = b.policy.get(cid)
    if not v or not v["rules"]:
        return {"pct": None, "source": "", "amount": None, "note": f"Mục {cid} không có bậc phí dạng bảng."}
    r = fee_for([FeeRule(**x) for x in v["rules"]], days)
    if not r:
        return {"pct": None, "source": "", "amount": None, "note": "Không có bậc phí phù hợp."}
    notes = [f"Mục {cid}, bậc phí hiện hành sau khi hợp nhất các văn bản sửa đổi đang có hiệu lực."]
    notes += [f"Bỏ qua {x}." for x in (f"{Path(d['path']).name} ({d['status']})" for d in b._inactive_amendments(cid))]
    amount = round(float(price) * r.pct / 100) if price else None
    if amount is not None:
        notes.append(f"{r.pct}% × {fmt_money(float(price), 'VND')}.")
    return {"pct": r.pct, "source": r.source, "amount": amount, "note": " ".join(notes)}


def h_issues(st: State, q: dict) -> list:
    return st.bot().kb["issues"]


def h_rebuild(st: State, body: dict) -> dict:
    return {"message": st.rebuild(_date(body.get("as_of"), st.as_of))}


def h_upload(st: State, body: dict) -> dict:
    folder = str(body.get("folder", ""))
    if folder not in UPLOAD_FOLDERS:
        raise ValueError("folder phải là tours | chinh_sach")
    name = Path(str(body.get("filename", ""))).name               # strip any directory part
    name = re.sub(r"[^\w.\- ()]", "_", name).strip(" .")
    if not name or Path(name).suffix.lower() not in UPLOAD_EXT:
        raise ValueError(f"chỉ nhận file {', '.join(sorted(UPLOAD_EXT))}")
    try:
        data = base64.b64decode(str(body.get("b64", "")), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("nội dung file (base64) không hợp lệ")
    if not data:
        raise ValueError("file rỗng")
    dest = (config.RAW_DIR / folder / name).resolve()
    if config.RAW_DIR.resolve() not in dest.parents:
        raise ValueError("đường dẫn không hợp lệ")
    with st.lock:
        existed = dest.exists()
        dest.write_bytes(data)
        msg = st.rebuild(_date(body.get("as_of"), st.as_of))
    return {"message": f"{'Ghi đè' if existed else 'Đã thêm'} {folder}/{name} ({len(data)} byte). {msg}"}


def h_eval_start(st: State, body: dict) -> dict:
    qset = str(body.get("set", "dev"))
    if qset not in evaluation.QUESTION_SETS:
        raise ValueError("set phải là dev | heldout")
    use_llm = bool(body.get("use_llm"))
    with st.lock:
        if st.eval_running:
            raise ValueError("đang có một lượt đánh giá chạy, đợi xong rồi thử lại")
        st.eval_running = True
    qs = evaluation.load_questions(evaluation.QUESTION_SETS[qset])
    job_id = uuid.uuid4().hex[:8]
    job = st.jobs[job_id] = {"state": "running", "done": 0, "total": len(qs)}

    def run():
        try:
            # dedicated instance, pinned as_of: eval results stay reproducible whatever the console's as_of is
            bot = Assistant(as_of=evaluation.EVAL_AS_OF, llm=st.llm if use_llm else "off")
            res = evaluation.evaluate(qs, bot, use_llm, progress=lambda d, n: job.update(done=d))
            evaluation.save(res, evaluation.RESULT_DIRS[qset])
            job.update(state="done", result=res)
        except Exception as e:  # surfaced to the UI
            job.update(state="error", error=f"{type(e).__name__}: {e}")
        finally:
            st.eval_running = False

    threading.Thread(target=run, daemon=True).start()
    return {"job": job_id}


def h_eval_job(st: State, q: dict) -> dict:
    job = st.jobs.get((q.get("id") or [""])[0])
    if not job:
        raise KeyError("không có job")
    return job


def _saved_files() -> dict[str, Path]:
    out = {}
    for qset, d in evaluation.RESULT_DIRS.items():
        for p in sorted(d.glob("results_*.json")):
            out[f"{qset}/{p.name}"] = p
    return out


def h_eval_saved(st: State, q: dict) -> dict:
    files = _saved_files()
    name = (q.get("file") or [""])[0]
    if name:
        if name not in files:
            raise KeyError("không có file kết quả")
        return json.loads(files[name].read_text(encoding="utf-8"))
    rows = []
    for name, p in files.items():
        s = json.loads(p.read_text(encoding="utf-8"))["summary"]
        rows.append({"file": name, "accuracy": s["accuracy"]})
    return {"files": rows}


def h_diagrams(st: State, q: dict) -> dict:
    out = []
    for p in sorted(DIAGRAM_DIR.glob("*.mmd")):
        src = p.read_text(encoding="utf-8")
        out.append({"name": p.stem, "title": DIAGRAM_TITLES.get(p.stem, p.stem.replace("_", " ")), "source": src})
    return {"diagrams": out}


GET = {"/api/health": h_health, "/api/tours": h_tours, "/api/tour": h_tour, "/api/policy": h_policy,
       "/api/issues": h_issues, "/api/eval/job": h_eval_job, "/api/eval/saved": h_eval_saved, "/api/diagrams": h_diagrams}
POST = {"/api/ask": h_ask, "/api/fee": h_fee, "/api/rebuild": h_rebuild, "/api/upload": h_upload, "/api/eval": h_eval_start}


def make_handler(st: State):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode())

        def _run(self, fn, arg):
            try:
                self._json(200, fn(st, arg))
            except KeyError as e:
                self._json(404, {"error": str(e.args[0]) if e.args else "not found"})
            except ValueError as e:
                self._json(400, {"error": str(e)})
            except Exception as e:  # keep the server alive, show the cause in the console
                self._json(500, {"error": f"{type(e).__name__}: {e}"})

        def do_GET(self):
            u = urlparse(self.path)
            if u.path in ("/", "/index.html"):
                return self._send(200, (WEB_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
            fn = GET.get(u.path)
            if not fn:
                return self._json(404, {"error": "not found"})
            self._run(fn, parse_qs(u.query))

        def do_POST(self):
            fn = POST.get(urlparse(self.path).path)
            if not fn:
                return self._json(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n > MAX_BODY:
                    return self._json(413, {"error": "too large"})
                body = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                return self._json(400, {"error": "invalid json"})
            self._run(fn, body)

        def log_message(self, fmt, *args):  # quieter console
            pass

    return H


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--as-of", type=dt.date.fromisoformat, default=None)
    ap.add_argument("--llm", choices=["auto", "on", "off"], default=config.LLM_MODE)
    a = ap.parse_args(argv)
    st = State(a.as_of or config.AS_OF, a.llm)
    b = st.bot()
    print(f"Test console: http://{a.host}:{a.port}  (as_of={b.as_of}, tours={len(b.tours)}, "
          f"llm={b.phraser.model if b.phraser else 'off'})")
    ThreadingHTTPServer((a.host, a.port), make_handler(st)).serve_forever()


if __name__ == "__main__":
    main()
