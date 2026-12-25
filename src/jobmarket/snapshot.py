"""某一天的資料快照。只存事實欄位，不存徵才文案，才能放進公開的 repo。
職稱裡的電話和信箱會遮成「…」。

data/snapshots/<日期>/
    jobs.csv            資料職缺（分析的主角），含原文連結
    yourator.csv.gz     Yourator 全站職缺的縣市與薪資，當作同平台的對照
    taiwanjobs.csv.gz   台灣就業通全部職缺，當作全市場的對照
    wages.csv           勞動部職類別薪資調查
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from jobmarket.fields import city, clean_title, education, experience_years
from jobmarket.jobs import Job
from jobmarket.salary import Salary, parse_yourator
from jobmarket.sources.taiwanjobs import Vacancy
from jobmarket.sources.wages import Wage
from jobmarket.sources.yourator import Listing

_PAY = {"period": "str", "low": "float64", "high": "float64"}
_SCHEMAS = {
    "jobs": {
        "source": "str",
        "title": "str",
        "company": "str",
        "cities": "str",
        "family": "str",
        **_PAY,
        "min_years": "Int64",
        "min_education": "str",
        "skills": "str",
        "posted": "str",
        "url": "str",
        "postings": "int64",
    },
    "yourator": {"id": "int64", "city": "str", **_PAY},
    "taiwanjobs": {
        "id": "str",
        "title": "str",
        "category": "str",
        "subcategory": "str",
        "city": "str",
        "work_type": "str",
        "min_years": "Int64",
        "min_education": "str",
        **_PAY,
        "updated": "str",
    },
    "wages": {
        "year": "int64",
        "industry": "str",
        "occupation": "str",
        "headcount": "int64",
        "monthly": "int64",
        "annual_year": "int64",
        "annual": "int64",
    },
}
_FILES = {
    "jobs": "jobs.csv",
    "yourator": "yourator.csv.gz",
    "taiwanjobs": "taiwanjobs.csv.gz",
    "wages": "wages.csv",
}


@dataclass(frozen=True)
class Snapshot:
    day: str
    jobs: pd.DataFrame
    yourator: pd.DataFrame
    taiwanjobs: pd.DataFrame
    wages: pd.DataFrame


def build(
    day: str,
    jobs: Iterable[Job],
    listings: Iterable[Listing],
    vacancies: Iterable[Vacancy],
    wages: Iterable[Wage],
) -> Snapshot:
    return Snapshot(
        day=day,
        jobs=_table("jobs", map(_job_row, jobs)),
        yourator=_table("yourator", map(_listing_row, listings)),
        taiwanjobs=_table("taiwanjobs", map(_vacancy_row, vacancies)),
        wages=_table("wages", map(asdict, wages)),
    )


def save(snapshot: Snapshot, root: Path) -> Path:
    folder = Path(root) / snapshot.day
    folder.mkdir(parents=True, exist_ok=True)
    for name, file in _FILES.items():
        # 壓縮檔預設會寫入當下時間；固定成 0，內容沒變時 git 就看不到差異
        how = {"method": "gzip", "mtime": 0} if file.endswith(".gz") else None
        getattr(snapshot, name).to_csv(folder / file, index=False, compression=how)
    return folder


def load(folder: Path) -> Snapshot:
    tables = {
        name: pd.read_csv(Path(folder) / file, dtype=_SCHEMAS[name])
        for name, file in _FILES.items()
    }
    return Snapshot(day=Path(folder).name, **tables)


def latest(root: Path) -> Path:
    folders = sorted(p for p in Path(root).glob("????-??-??") if p.is_dir())
    if not folders:
        raise FileNotFoundError(f"{root} 裡沒有快照，請先執行 jobmarket fetch")
    return folders[-1]


def _table(name: str, rows: Iterable[dict]) -> pd.DataFrame:
    schema = _SCHEMAS[name]
    return pd.DataFrame(list(rows), columns=list(schema)).astype(schema)


def _pay(salary: Salary) -> dict:
    return asdict(salary)


def _job_row(job: Job) -> dict:
    return {
        **{k: v for k, v in vars(job).items() if k != "salary"},
        "cities": "、".join(job.cities) or None,
        "skills": "、".join(job.skills),
        **_pay(job.salary),
    }


def _listing_row(x: Listing) -> dict:
    return {"id": x.id, "city": city(x.city), **_pay(parse_yourator(x.salary_text))}


def _vacancy_row(v: Vacancy) -> dict:
    return {
        "id": v.id,
        "title": clean_title(v.title),
        "category": v.category,
        "subcategory": v.subcategory,
        "city": city(v.place),
        "work_type": v.work_type,
        "min_years": experience_years(v.experience),
        "min_education": education(v.education),
        **_pay(v.salary),
        "updated": v.updated,
    }
