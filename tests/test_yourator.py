import json

import pytest

from jobmarket.http import PoliteClient
from jobmarket.sources import yourator


def listing(id, name="資料分析師", **extra):
    return {
        "id": id,
        "name": name,
        "path": f"/companies/demo/jobs/{id}",
        "salary": "NT$ 40,000 - 60,000 (月薪)",
        "lastActiveAt": "一週內更新",
        "location": "臺北市",
        "companyId": 9,
        "tags": ["SQL"],
        "company": {"id": 9, "path": "/companies/demo", "brand": "範例公司"},
        "thirdPartyUrl": None,
        "externalSource": None,
        **extra,
    }


def page(jobs, more):
    return (200, json.dumps({"payload": {"hasMore": more, "jobs": jobs}}))


def test_walks_every_page_until_the_site_says_there_is_no_more(server, tmp_path):
    server.script = {
        "/api/v4/jobs?page=1": [page([listing(1), listing(2)], True)],
        "/api/v4/jobs?page=2": [page([listing(3)], False)],
    }
    client = PoliteClient(tmp_path, min_interval=0)
    jobs = yourator.fetch_listings(client, base_url=server.url)
    assert [j.id for j in jobs] == [1, 2, 3]


def test_job_shifted_onto_the_next_page_while_crawling_is_counted_once(server, tmp_path):
    server.script = {
        "/api/v4/jobs?page=1": [page([listing(1), listing(2)], True)],
        "/api/v4/jobs?page=2": [page([listing(2), listing(3)], False)],
    }
    client = PoliteClient(tmp_path, min_interval=0)
    assert len(yourator.fetch_listings(client, base_url=server.url)) == 3


def test_listing_keeps_the_facts_needed_later(server, tmp_path):
    server.script = {"/api/v4/jobs?page=1": [page([listing(7, name="BI 分析師")], False)]}
    client = PoliteClient(tmp_path, min_interval=0)
    [job] = yourator.fetch_listings(client, base_url=server.url)
    assert (job.title, job.company, job.city) == ("BI 分析師", "範例公司", "臺北市")
    assert job.salary_text == "NT$ 40,000 - 60,000 (月薪)"
    assert job.url == server.url + "/companies/demo/jobs/7"


def test_job_page_is_split_into_duties_requirements_and_bonus(fixture_text):
    detail = yourator.parse_job_page(fixture_text("yourator_job.html"))
    assert detail.duties == "1.建立 Tableau 儀表板\n2.撰寫報告\n並簡報"
    assert detail.requirements == "具備3年以上數據分析經驗\n熟悉 SQL"
    assert detail.bonus == "會 Python"
    assert detail.date_posted == "2026-12-17"
    assert detail.employment_type == "FULL_TIME"


def test_benefits_and_recommended_jobs_never_leak_into_job_text(fixture_text):
    detail = yourator.parse_job_page(fixture_text("yourator_job.html"))
    text = detail.duties + detail.requirements + detail.bonus
    for elsewhere in ("Excel", "Spark", "Hadoop"):
        assert elsewhere not in text


def test_missing_bonus_section_is_empty(fixture_text):
    html = fixture_text("yourator_job.html").replace("加分條件", "其他")
    assert yourator.parse_job_page(html).bonus == ""


def test_changed_page_layout_fails_loudly():
    with pytest.raises(ValueError, match="版面"):
        yourator.parse_job_page("<html><body>全新設計</body></html>")
