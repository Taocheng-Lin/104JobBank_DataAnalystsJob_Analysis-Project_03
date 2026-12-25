from pathlib import Path

import pytest

from jobmarket.legacy import load_2022, recheck

DATA = Path(__file__).parents[1] / "data/legacy-2022"

HEADER = "job_title,company,jobtype,region,working_Exp,edu_level,salary\n"


@pytest.fixture
def load_rows(tmp_path):
    def run(*rows):
        file = tmp_path / "raw.csv"
        file.write_text(HEADER + "\n".join(rows), "utf-8-sig")
        return load_2022(file)

    return run


def test_reads_the_2022_columns(load_rows):
    company = '"甲公司\n                    "'  # 104 的公司名稱尾巴帶著換行和一串空白
    d = load_rows(f'數據分析師,{company},銀行業,台北市中山區,2年以上,碩士,"月薪35,000~50,000元"')
    row = d.iloc[0]
    assert (row.title, row.company, row.industry) == ("數據分析師", "甲公司", "銀行業")
    assert (row.city, row.min_years, row.min_education) == ("台北市", 2, "碩士")
    assert (row.period, row.low, row.high) == ("month", 35000, 50000)
    assert row.family == "資料分析／BI"


def test_repeated_adverts_and_overseas_jobs_are_dropped(load_rows):
    d = load_rows(
        "數據分析師,甲公司,銀行業,台北市中山區,2年以上,大學,待遇面議",
        "數據分析師,甲公司 ,銀行業,台北市中山區,2年以上,大學,待遇面議",
        "數據分析師,甲公司,銀行業,越南胡志明市,2年以上,大學,待遇面議",
    )
    assert len(d) == 1


@pytest.fixture(scope="module")
def checked():
    return recheck(load_2022(DATA / "raw_2022-05.csv"), load_2022(DATA / "raw_2022-06.csv"))


def test_old_headline_number_can_be_reproduced(checked):
    # 2022 版簡報寫「過半數（54%）落在 33k~47k」；先證明能算出同一個數字，才有資格說它有問題
    assert checked["old_band_share"] == pytest.approx(0.54, abs=0.01)


def test_only_a_third_of_the_old_sample_is_data_work(checked):
    assert checked["june_total"] == 632
    assert checked["june_data"] == 211


def test_undisclosed_pay_is_counted_as_at_least_40000(checked):
    may = checked["may_reach_40k"]
    assert may["levels"]["面議（依法至少 4 萬）"] == 279
    assert (may["hits"], may["n"]) == (344, 457)


def test_masters_degree_pays_more_among_jobs_asking_the_same_experience(checked):
    # 2022 版寫「大學與碩士薪資無顯著差異」；兩個月的資料都推翻這句話
    assert checked["june_education"]["p_same_years"] < 0.05
    assert checked["may_education"]["p_same_years"] < 0.001
