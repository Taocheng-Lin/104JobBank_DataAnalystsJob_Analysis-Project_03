"""2022 年 104 的原始資料，以及當時五個結論的重新檢驗。

- 2022-05：3,000 筆，含面議。
- 2022-06：638 筆，搜尋時勾了「有寫薪資」，當年的簡報用的是這一份。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from jobmarket.fields import city, education, experience_years
from jobmarket.pay import add_pay, by_experience, by_group, reach_40k
from jobmarket.roles import classify
from jobmarket.salary import UNDISCLOSED, parse_legacy104
from jobmarket.stats import permutation_p, share


def load_2022(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, encoding="utf-8-sig", dtype=str).apply(lambda c: c.str.strip())
    raw = raw.drop_duplicates()
    salaries = raw["salary"].map(parse_legacy104)
    d = pd.DataFrame(
        {
            "title": raw["job_title"],
            "company": raw["company"],
            "industry": raw["jobtype"],
            "city": raw["region"].map(city),
            "min_years": raw["working_Exp"].map(experience_years),
            "min_education": raw["edu_level"].map(education),
            "period": salaries.map(lambda s: s.period),
            "low": salaries.map(lambda s: s.low),
            "high": salaries.map(lambda s: s.high),
            "family": raw["job_title"].map(classify),
        }
    )
    return add_pay(d[d["city"].notna()].reset_index(drop=True), 2022)


def recheck(may: pd.DataFrame, june: pd.DataFrame) -> dict:
    may_data = may[may["family"].notna() & may["level"].notna()]
    june_data = june[june["family"].notna()]
    in_band = _old_average(may_data).between(33_000, 47_000).sum()
    hidden = (may_data["level"] == UNDISCLOSED).sum()
    return {
        "june_total": len(june),
        "june_data": len(june_data),
        "old_band_share": _old_band_share(june),
        "band_bounds": [float(in_band / len(may_data)), float((in_band + hidden) / len(may_data))],
        "cities": _top(june_data["city"]),
        "up_to_3_years": share((june_data["min_years"] <= 3).sum(), len(june_data)),
        "industries_all": _top(june["industry"]),
        "industries_data": _top(june_data["industry"]),
        "may_reach_40k": reach_40k(may_data),
        "may_experience": by_experience(may_data),
        "june_experience": by_experience(june_data),
        "may_education": _education_gap(may_data),
        "june_education": _education_gap(june_data),
    }


def _education_gap(d: pd.DataFrame) -> dict:
    """大學與碩士的起薪差異；p 值只拿同年資的職缺互相比較。"""
    d = d[d["min_education"].isin(("大學", "碩士")) & d["level"].notna()]
    years = pd.cut(d["min_years"], [-1, 0, 2, 4, 99]).astype(str)
    # 面議至少 4 萬：以 4 萬計，排名上仍高於所有未滿 4 萬的職缺
    floor = d["monthly_low"].fillna(40_000).clip(upper=40_000)
    return {
        "groups": by_group({e: d[d["min_education"] == e] for e in ("大學", "碩士")}),
        "p_same_years": permutation_p(floor, d["min_education"], "碩士", strata=years),
    }


def _old_average(d: pd.DataFrame) -> pd.Series:
    """2022 版的算法：（下限＋上限）÷ 2；沒有上限就當作上限等於下限。"""
    months = d["period"].map({"month": 1, "year": 12})
    return (d["low"] + d["high"].fillna(d["low"])) / 2 / months


def _old_band_share(june: pd.DataFrame) -> float:
    """照 2022 版的規則重算「33k~47k 佔比」：時薪 ×160、日薪 ×20，刪掉論件計酬與講師。"""
    d = june[(june["period"] != "piece") & ~june["title"].str.contains("講師")]
    monthly = d["period"].map({"month": 1, "year": 1 / 12, "hour": 160, "day": 20})
    average = (d["low"] + d["high"].fillna(d["low"])) / 2 * monthly
    return float(((average > 33_000) & (average <= 47_000)).mean())


def _top(column: pd.Series, k: int = 6) -> list[dict]:
    return [{"name": str(name), "n": int(n)} for name, n in column.value_counts().head(k).items()]
