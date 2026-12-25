"""用真的 Chrome 操作報告，確認篩選後的數字和 Python 算的一樣。"""

import re
from urllib.parse import unquote, urlencode

import pytest
from playwright.sync_api import Error, sync_playwright

from jobmarket.analysis import summarise
from jobmarket.report import render
from jobmarket.snapshot import latest, load
from tests.test_analysis import jobs, snapshot
from tests.test_report import DATA, legacy  # noqa: F401

STILL = {"reduced_motion": "reduce"}  # 不要平滑捲動，量位置時才不會量到一半
DESK = {"viewport": {"width": 1440, "height": 900}, **STILL}
PHONE = {"viewport": {"width": 390, "height": 844}, "has_touch": True, "is_mobile": True, **STILL}


@pytest.fixture(scope="module")
def chrome():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome")
        except Error:
            pytest.skip("這台電腦沒有 Chrome")
        yield browser
        browser.close()


@pytest.fixture(scope="module")
def html_of(legacy):  # noqa: F811
    """把快照變成網頁。同一份快照只算一次。"""
    done = []

    def run(snap):
        for known, html in done:
            if known is snap:
                return html
        done.append((snap, render(summarise(snap, legacy))))
        return done[-1][1]

    return run


@pytest.fixture
def open_page(chrome, html_of, tmp_path):
    """打開某一份快照的報告；過程中只要有錯誤訊息或對外連線，測試就算失敗。"""
    problems, contexts = [], []

    def run(snap, device=DESK, **filters):
        file = tmp_path / "index.html"
        file.write_text(html_of(snap), "utf-8")
        contexts.append(chrome.new_context(**device))
        page = contexts[-1].new_page()
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
        page.on("request", lambda r: None if r.url.startswith("file:") else problems.append(r.url))
        page.goto(file.as_uri() + (f"#jobs?{urlencode(filters)}" if filters else ""))
        return page

    yield run
    for context in contexts:
        context.close()
    assert problems == []


@pytest.fixture(scope="module")
def real():
    return load(latest(DATA / "snapshots"))


def counts(page, figure):
    """圖表每一列的名稱和職缺數。"""
    rows = page.locator(f"[data-figure={figure}] tbody tr").all()
    return {r.locator("th").inner_text(): int(r.locator(".num").first.text_content()) for r in rows}


def found(page):
    return page.locator("#count").inner_text().replace("\N{NO-BREAK SPACE}", " ")


def box(page, selector):
    return page.locator(selector).first.bounding_box()


def bring_into_view(page, selector):
    """捲到看得見的位置，並等捲動事件跑完。"""
    page.locator(selector).first.scroll_into_view_if_needed()
    page.evaluate("() => new Promise((done) => requestAnimationFrame(() => setTimeout(done)))")


def tip(page):
    """提示框的文字；沒有顯示時是 None。"""
    shown = page.locator("#tip")
    return shown.inner_text() if shown.is_visible() else None


BAR = "[data-figure=years] .track"


def test_unfiltered_page_agrees_with_the_analysis(open_page, real, legacy):  # noqa: F811
    page = open_page(real)
    summary = summarise(real, legacy)
    total = summary["counts"]
    assert f"{total['jobs']} 個職缺，來自 {total['companies']} 家公司" in found(page)
    companies = page.locator("#skills tbody td:last-child").all_inner_texts()
    drawn = [
        (*row, int(n)) for row, n in zip(counts(page, "skills").items(), companies, strict=True)
    ]
    skills = [(s["name"], s["jobs"], s["companies"]) for s in summary["skills"]]
    assert len(drawn) >= 10
    assert drawn == skills[: len(drawn)]
    assert sum(counts(page, "job-years").values()) == total["jobs"]
    assert sum(counts(page, "job-education").values()) == total["jobs"]


@pytest.mark.parametrize("device", [DESK, PHONE], ids=["desk", "phone"])
def test_bars_are_drawn_as_long_as_the_numbers_say(open_page, real, device):
    page = open_page(real, device)
    drawn = page.evaluate(
        """() => {
          const width = (node) => node.getBoundingClientRect().width;
          const bars = [...document.querySelectorAll('.track')].map((track) =>
            [track.dataset.value, width(track.querySelector('.bar')) / track.clientWidth]);
          const blocks = [...document.querySelectorAll('.stack')].flatMap((stack) => {
            const levels = [...stack.querySelectorAll('.level:not([hidden])')];
            const all = levels.reduce((sum, level) => sum + width(level), 0);
            return levels.map((level) => [level.dataset.value, width(level) / all]);
          });
          return [...bars, ...blocks].filter(([value]) => value.endsWith('%'));
        }"""
    )
    assert len(drawn) >= 80
    for value, share in drawn:
        assert share * 100 == pytest.approx(int(value[:-1]), abs=0.9)


