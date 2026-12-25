"""把一份快照整理成報告要用的數字。輸出全部是可以直接寫成 JSON 的基本型別。"""

from __future__ import annotations

import pandas as pd

from jobmarket.fields import EDUCATION_LEVELS
from jobmarket.pay import add_pay, by_experience, by_group, reach_40k
from jobmarket.salary import Salary
from jobmarket.snapshot import Snapshot
from jobmarket.stats import share

# 薪資調查沒有「資料分析師」這一類；這是包含資料庫人員、最接近的一類
_WAGE_OCCUPATION = "資訊及通訊專業人員"
# 職缺太少的縣市，比例的誤差比縣市之間的差距還大
_MIN_CITY_JOBS = 30


def summarise(snapshot: Snapshot, legacy: dict) -> dict:
    year = int(snapshot.day[:4])
    jobs = add_pay(snapshot.jobs, year)
    # 海外職缺的薪資常是日圓，不能和台幣比
    yourator = add_pay(snapshot.yourator[snapshot.yourator["city"].notna()], year)
    market = add_pay(snapshot.taiwanjobs, year)
    return {
        "day": snapshot.day,
        "counts": {
            "jobs": len(jobs),
            "postings": int(jobs["postings"].sum()),
            "companies": int(jobs["company"].nunique()),
            "top_company": _top_company(jobs),
            "yourator": len(snapshot.yourator),
            "taiwanjobs": len(snapshot.taiwanjobs),
        },
        "reach_40k": [
            {"name": "資料職缺", **reach_40k(jobs)},
            {"name": "Yourator 全部職缺", **reach_40k(yourator)},
            {"name": "台灣就業通 全部職缺", **reach_40k(market)},
        ],
        "requirements": _requirements(jobs),
        "market_years": by_experience(market),
        "market_education": by_group(
            {level: market[market["min_education"] == level] for level in EDUCATION_LEVELS}
        ),
        "market_cities": _by_city(market),
        "wages": _wages(snapshot.wages),
        "skills": _skills(jobs),
        "jobs": _rows(jobs),
        "legacy": legacy,
    }


def _top_company(jobs: pd.DataFrame) -> dict:
    counts = jobs["company"].value_counts()
    return {"name": str(counts.index[0]), "jobs": int(counts.iloc[0])}


def _requirements(jobs: pd.DataFrame) -> dict:
    """只以有寫條件的職缺為分母；沒寫不等於沒有要求。"""
    years = jobs["min_years"].dropna()
    education = jobs["min_education"].dropna()
    return {
        "up_to_2_years": share((years <= 2).sum(), len(years)) if len(years) else None,
        "masters": share(education.isin(("碩士", "博士")).sum(), len(education))
        if len(education)
        else None,
    }


def _by_city(market: pd.DataFrame) -> list[dict]:
    comparable = market[market["level"].notna()]
    groups = {str(city): d for city, d in comparable.groupby("city") if len(d) >= _MIN_CITY_JOBS}
    return sorted(by_group(groups), key=lambda row: -row["reach_40k"]["share"])


def _skills(jobs: pd.DataFrame) -> list[dict]:
    """每項技能有幾個職缺、幾家公司提到；公司數用來看出是不是少數雇主撐起來的。"""
    named = jobs.assign(name=jobs["skills"].str.split("、")).explode("name")
    counts = named.groupby("name")["company"].agg(jobs="size", companies="nunique")
    return [
        {"name": name, "jobs": int(row.jobs), "companies": int(row.companies)}
        for name, row in counts.sort_values(["jobs", "companies"], ascending=False).iterrows()
    ]


def _wages(wages: pd.DataFrame) -> list[dict]:
    d = wages[wages["occupation"].str.startswith(_WAGE_OCCUPATION)]
    return d.sort_values("annual", ascending=False).to_dict("records")


def _rows(jobs: pd.DataFrame) -> list[dict]:
    d = jobs.astype(object).where(jobs.notna(), None)
    return [
        {
            **{str(k): v for k, v in row.items()},
            "cities": (row["cities"] or "").split("、") if row["cities"] else [],
            "skills": row["skills"].split("、"),
            "monthly_high": Salary(row["period"], row["low"], row["high"]).monthly_high,
        }
        for row in d.to_dict("records")
    ]
