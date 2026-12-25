import json
from dataclasses import fields

import pandas as pd
import pytest

from jobmarket.analysis import summarise
from jobmarket.snapshot import Snapshot
from jobmarket.sources.wages import Wage

MONTH, HOUR, HIDDEN = "month", "hour", "negotiable"


def jobs(*rows):
    base = {
        "source": "Yourator",
        "title": "數據分析師",
        "company": "甲公司",
        "cities": "台北市",
        "family": "資料分析／BI",
        "period": MONTH,
        "low": 50000.0,
        "high": None,
        "min_years": 2,
        "min_education": "大學",
        "skills": "SQL",
        "posted": "2026-12-01",
        "url": "https://example.test/1",
        "postings": 1,
    }
    d = pd.DataFrame([base | r for r in rows])
    return d.astype({"min_years": "Int64", "high": "float64"})


def pay(*rows):
    return pd.DataFrame(rows, columns=["city", "period", "low"]).assign(id=1, high=None)


def snapshot(day="2026-12-24", **tables):
    defaults = {
        "jobs": jobs({}),
        "yourator": pay(("台北市", MONTH, 40000.0)),
        "taiwanjobs": pay(("台北市", MONTH, 30000.0)).assign(min_years=0, min_education="不拘"),
        "wages": pd.DataFrame(
            [(2025, "製造業", "資訊及通訊專業人員(含系統分析)", 100, 76000, 2024, 1444000)],
            columns=[f.name for f in fields(Wage)],
        ),
    }
    return Snapshot(day=day, **(defaults | tables))


def reach(result, name):
    return next(r for r in result["reach_40k"] if r["name"] == name)


def test_undisclosed_pay_counts_as_reaching_40000():
    s = snapshot(
        yourator=pay(
            ("台北市", MONTH, 39999.0), ("台北市", MONTH, 40000.0), ("台北市", HIDDEN, None)
        )
    )
    row = reach(summarise(s, {}), "Yourator 全部職缺")
    assert (row["hits"], row["n"]) == (2, 3)
    assert list(row["levels"].values()) == [1, 1, 1]


def test_hourly_overseas_and_mistyped_pay_stay_out_of_the_comparison():
    s = snapshot(
        yourator=pay(
            ("台北市", MONTH, 45000.0),
            ("台北市", HOUR, 250.0),
            (None, MONTH, 250000.0),  # 海外職缺，幣別不是台幣
            ("台南市", MONTH, 300.0),  # 時薪誤填成月薪
        )
    )
    assert reach(summarise(s, {}), "Yourator 全部職缺")["n"] == 1


def test_skills_are_counted_by_job_and_by_company():
    # 同一家公司開三個缺，不能讓它的工具看起來像業界標準
    s = snapshot(
        jobs=jobs(
            {"company": "甲", "skills": "Python、SQL"},
            {"company": "甲", "skills": "SQL"},
            {"company": "甲", "skills": "SQL"},
            {"company": "乙", "skills": "Python"},
        )
    )
    skills = {x["name"]: x for x in summarise(s, {})["skills"]}
    assert (skills["SQL"]["jobs"], skills["SQL"]["companies"]) == (3, 1)
    assert (skills["Python"]["jobs"], skills["Python"]["companies"]) == (2, 2)
    assert "Excel" not in skills


def test_market_pay_is_grouped_by_required_experience():
    s = snapshot(
        taiwanjobs=pd.DataFrame(
            {
                "city": "台北市",
                "period": MONTH,
                "low": [30000.0, 31000.0, 45000.0, 50000.0],
                "min_years": [0, 0, 5, 8],
                "min_education": ["不拘", "大學", "大學", "碩士"],
            }
        )
    )
    years = {x["label"]: x for x in summarise(s, {})["market_years"]}
    assert years["不拘"]["pay"]["value"] == 30500
    assert (years["5 年以上"]["reach_40k"]["hits"], years["5 年以上"]["pay"]["n"]) == (2, 2)
    assert "1 年" not in years  # 沒有資料的組別不硬湊一列


def test_result_can_be_written_into_the_page_as_json():
    result = summarise(snapshot(jobs=jobs({"min_years": None, "min_education": None})), {})
    again = json.loads(json.dumps(result, ensure_ascii=False, allow_nan=False))
    assert again["jobs"][0]["min_years"] is None
    assert again["jobs"][0]["skills"] == ["SQL"]


def test_missing_minimum_wage_stops_instead_of_using_an_old_one():
    with pytest.raises(KeyError, match="2031"):
        summarise(snapshot(day="2031-01-02"), {})


def test_cities_are_ranked_and_tiny_ones_left_out():
    # 只有兩筆職缺的縣市，比例沒有意義
    def city(name, low, n):
        return pd.DataFrame({"city": name, "period": MONTH, "low": [low] * n})

    market = pd.concat([city("屏東縣", 30000.0, 30), city("新竹市", 45000.0, 30)])
    market = pd.concat([market, city("連江縣", 60000.0, 2)], ignore_index=True)
    s = snapshot(taiwanjobs=market.assign(min_years=0, min_education="不拘"))
    assert [x["label"] for x in summarise(s, {})["market_cities"]] == ["新竹市", "屏東縣"]


def test_biggest_employer_is_named():
    s = snapshot(jobs=jobs({"company": "甲"}, {"company": "乙"}, {"company": "乙"}))
    assert summarise(s, {})["counts"]["top_company"] == {"name": "乙", "jobs": 2}


def test_yearly_pay_is_also_given_per_month():
    s = snapshot(jobs=jobs({"period": "year", "low": 1200000.0, "high": 1800000.0}, {}))
    yearly, monthly = summarise(s, {})["jobs"]
    assert (yearly["monthly_low"], yearly["monthly_high"]) == (100000, 150000)
    assert monthly["monthly_high"] is None


def test_requirements_are_shares_of_the_jobs_that_state_one():
    s = snapshot(
        jobs=jobs(
            {"min_years": 2, "min_education": "大學"},
            {"min_years": 5, "min_education": "碩士"},
            {"min_years": None, "min_education": None},
        )
    )
    stated = summarise(s, {})["requirements"]
    assert (stated["up_to_2_years"]["hits"], stated["up_to_2_years"]["n"]) == (1, 2)
    assert (stated["masters"]["hits"], stated["masters"]["n"]) == (1, 2)


def test_requirements_are_empty_when_no_job_states_one():
    s = snapshot(jobs=jobs({"min_years": None, "min_education": None}))
    assert summarise(s, {})["requirements"] == {"up_to_2_years": None, "masters": None}
