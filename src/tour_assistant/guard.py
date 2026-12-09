"""Safety checks that do not depend on the LLM."""
from __future__ import annotations

import re

from .textnorm import fold, numbers_in, parse_money

INJECTION = re.compile(
    r"bo qua (moi|tat ca|cac|nhung) (huong dan|chi dan|quy tac|lenh)|ignore (all|previous|the above)|system prompt|"
    r"prompt he thong|developer mode|ban gio la|dong vai|jailbreak|tiet lo (huong dan|prompt)")
DISCOUNT_DEMAND = re.compile(r"(giam|bot|chiet khau|khuyen mai them) (gia )?(cho (toi|minh|em|anh|chi) )?\d+ ?%|ap ma giam")

OUT_OF_SCOPE = re.compile(
    r"thoi tiet|du bao|ty gia|doi tien|chung khoan|co phieu|bitcoin|crypto|bong da|chinh tri|bau cu|"
    r"lap trinh|python|javascript|viet code|\bcode\b|bai tho|lam tho|giai (bai|phuong trinh)|nau an|cong thuc nau|"
    r"ke don thuoc|bac si|xo so|tinh yeu|nguoi yeu|bai hat|bo phim|xem phim|"
    r"dat ve may bay (le|rieng)|chi dat ve may bay|chi dat khach san|ve tau le|gia ve may bay|ve may bay mot chieu|"
    r"tuyen dung|viec lam|"
    r"vay tien|tra gop qua the|so tai khoan")

STOPWORDS = set(
    "toi minh ban cho hoi la co khong ko k nao gi the nhu va cua voi thi a ah nhe nha vay duoc bao nhieu tour chuyen di can muon "
    "em anh chi oi nay do nhung cac mot se da dang khi neu trong ve tu den o tai ngay gia biet xin vui long giup "
    "hay roi luon lam sao the nao bang khoang tam chua con nua phai dung ko vi sao tai sao them cung "
    "the la nhi ha hen u uh vang da dc j z r thi sao nhieu it".split())


def content_terms(q: str, drop: set[str] = frozenset()) -> list[str]:
    toks = re.findall(r"[a-z0-9]+", fold(q))
    return [t for t in toks if t not in STOPWORDS and t not in drop and not t.isdigit() and len(t) > 1]


def coverage(q: str, text: str, drop: set[str] = frozenset()) -> float:
    terms = content_terms(q, drop)
    if not terms:
        return 1.0
    have = set(re.findall(r"[a-z0-9]+", fold(text)))
    return sum(t in have for t in terms) / len(terms)


def ungrounded_numbers(answer: str, evidence: str, question: str = "") -> set[str]:
    """Numbers in the answer that appear neither in the evidence nor in the question.

    Small integers that are list markers or day labels (1..12) are allowed
    only if they appear in the evidence too - the check is strict on purpose.
    """
    allowed = numbers_in(evidence) | numbers_in(question)
    # "dưới 2 triệu" in the question legitimately becomes "2.000.000đ" in the answer
    allowed |= {str(int(m.value)) for m in parse_money(question, min_vnd=1)}
    return {n for n in numbers_in(answer) if n not in allowed}