@pytest.mark.parametrize("width", [320, 390, 820, 1440])
def test_the_page_never_scrolls_sideways(open_page, real, width):
    page = open_page(real, {**DESK, "viewport": {"width": width, "height": 800}})
    page.click("[data-more=list]")
    page.click("[data-more=skills]")
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_numbers_drawn_by_the_script_stay_with_their_units(open_page, real):
    text = open_page(real).locator("main").evaluate("(main) => main.textContent")
    assert "個職缺，來自" in text
    assert not re.search(r"\d [一-鿿]", text)


def test_filters_combine(open_page, real):
    d = real.jobs
    fits = (
        (d["family"] == "資料工程")
        & d["cities"].str.contains("台北市")
        & ~(d["min_years"] > 2).fillna(False)  # 沒寫年資的也要列出
        & d["skills"].str.split("、").map(lambda s: {"Python", "SQL"} <= set(s))
    )
    page = open_page(real, family="資料工程", city="台北市", years=2, skills="Python,SQL")
    assert 0 < fits.sum() < len(d)
    assert f"{fits.sum()} 個職缺，來自 {d[fits]['company'].nunique()} 家公司" in found(page)
    assert page.locator(".chip").all_inner_texts() == ["Python", "SQL"]
    for figure in ("skills", "job-years", "job-education", "job-cities"):
        printed = page.locator(f"[data-figure={figure}] .track").all_inner_texts()
        shares = [n / fits.sum() * 100 for n in counts(page, figure).values()]
        assert [int(x[:-1]) for x in printed] == pytest.approx(shares, abs=0.5)


def test_half_percents_round_the_same_way_in_text_and_charts(open_page):
    # 8 個裡有 1 個是 12.5%：開頭的文字由 Python 產生，圖表由網頁裡的程式畫
    page = open_page(snapshot(jobs=jobs(*[{"skills": "SQL"}] * 7, {"skills": "SQL、Python"})))
    chart = page.locator("#skills tbody tr", has_text="Python").locator(".value").inner_text()
    assert f"Python（{chart}）" in page.locator("#answers").inner_text()


def test_my_education_hides_jobs_that_ask_for_more(open_page):
    asks = ({"min_education": e} for e in ("專科", "大學", "碩士", None))
    page = open_page(snapshot(jobs=jobs(*asks)))
    page.select_option("[name=education]", "大學")
    assert counts(page, "job-education") == {"專科": 1, "大學": 1, "碩士": 0, "未註明": 1}


def test_search_looks_at_titles_and_companies(open_page):
    d = jobs({"company": "國泰"}, {"title": "國泰專案 數據分析師"}, {"company": "別家"})
    page = open_page(snapshot(jobs=d))
    page.fill("[name=q]", "國泰 分析師")
    assert "有 2 個職缺" in found(page)


def test_disclosed_pay_is_drawn_and_hidden_pay_is_not(open_page):
    d = jobs(
        {"title": "年薪", "period": "year", "low": 1200000.0, "high": 1800000.0},
        {"title": "沒上限", "low": 45000.0},
        {"title": "面議", "period": "negotiable", "low": None},
    )
    page = open_page(snapshot(jobs=d))
    pay = page.locator("[data-figure=ranges] tbody .num").all_inner_texts()
    assert [re.sub(r"\s", " ", x) for x in pay] == ["10–15 萬", "4.5 萬以上"]
    row, bar = box(page, ".range"), box(page, ".range .span")  # 橫軸從 0 到 15 萬
    assert (bar["x"] - row["x"]) / row["width"] == pytest.approx(10 / 15, abs=0.01)
    assert bar["width"] / row["width"] == pytest.approx(5 / 15, abs=0.01)


def test_nothing_found_says_so_instead_of_showing_empty_charts(open_page, real):
    page = open_page(real, q="絕對沒有這個職稱")
    assert page.locator("#nothing").is_visible()
    assert page.locator("#results").is_hidden()


def test_unknown_filters_in_the_address_are_ignored(open_page, real):
    page = open_page(real, family="不存在", skills="也不存在")
    assert f"有 {len(real.jobs)} 個職缺" in found(page)


