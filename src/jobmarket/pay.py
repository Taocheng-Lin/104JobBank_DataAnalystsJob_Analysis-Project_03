"""起薪的比較口徑。2022 與 2026、三個來源都用同一套，數字才能放在一起看。

以「起薪下限」為準，不用上下限的平均：上限常常是「37,500～475,000」這種
連業績獎金都算進去的數字，平均下來不代表任何人拿到的薪水。
"""

from __future__ import annotations

import pandas as pd

from jobmarket.salary import ABOVE, LEVELS, UNDISCLOSED, Salary
from jobmarket.stats import median, share

# 每月基本工資（2024 年起改稱最低工資）
# https://www.mol.gov.tw/1607/28162/28166/28180/70460/76761/76833/post
MINIMUM_WAGE = {2022: 25_250, 2026: 29_500, 2027: 30_900}

EXPERIENCE_BANDS = (
    ("不拘", 0, 0),
    ("1 年", 1, 1),
    ("2 年", 2, 2),
    ("3–4 年", 3, 4),
    ("5 年以上", 5, 99),
)


def add_pay(d: pd.DataFrame, year: int) -> pd.DataFrame:
    """由 period、low 補上每月起薪 monthly_low 和起薪分級 level。"""
    if year not in MINIMUM_WAGE:
        raise KeyError(f"請先在 pay.MINIMUM_WAGE 補上 {year} 年的每月最低工資")
    salaries = [
        Salary(period, None if pd.isna(low) else float(low), None)
        for period, low in zip(d["period"], d["low"], strict=True)
    ]
    return d.assign(
        monthly_low=pd.Series([s.monthly_low for s in salaries], d.index, dtype="float64"),
        level=pd.Series([s.level(MINIMUM_WAGE[year]) for s in salaries], d.index, dtype="object"),
    )


def reach_40k(d: pd.DataFrame) -> dict:
    """起薪至少 4 萬的比例；時薪與填錯單位的職缺沒有分級，不列入分母。"""
    counts = {level: int((d["level"] == level).sum()) for level in LEVELS}
    return {
        **share(counts[ABOVE] + counts[UNDISCLOSED], sum(counts.values())),
        "levels": counts,
    }


def by_experience(d: pd.DataFrame) -> list[dict]:
    groups = {label: d[d["min_years"].between(lo, hi)] for label, lo, hi in EXPERIENCE_BANDS}
    return by_group(groups)


def by_group(groups: dict[str, pd.DataFrame]) -> list[dict]:
    """每組的起薪中位數（只看有寫的）和起薪至少 4 萬的比例（面議也算）。"""
    return [
        {
            "label": label,
            "pay": median(g.loc[g["level"].notna(), "monthly_low"].dropna()),
            "reach_40k": reach_40k(g),
        }
        for label, g in groups.items()
        if g["level"].notna().any()
    ]
