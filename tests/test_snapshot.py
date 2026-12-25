from pathlib import Path

import pandas as pd
import pytest

from jobmarket.fields import clean_title
from jobmarket.jobs import Job
from jobmarket.salary import Salary
from jobmarket.snapshot import Snapshot, build, latest, load, save
from jobmarket.sources.taiwanjobs import Vacancy
from jobmarket.sources.wages import Wage
from jobmarket.sources.yourator import Listing


def job(**changes):
    return Job(
        **{
            "source": "Yourator",
            "title": "數據分析師",
            "company": "甲公司",
            "cities": ("台北市", "高雄市"),
            "family": "資料分析／BI",
            "salary": Salary("month", 40000, None),
            "min_years": None,
            "min_education": None,
            "skills": ("Python", "SQL"),
            "posted": "2026-12-01",
            "url": "https://example.test/1",
            "postings": 2,
        }
        | changes
    )


@pytest.fixture
def snapshot() -> Snapshot:
    return build(
        "2026-12-24",
        jobs=[job(), job(title="資料工程師", min_years=0, min_education="不拘")],
        listings=[
            Listing(1, "門市人員", "乙公司", "臺北市", "NT$ 32,000 -  (月薪)", "https://y.test/1"),
            Listing(2, "業務", "丙公司", "海外", "面議（經常性薪資達4萬元）", "https://y.test/2"),
        ],
        vacancies=[
            Vacancy(
                id="9",
                title="行政助理",
                company="丁公司",
                category="經營／行政／總務",
                subcategory="行政助理",
                place="台南市永康區",
                work_type="全職",
                detail="這是一整段徵才文案",
                experience="1年以上",
                education="專科",
                salary=Salary("month", 30000, 33000),
                updated="2026-12-20",
                url="https://job.example/9",
            )
        ],
        wages=[Wage(2025, "金融及保險業", "專業人員", 55424, 74567, 2024, 1_386_000)],
    )


def test_everything_survives_saving_and_loading(snapshot, tmp_path):
    save(snapshot, tmp_path)
    again = load(tmp_path / "2026-12-24")
    assert again.day == "2026-12-24"
    for name in ("jobs", "yourator", "taiwanjobs", "wages"):
        pd.testing.assert_frame_equal(getattr(again, name), getattr(snapshot, name))


def test_not_stated_and_no_experience_needed_stay_different(snapshot, tmp_path):
    save(snapshot, tmp_path)
    years = load(tmp_path / "2026-12-24").jobs["min_years"]
    assert years.isna().tolist() == [True, False]
    assert years[1] == 0


def test_advert_text_never_reaches_the_repository(snapshot, tmp_path):
    save(snapshot, tmp_path)
    for name in ("jobs", "yourator", "taiwanjobs", "wages"):
        assert "文案" not in getattr(load(tmp_path / "2026-12-24"), name).to_csv()
    # Yourator 的非資料職缺只留薪資，不留是哪家公司的什麼職缺
    assert set(snapshot.yourator.columns) == {"id", "city", "period", "low", "high"}


def test_published_titles_carry_no_contact_details():
    """資料檔推上去就永久公開；重跑一次遮蔽不該再改到任何職稱。"""
    folders = [p for p in (Path(__file__).parents[1] / "data/snapshots").iterdir() if p.is_dir()]
    assert folders
    for folder in folders:
        published = load(folder)
        for titles in (published.jobs["title"], published.taiwanjobs["title"]):
            assert not [t for t in titles.dropna() if clean_title(t) != t]


def test_saving_twice_gives_identical_files_so_git_stays_quiet(snapshot, tmp_path):
    save(snapshot, tmp_path / "a")
    save(snapshot, tmp_path / "b")
    for f in sorted((tmp_path / "a/2026-12-24").iterdir()):
        assert f.read_bytes() == (tmp_path / "b/2026-12-24" / f.name).read_bytes()


def test_latest_snapshot_is_picked_by_date(tmp_path):
    for day in ("2026-09-30", "2026-12-24", "2025-12-31"):
        (tmp_path / day).mkdir()
    assert latest(tmp_path).name == "2026-12-24"
    with pytest.raises(FileNotFoundError, match="jobmarket fetch"):
        latest(tmp_path / "2026-12-24")
