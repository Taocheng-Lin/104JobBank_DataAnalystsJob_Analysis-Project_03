"""從徵才條件的敘述讀出最低年資與最低學歷。

- 每一項條件都要符合，所以年資取最嚴格的一項；學歷取可接受的最低一項。
- 「尤佳」「加分」不是門檻。
- 沒寫就是未註明（None），不當成「不拘」。
"""

from __future__ import annotations

import re
from collections.abc import Iterator

_BONUS_HEADING = re.compile(r"^\W*(?:加分|nice to have|bonus|plus)", re.I | re.M)
_LIST_NUMBER = re.compile(r"^\s*\d{1,2}[.)、]\s*")
_PREFERRED = re.compile(r"尤佳|者佳|更佳|加分|優先|preferred|a plus|nice to have", re.I)

_CHINESE_NUMBERS = dict(
    zip("一二兩三四五六七八九十", (1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10), strict=True)
)
_YEARS = re.compile(
    r"(?<!\d)(?P<low>\d{1,2}|[一二兩三四五六七八九十])\s*\+?\s*"
    r"(?P<range>[-–~至到]\s*\d{1,2}\s*\+?\s*)?(?:年|years?)",
    re.I,
)
_ABOUT_EXPERIENCE = re.compile(r"以上|經驗|至少|達|\+|at least|experience", re.I)

_EDUCATION = (
    ("高中職以下", r"高中|高職"),
    ("專科", r"專科"),
    ("大學", r"大學|學士|bachelor"),
    ("碩士", r"碩士|\bmaster(?:[’']s|\s+degree)"),
    ("博士", r"博士|\bph\.?\s?d"),
)


def min_years(text: str) -> int | None:
    found = [0] if re.search(r"^工作經歷[:：]\s*不拘", text, re.M) else []
    for clause in _required_clauses(text):
        for m in _YEARS.finditer(clause):
            if m["range"] or _ABOUT_EXPERIENCE.search(clause):
                found.append(_CHINESE_NUMBERS.get(m["low"]) or int(m["low"]))
    return max(found, default=None)


def min_education(text: str) -> str | None:
    if field := re.search(r"^學歷要求[:：]\s*(.+)$", text, re.M):
        if "不拘" in field[1]:
            return "不拘"
        clauses = [field[1]]
    else:
        clauses = list(_required_clauses(text))
    for level, pattern in _EDUCATION:
        if any(re.search(pattern, clause, re.I) for clause in clauses):
            return level
    return None


def _required_clauses(text: str) -> Iterator[str]:
    """門檻條件，逐句拆開。同一行裡「尤佳」只影響它所在的那一句。"""
    for line in _BONUS_HEADING.split(text)[0].splitlines():
        # 先拿掉項次，否則「1.5年以上」會被讀成一年半
        for clause in re.split(r"[，。；;（）()]|\. ", _LIST_NUMBER.sub("", line)):
            if not _PREFERRED.search(clause):
                yield clause
