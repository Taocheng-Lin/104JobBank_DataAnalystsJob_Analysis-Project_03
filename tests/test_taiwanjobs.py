import pytest

from jobmarket.http import PoliteClient
from jobmarket.salary import Salary
from jobmarket.sources import taiwanjobs

HEADER = (
    "OCCU_DESC（職務名稱）,WK_TYPE（職務性質）,CJOB1_COUNT（職務大類別代碼）,"
    "CJOB_NAME1（職務大類別名稱）,CJOB2_COUNT（職務小類別代碼）,CJOB_NAME2（職務小類別名稱）,"
    "JOB_PERSON（雇用人數）,STOP_DATE（應徵截止日期）,JOB_DETAIL（工作內容）,CITYNAME（工作地點）,"
    "EXPERIENCE（工作經驗）,WKTIME（工作時間）,SALARYCD（核薪方式）,NT_L（薪資範圍下限）,"
    "NT_U（薪資範圍上限）,EDGRDESC（最低學歷要求）,URL_QUERY（職缺資料URL）,"
    "COMPNAME（公司名稱）,TRANDATE（職缺更新日期）"
)


def row(id, title="行政助理", category="01"):
    return (
        f'"{title}","全職","{category}","經營／行政／總務","{category}0206","行政助理","2",'
        f'"20270331","第一行\n第二行, 有逗號","台北市大安區","1年以上","日班","月薪","30000","-",'
        f'"專科","https://job.example/JobDetail.aspx?HIRE_ID={id}","範例公司","20261201"'
    )


def body(*rows):
    return (200, "﻿" + "\n".join((HEADER, *rows)) + "\n")


NOTHING_FOUND = (200, "\ufeff")  # 查無職缺時 API 連標題列都不給，只回一個 BOM


def path(**query):
    base = {"count": "3", "T": "CSV"}
    return "/ws?" + "&".join(f"{k}={v}" for k, v in {**query, **base}.items())


@pytest.fixture
def fetch(server, tmp_path):
    client = PoliteClient(tmp_path, min_interval=0, backoff=0)

    def run(cities=("01",)):
        return taiwanjobs.fetch_vacancies(client, cities, url=server.url + "/ws", limit=3)

    return run


@pytest.fixture
def empty_categories(server):
    for c in taiwanjobs.CATEGORIES:
        server.script[path(city="01", jobno=c)] = [NOTHING_FOUND]


def test_small_city_needs_a_single_request(server, fetch):
    server.script[path(city="01")] = [body(row(1), row(2))]
    assert len(fetch()) == 2
    assert len(server.requests) == 1


def test_city_is_always_named_because_the_default_is_taipei_only(server, fetch):
    # 不指定縣市時 API 只回台北市，文件沒有寫
    server.script[path(city="33")] = [body(row(1))]
    fetch(cities=("33",))
    assert all("city=33" in p for p, _ in server.requests)


def test_truncated_city_is_split_by_category_so_nothing_is_lost(server, fetch, empty_categories):
    server.script[path(city="01")] = [body(row(1), row(2), row(3))]
    server.script[path(city="01", jobno="01")] = [body(row(1), row(2))]
    server.script[path(city="01", jobno="16")] = [
        body(row(3, category="16"), row(4, category="16"))
    ]
    assert sorted(v.id for v in fetch()) == ["1", "2", "3", "4"]


def test_truncated_category_is_split_once_more(server, fetch, empty_categories):
    server.script[path(city="01")] = [body(row(1), row(2), row(3))]
    server.script[path(city="01", jobno="09")] = [body(row(1), row(2), row(3))]
    for i in range(1, 10):
        server.script[path(city="01", jobno=f"090{i}")] = [NOTHING_FOUND]
    server.script[path(city="01", jobno="0901")] = [body(row(1), row(2))]
    server.script[path(city="01", jobno="0902")] = [body(row(3), row(4))]
    assert len(fetch()) == 4


def test_split_that_misses_known_vacancies_is_an_error(server, fetch, empty_categories):
    # 代表職類代碼改了：寧可中斷，也不要默默少資料
    server.script[path(city="01")] = [body(row(1), row(2), row(3))]
    with pytest.raises(RuntimeError, match="漏掉 3 筆"):
        fetch()


def test_row_fields_are_normalised(server, fetch):
    server.script[path(city="01")] = [body(row(55, title="資料分析師"))]
    [v] = fetch()
    assert (v.id, v.title, v.place, v.company) == ("55", "資料分析師", "台北市大安區", "範例公司")
    assert v.salary == Salary("month", 30000, None)
    assert (v.experience, v.education, v.work_type) == ("1年以上", "專科", "全職")
    assert v.updated == "2026-12-01"
    assert v.detail == "第一行\n第二行, 有逗號"
    assert v.url == "https://job.example/JobDetail.aspx?HIRE_ID=55"