def test_job_text_is_shown_as_text_and_bad_links_are_dropped(open_page):
    evil = "<img src=x onerror=\"document.title='hacked'\">"
    page = open_page(snapshot(jobs=jobs({"title": evil, "company": evil, "url": "javascript:1"})))
    assert evil in page.locator("[data-figure=list] tbody th").inner_text()
    assert page.locator("img, a[href^=javascript]").count() == 0
    assert "hacked" not in page.title()


def test_a_second_click_on_a_skill_undoes_the_first(open_page, real):
    asks_python = real.jobs["skills"].str.split("、").map(lambda s: "Python" in s).sum()
    page = open_page(real)
    page.click("#skills [data-skill=Python]")
    assert f"有 {asks_python} 個職缺" in found(page)
    assert page.url.endswith("#jobs?skills=Python")
    page.click(".chip")
    assert f"有 {len(real.jobs)} 個職缺" in found(page)
    assert page.url.endswith("#jobs")


def test_reset_clears_the_fields_and_the_skills(open_page, real):
    page = open_page(real, family="資料工程", skills="SQL")
    assert "family=資料工程" in unquote(page.url)
    page.click("[type=reset]")
    page.locator(".chip").wait_for(state="detached")
    assert f"有 {len(real.jobs)} 個職缺" in found(page)
    assert page.input_value("[name=family]") == ""


def test_closing_a_long_list_keeps_the_reader_beside_it(open_page, real):
    page = open_page(real)
    page.click("[data-more=list]")
    assert page.locator("[data-figure=list] tbody tr").count() == len(real.jobs)
    page.click("[data-more=list]")
    assert page.locator("[data-figure=list] tbody tr").count() == 10
    assert 0 < box(page, "[data-more=list]")["y"] < 900


def test_new_results_are_shown_from_the_start(open_page, real):
    page = open_page(real)
    page.locator("[data-more=list]").scroll_into_view_if_needed()
    page.fill("[name=q]", "分析")
    bar = box(page, "#filters")
    assert bar["y"] >= 0
    assert bar["y"] + bar["height"] <= box(page, "#count")["y"] < 450


def test_hovering_a_bar_shows_the_numbers_behind_it(open_page, real):
    page = open_page(real)
    bring_into_view(page, BAR)
    page.hover(BAR)
    assert "信賴區間" in (tip(page) or "")
    page.click(BAR)
    page.mouse.move(1, 1)
    assert tip(page) is None


def test_tapping_a_bar_shows_the_numbers_behind_it(open_page, real):
    page = open_page(real, PHONE)
    bring_into_view(page, BAR)
    page.tap(BAR)
    assert "信賴區間" in (tip(page) or "")
    page.tap("[data-figure=years] h3")
    assert tip(page) is None


def test_arrow_keys_follow_the_rows_and_columns(open_page, real):
    page = open_page(real)
    page.focus(BAR)
    path = []
    for key in ("ArrowDown", "ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"):
        page.keyboard.press(key)
        path.append(
            page.evaluate(
                """() => {
                  const cell = document.activeElement.closest('td');
                  return [cell.parentElement.rowIndex, cell.cellIndex];
                }"""
            )
        )
    share, median = 1, 3
    assert path == [[2, share], [2, median], [3, median], [3, share], [2, share]]


def test_the_tip_stays_with_the_bar_chosen_by_keyboard(open_page, real):
    page = open_page(real)
    bring_into_view(page, BAR)
    page.focus(BAR)
    page.keyboard.press("ArrowDown")
    before = box(page, "#tip")["y"] - box(page, ":focus")["y"]
    start = page.evaluate("scrollY")
    page.mouse.wheel(0, 150)
    page.wait_for_function("start => scrollY === start + 150", arg=start)
    assert tip(page)
    assert box(page, "#tip")["y"] - box(page, ":focus")["y"] == pytest.approx(before, abs=1)
    page.keyboard.press("Escape")
    assert tip(page) is None


def test_keyboard_focus_is_never_under_the_sticky_filters(open_page, real):
    page = open_page(real)
    page.locator("[data-more=list]").scroll_into_view_if_needed()
    page.focus("[data-more=list]")
    page.keyboard.press("Tab")
    for _ in range(12):  # 倒著走回清單上方，焦點會從畫面上緣出現
        page.keyboard.press("Shift+Tab")
        bar = box(page, "#filters")
        assert box(page, ":focus")["y"] >= bar["y"] + bar["height"]
