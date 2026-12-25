from dataclasses import replace

import pytest

from jobmarket.http import PoliteClient
from jobmarket.jobs import Job, from_taiwanjobs, from_yourator, merge_same_role
from jobmarket.salary import Salary
from jobmarket.sources.taiwanjobs import Vacancy
from jobmarket.sources.yourator import Listing

BI_ENGINEER = Job(
    source="Yourator",
    title="BI 數據分析工程師",
    company="甲公司",
    cities=("台北市",),
    family="資料分析／BI",
    salary=Salary("month", 40000, 60000),
    min_years=2,
    min_education="大學",
    skills=("SQL",),
    posted="2026-12-01",
    url="https://example.test/1",
)


def test_same_role_in_several_cities_becomes_one_job():
    [merged] = merge_same_role(
        [
            replace(BI_ENGINEER, title="【台北】BI 數據分析工程師", cities=("新北市",)),
            replace(
                BI_ENGINEER,
                title="【新竹】BI 數據分析工程師",
                cities=("新竹市",),
                skills=("Python", "SQL"),
            ),
            replace(
                BI_ENGINEER,
                title="【Kaohsiung】BI 數據分析工程師",
                cities=("高雄市",),
                posted="2026-12-09",
            ),
        ]
    )
    assert merged.title == "BI 數據分析工程師"
    assert merged.cities == ("新北市", "新竹市", "高雄市")
    assert merged.skills == ("Python", "SQL")
    assert merged.posted == "2026-12-09"
    assert merged.postings == 3


@pytest.mark.parametrize(
    "other",
    [
        replace(BI_ENGINEER, company="乙公司"),
        replace(BI_ENGINEER, title="資深 BI 數據分析工程師"),
        replace(BI_ENGINEER, salary=Salary("month", 50000, 60000)),
    ],
)
def test_different_company_level_or_pay_stays_separate(other):
    assert len(merge_same_role([BI_ENGINEER, other])) == 2


def test_brackets_that_are_not_places_are_kept():
    [merged] = merge_same_role([replace(BI_ENGINEER, title="[RD-0049]數據工程師 (可遠端)")])
    assert merged.title == "[RD-0049]數據工程師 (可遠端)"


def test_yourator_opens_only_pages_that_could_be_data_jobs(server, tmp_path, fixture_text):
    page = fixture_text("yourator_job.html")
    server.script = {
        "/jobs/1": [(200, page)],
        "/jobs/2": [(200, page.replace("數據分析經驗", "產業研究經驗"))],
    }

    def listing(id, title, salary):
        return Listing(id, title, "甲公司", "臺北市", salary, f"{server.url}/jobs/{id}")

    [job] = from_yourator(
        PoliteClient(tmp_path, min_interval=0),
        [
            listing(1, "數據分析師", "NT$ 50,000 -  (月薪)"),
            listing(2, "產業分析師", "面議（經常性薪資達4萬元）"),  # 內文不支持，剔除
            listing(3, "門市人員", "NT$ 32,000 -  (月薪)"),
        ],
    )
    assert [path for path, _ in server.requests] == ["/jobs/1", "/jobs/2"]
    assert (job.title, job.cities) == ("數據分析師", ("台北市",))
    assert job.salary == Salary("month", 50000, None)
    assert (job.min_years, job.min_education) == (3, None)
    # 導覽列、福利、相關推薦裡的 Hadoop、Excel、Spark 不算
    assert job.skills == ("Python", "SQL", "Tableau", "視覺化／儀表板")


def test_overseas_postings_are_left_out(server, tmp_path):
    # 不屬於台灣的就業市場，薪資也常是外幣
    pay = "NT$ 250,000 -  (月薪)"
    overseas = Listing(1, "數據分析師", "甲公司", "海外", pay, f"{server.url}/jobs/1")
    assert from_yourator(PoliteClient(tmp_path, min_interval=0, backoff=0), [overseas]) == []


def vacancy(title, detail):
    return Vacancy(
        id="9",
        title=title,
        company="乙公司",
        category="資訊／軟體／系統",
        subcategory="資料庫管理人員",
        place="台南市永康區",
        work_type="全職",
        detail=detail,
        experience="1年以上",
        education="碩士",
        salary=Salary("month", 40000, 65000),
        updated="2026-12-20",
        url="https://job.example/9",
    )


def test_government_vacancies_use_their_official_fields():
    [job] = from_taiwanjobs(
        [vacancy("數據分析工程師", "具 Python 能力，熟悉機器學習，3年以上尤佳")]
    )
    assert (job.source, job.cities, job.url) == ("台灣就業通", ("台南市",), "https://job.example/9")
    assert (job.min_years, job.min_education) == (1, "碩士")
    assert job.skills == ("Python", "機器學習")
    assert job.posted == "2026-12-20"


def test_data_title_without_a_single_data_skill_is_not_a_data_job():
    # 真實案例：職稱是「資料庫管理人員」，內容是公文收發與記帳
    assert from_taiwanjobs([vacancy("資料庫管理人員", "公文收發、會議紀錄、編製記帳憑證")]) == []
