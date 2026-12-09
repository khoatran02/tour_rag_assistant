"""Ingest data/raw -> data/kb.json (+ docs/data_issues.md).

    python -m tour_assistant.build_kb [--raw DIR] [--as-of YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from collections import defaultdict
from pathlib import Path

from . import config
from .loaders import load_dir
from .parse_policy import build_policy_view, parse_policy, to_jsonable
from .parse_tour import Tour, check_tour, parse_tour
from .textnorm import fold


def _classify(text: str, path: str) -> str:
    f = fold(text[:400]) + " " + fold(path)
    if re.search(r"chinh sach|sua doi|du thao|faq|cau hoi thuong gap", f) and re.search(r"muc \d|dieu \d", fold(text)):
        return "policy"
    if re.search(r"ma tour|lich trinh|chuong trinh du lich", fold(text)):
        return "tour"
    return "unknown"


def _filename_alias(path: str) -> str:
    stem = Path(path).stem
    stem = re.sub(r"^(copy of\s*)?tour_", "", stem, flags=re.I)
    stem = re.sub(r"_?\d+N\d+D.*$", "", stem, flags=re.I)
    stem = re.sub(r"_(scan|cu|final.*|v\d+|capnhat.*)$", "", stem, flags=re.I)
    # CamelCase / underscores -> words: "MongCo" -> "mong co"
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", stem).replace("_", " ")
    return fold(words)


def _price_signature(t: Tour) -> list:
    return sorted((r.date, r.adult, r.child, r.currency) for r in t.prices)


def build(raw_dir: Path, as_of: dt.date) -> dict:
    docs = load_dir(raw_dir)
    issues: list[dict] = []

    def add(file: str, msg: str, severity: str = "warn"):
        issues.append({"file": file, "severity": severity, "issue": msg})

    # 1. exact duplicates by content hash
    seen: dict[str, str] = {}
    unique = []
    for d in docs:
        if d.sha256 in seen:
            add(d.path, f"Trùng y hệt nội dung với {seen[d.sha256]} – bỏ qua bản sao.", "info")
            continue
        seen[d.sha256] = d.path
        unique.append(d)

    tours_raw: list[Tour] = []
    policy_docs = []
    unreadable = []
    for d in unique:
        for msg in d.issues:
            add(d.path, msg, "error" if "không" in msg.lower() and "lớp text" in msg else "warn")
        kind = _classify(d.text, d.path) if d.text.strip() else "empty"
        if kind == "empty" or len(d.text.strip()) < 20:
            unreadable.append({"file": d.path, "alias": _filename_alias(d.path), "reason": "; ".join(d.issues) or "rỗng"})
            if not d.issues:
                add(d.path, "File rỗng.", "error")
            continue
        if kind == "policy":
            p = parse_policy(d.text, d.path, as_of)
            if p:
                policy_docs.append(p)
            continue
        if kind == "unknown":
            add(d.path, "Không nhận dạng được loại tài liệu – bỏ qua.", "warn")
            continue
        t = parse_tour(d.text, d.path)
        if not t.code and not t.prices and len(t.itinerary) == 0:
            add(d.path, "Tài liệu tour gần như rỗng (bản nháp?) – bỏ qua.", "warn")
            unreadable.append({"file": d.path, "alias": _filename_alias(d.path), "reason": "bản nháp rỗng"})
            continue
        check_tour(t, Path(d.path).name, as_of)
        for msg in t.issues:
            add(d.path, msg)
        tours_raw.append(t)

    # 2. versions: group by tour code
    groups: dict[str, list[Tour]] = defaultdict(list)
    for t in tours_raw:
        groups[(t.code or t.source).upper()].append(t)
    tours = []
    for code, vs in groups.items():
        conflict = None
        if len(vs) == 1:
            chosen = vs[0]
        else:
            vs.sort(key=lambda t: t.updated or "", reverse=True)
            top = [t for t in vs if t.updated == vs[0].updated]
            if len(top) == 1:
                chosen = top[0]
                for old in vs[1:]:
                    add(old.source, f"Phiên bản cũ của {code} (cập nhật {old.updated}) – đã thay bằng {chosen.source} (cập nhật {chosen.updated}).", "info")
            else:
                sigs = {json.dumps(_price_signature(t)) for t in top}
                chosen = top[0]
                if len(sigs) > 1:
                    conflict = [{"source": t.source, "prices": [r.__dict__ for r in t.prices]} for t in top]
                    add(" + ".join(t.source for t in top),
                        f"MÂU THUẪN: {len(top)} phiên bản của {code} cùng ngày cập nhật {chosen.updated} nhưng giá khác nhau – "
                        "trợ lý không chọn giá, chuyển nhân viên xác nhận.", "error")
        rec = chosen.to_dict()
        rec["price_conflict"] = conflict
        rec["versions"] = [t.source for t in vs]
        rec["aliases"] = sorted({_filename_alias(t.source) for t in vs})
        tours.append(rec)

    views, pol_issues = build_policy_view(policy_docs)
    for m in pol_issues:
        add("chinh_sach/", m, "warn" if "KHÔNG" in m else "info")

    return {
        "as_of": as_of.isoformat(),
        "built_at": dt.datetime.now().isoformat(timespec="seconds"),
        "raw_dir": str(raw_dir),
        "n_files": len(docs),
        "tours": sorted(tours, key=lambda t: t["code"]),
        "policy_docs": [p.__dict__ for p in policy_docs],
        "policy": to_jsonable(views),
        "unreadable": unreadable,
        "issues": issues,
        "doc_text": {d.path: d.text for d in unique},
    }


def write_issue_report(kb: dict, path: Path) -> None:
    sev_order = {"error": 0, "warn": 1, "info": 2}
    rows = sorted(kb["issues"], key=lambda i: (sev_order[i["severity"]], i["file"]))
    lines = [
        "# Báo cáo vấn đề dữ liệu (tự động sinh bởi `build_kb`)", "",
        f"- Thư mục dữ liệu: `{kb['raw_dir']}`  ",
        f"- Ngày tham chiếu (as_of): {kb['as_of']}  ",
        f"- Số file: {kb['n_files']} · tour hợp lệ: {len(kb['tours'])} · văn bản chính sách: {len(kb['policy_docs'])} · không đọc được: {len(kb['unreadable'])}",
        "", "| Mức | File | Vấn đề |", "|---|---|---|",
    ]
    for i in rows:
        lines.append(f"| {i['severity']} | `{i['file']}` | {i['issue']} |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=config.RAW_DIR)
    ap.add_argument("--as-of", default=config.AS_OF.isoformat())
    ap.add_argument("--out", type=Path, default=config.KB_PATH)
    a = ap.parse_args(argv)
    kb = build(a.raw, dt.date.fromisoformat(a.as_of))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(kb, ensure_ascii=False, indent=1), encoding="utf-8")
    write_issue_report(kb, config.ISSUES_PATH)
    n_err = sum(i["severity"] == "error" for i in kb["issues"])
    print(f"KB: {len(kb['tours'])} tours, {len(kb['policy'])} policy clauses, "
          f"{len(kb['issues'])} data issues ({n_err} errors) -> {a.out}, {config.ISSUES_PATH}")


if __name__ == "__main__":
    main()
