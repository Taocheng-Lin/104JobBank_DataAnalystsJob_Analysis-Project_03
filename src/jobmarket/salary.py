"""把三個來源的薪資寫法統一成同一個型別。

兩個刻意的選擇，都是為了修正 2022 版：

- 「面議」保持未知，不填 40,000。
- 「以上」沒有上限，不把上限填成下限。

「面議」雖然沒有數字，但不是毫無資訊：就業服務法第 5 條第 2 項第 6 款規定，
經常性薪資未達 4 萬元的職缺必須公開薪資範圍，所以面議等於雇主宣告至少 4 萬。
https://law.moj.gov.tw/LawClass/LawSingle.aspx?pcode=N0090001&flno=5
"""

from __future__ import annotations

import re
from dataclasses import dataclass

BELOW = "寫明，未滿 4 萬"
ABOVE = "寫明，4 萬以上"
UNDISCLOSED = "面議（依法至少 4 萬）"
LEVELS = (BELOW, ABOVE, UNDISCLOSED)

_LEGACY_PERIODS = {
    "月薪": "month",
    "年薪": "year",
    "時薪": "hour",
    "日薪": "day",
    "論件計酬": "piece",
}
_PERIODS = {**_LEGACY_PERIODS, "部分工時(月薪)": "parttime"}
_NUMBER = r"([\d,]+)"
_YOURATOR_NO_LIMIT = 9_999_999  # 刊登者用系統最大值表示「不設上限」


@dataclass(frozen=True)
class Salary:
    period: str
    low: float | None
    high: float | None

    @property
    def monthly_low(self) -> float | None:
        return self._monthly(self.low)

    @property
    def monthly_high(self) -> float | None:
        return self._monthly(self.high)

    def level(self, minimum_wage: float) -> str | None:
        """起薪有沒有到 4 萬。時薪無法比較；低於基本工資代表單位填錯，兩者都回傳 None。"""
        if self.period == "negotiable":
            return UNDISCLOSED
        if self.monthly_low is None or self.monthly_low < minimum_wage:
            return None
        return ABOVE if self.monthly_low >= 40_000 else BELOW

    def _monthly(self, amount: float | None) -> float | None:
        # 時薪、日薪、部分工時不換算：乘上假設工時會變成不存在的「月薪」
        if amount is None or self.period not in ("month", "year"):
            return None
        return amount / 12 if self.period == "year" else amount


NEGOTIABLE = Salary("negotiable", None, None)


def parse_legacy104(text: str) -> Salary:
    """2022 年 104 的寫法，例如「月薪35,000~50,000元」「月薪40,000元以上」。"""
    if text == "待遇面議":
        return NEGOTIABLE
    m = re.fullmatch(rf"({'|'.join(_LEGACY_PERIODS)}){_NUMBER}(?:~{_NUMBER})?元(以上)?", text)
    if not m:
        raise ValueError(f"看不懂的薪資：{text!r}")
    kind, low, high, open_ended = m.groups()
    top = None if open_ended else _number(high or low)
    return Salary(_LEGACY_PERIODS[kind], _number(low), top)


def parse_yourator(text: str) -> Salary:
    """Yourator 的寫法，例如「NT$ 40,000 - 60,000 (月薪)」「NT$ 50,000 -  (月薪)」。"""
    if text.startswith("面議"):
        return NEGOTIABLE
    m = re.fullmatch(rf"NT\$ {_NUMBER} - {_NUMBER}?\s*\((.薪|論件計酬)\)", text)
    if not m:
        raise ValueError(f"看不懂的薪資：{text!r}")
    low, high, kind = m.groups()
    top = _number(high) if high else None
    return Salary(_PERIODS[kind], _number(low), None if top == _YOURATOR_NO_LIMIT else top)


def parse_taiwanjobs(kind: str, low: str, high: str) -> Salary:
    """台灣就業通的三個欄位：核薪方式、下限、上限；「-」代表沒填。"""
    if kind.startswith("依學經歷"):
        return NEGOTIABLE
    if kind not in _PERIODS:
        raise ValueError(f"看不懂的核薪方式：{kind!r}")
    return Salary(_PERIODS[kind], _number(low), None if high == "-" else _number(high))


def _number(text: str) -> float:
    return float(text.replace(",", ""))
