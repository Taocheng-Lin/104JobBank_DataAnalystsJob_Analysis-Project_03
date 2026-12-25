import json
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from jobmarket.analysis import summarise
from jobmarket.legacy import load_2022, recheck
from jobmarket.report import render
from jobmarket.snapshot import latest, load
from tests.test_analysis import jobs, snapshot

DATA = Path(__file__).parents[1] / "data"


@pytest.fixture(scope="module")
def legacy():
    old = DATA / "legacy-2022"
    return recheck(load_2022(old / "raw_2022-05.csv"), load_2022(old / "raw_2022-06.csv"))


@pytest.fixture(scope="module")
def summary(legacy):
    return summarise(load(latest(DATA / "snapshots")), legacy)


@pytest.fixture(scope="module")
def page(summary):
    return BeautifulSoup(render(summary), "html.parser")


def number(style, name):
    return float(re.search(rf"--{name}:\s*([\d.]+)", style)[1])


def test_page_needs_nothing_from_the_network(page):
    assert not page.select("script[src], link[href], img[src], iframe, object")
    assert "url(" not in page.style.string
    policy = page.select_one('meta[http-equiv="Content-Security-Policy"]')["content"]
    assert policy.startswith("default-src 'none'")


def test_text_from_job_adverts_cannot_become_markup(legacy):
    evil = "</script><img src=x onerror=alert(1)>"
    s = snapshot(jobs=jobs({"title": evil, "company": evil}))
    page = BeautifulSoup(render(summarise(s, legacy)), "html.parser")
    assert not page.select("img")
    assert json.loads(page.select_one("#data").string)["jobs"][0]["title"] == evil


def test_share_bars_are_as_long_as_the_number_beside_them(page):
    bars = page.select(".share .bar")
    assert len(bars) >= 35
    for bar in bars:
        cell = bar.find_parent("td")
        value, low, high = (number(cell.select_one(".track")["style"], x) for x in "vlh")
        assert cell.select_one(".value").get_text(strip=True) == f"{value:.0%}"
        assert low <= value <= high


def test_pay_level_blocks_fill_the_bar_and_add_up_to_the_total(page):
    bars = page.select(".stack")
    assert len(bars) == 4  # 2026 三組、2022 一組
    for bar in bars:
        hidden, above, below = (number(x["style"], "v") for x in bar.select(".level"))
        assert hidden + above + below == pytest.approx(1, abs=0.001)
        total = bar.find_parent("td").select_one(".value").get_text(strip=True)
        assert total == f"{hidden + above:.0%}"


def test_wage_bars_share_one_scale(page, summary):
    drawn = [number(x["style"], "v") for x in page.select("[data-figure=wages] .track")]
    annual = [w["annual"] for w in summary["wages"]]
    assert drawn == pytest.approx([a / max(annual) for a in annual], abs=0.001)


def test_wages_say_which_year_and_which_kind_of_pay(page, summary):
    """月薪是調查當年 7 月的經常性薪資，年薪是前一年整年，不能標成同一年。"""
    survey = summary["wages"][0]
    text = page.select_one("[data-figure=wages]").get_text().replace("\N{NO-BREAK SPACE}", " ")
    assert survey["annual_year"] == survey["year"] - 1
    assert f"{survey['annual_year']} 年平均年薪" in text
    assert f"{survey['year']} 年 7 月" in text
    assert "經常性月薪" in text


def test_every_answer_at_the_top_links_to_its_evidence(page):
    links = page.select("#answers a")
    assert len(links) >= 5
    for link in links:
        assert page.select_one(f"section{link['href']}"), link["href"]


def test_answers_quote_the_analysis(page, summary):
    text = page.select_one("#answers").get_text()
    for group in summary["reach_40k"]:
        assert f"{group['share']:.0%}" in text
    top = summary["skills"][0]
    assert f"{top['name']}" in text
    assert f"{top['jobs'] / summary['counts']['jobs']:.0%}" in text


def test_2022_conclusions_are_quoted_and_judged(page):
    rows = page.select("[data-figure=verdicts] tbody tr")
    assert [r.select_one(".verdict").get_text(strip=True) for r in rows] == [
        "成立",
        "部分成立",
        "不成立",
        "成立",
        "不成立",
        "部分成立",
    ]
    assert "過半數(54%)的職缺薪資範圍落在33k~47k區間" in rows[4].get_text()


def verdict_text(page, conclusion):
    [row] = [r for r in page.select("[data-figure=verdicts] tbody tr") if conclusion in r.th.text]
    return row.td.get_text().replace("\N{NO-BREAK SPACE}", " ")


def test_senior_pay_names_the_month_and_agrees_with_the_table_below(page, legacy):
    """5 月和 6 月的中位數不同；不寫月份，看起來會和下方 5 月的表互相矛盾。"""
    text = verdict_text(page, "工作5年以上")
    june, may = (legacy[f"{month}_experience"][-1]["pay"] for month in ("june", "may"))
    assert june["value"] != may["value"]
    assert re.search(rf"6 月[^；]*{june['n']} 筆[^；]*{june['value']:,.0f} 元", text)
    assert re.search(rf"5 月[^；]*{may['n']} 筆[^；]*{may['value']:,.0f} 元", text)
    below = page.select("[data-figure=old-years] tbody tr")[-1].get_text()
    assert f"{may['value']:,.0f}" in below


def test_industry_verdict_quotes_the_three_largest_in_order(page, legacy):
    text = verdict_text(page, "工商顧問服務業居多")
    places = [text.index(f"{x['name']}（{x['n']} 筆）") for x in legacy["industries_data"][:3]]
    assert places == sorted(places)


def test_merged_postings_are_accounted_for(page, summary):
    counts = summary["counts"]
    assert counts["postings"] > counts["jobs"]
    text = page.select_one("#method").get_text().replace("\N{NO-BREAK SPACE}", " ")
    assert f"{counts['postings']} 筆刊登算成 {counts['jobs']} 個職缺" in text


def test_every_number_in_the_page_was_filled_in(page):
    text = page.get_text()
    assert not re.search(r"\b(?:None|nan|inf|undefined)\b|\{\{", text)


def test_numbers_stay_on_the_same_line_as_their_units(page):
    assert "4 萬" in page.main.get_text()
    assert not re.search(r"\d [一-鿿]", page.main.get_text())


def test_chart_marks_sit_inside_table_cells(page):
    """長條會被標成圖片讓報讀軟體讀出數字；標在儲存格本身，表格就少一格。"""
    marks = page.select("[data-value]")
    assert marks
    assert not [m for m in marks if m.name in ("td", "th")]
