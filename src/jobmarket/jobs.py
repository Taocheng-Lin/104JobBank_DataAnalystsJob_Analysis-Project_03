"""從兩個來源挑出資料職缺，整理成同一種格式。

輸出只有事實欄位（職稱、公司、地點、條件、薪資、技能名稱、原文連結），不含徵才文案。

職稱說是資料職、內文卻一項資料技能都沒提到的不收：實際看過的例子有
「資料庫管理人員」在做公文收發，「性能資料工程師」在維護 PLC。
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace

from jobmarket.fields import city, clean_title, education, experience_years
from jobmarket.http import PoliteClient
from jobmarket.requirements import min_education, min_years
from jobmarket.roles import classify, classify_posting, is_borderline
from jobmarket.salary import Salary, parse_yourator
from jobmarket.skills import extract
from jobmarket.sources.taiwanjobs import Vacancy
from jobmarket.sources.yourator import Listing, fetch_detail

_PLACES = (
    r"[台臺][北中南]|新北|基隆|桃園|新竹|苗栗|彰化|嘉義|高雄|屏東|宜蘭"
    r"|(?:new )?taipei|taoyuan|hsinchu|taichung|tainan|kaohsiung"
)
_PLACE_TAG = re.compile(rf"\s*[【\[(（](?:{_PLACES})[市縣]?[】\])）]\s*", re.I)


@dataclass(frozen=True)
class Job:
    source: str
    title: str
    company: str
    cities: tuple[str, ...]
    family: str
    salary: Salary
    min_years: int | None
    min_education: str | None
    skills: tuple[str, ...]
    posted: str
    url: str
    postings: int = 1


def from_yourator(client: PoliteClient, listings: Iterable[Listing]) -> list[Job]:
    """列表頁沒有工作內容，只替職稱可能是資料職的打開內文頁。"""

    def jobs() -> Iterator[Job]:
        for x in listings:
            if x.city == "海外" or not (classify(x.title) or is_borderline(x.title)):
                continue
            detail = fetch_detail(client, x)
            yield from _data_job(
                "Yourator",
                x.title,
                detail.text,
                company=x.company,
                place=x.city,
                salary=parse_yourator(x.salary_text),
                min_years=min_years(detail.requirements),
                min_education=min_education(detail.requirements),
                posted=detail.date_posted,
                url=x.url,
            )

    return merge_same_role(jobs())


def from_taiwanjobs(vacancies: Iterable[Vacancy]) -> list[Job]:
    def jobs() -> Iterator[Job]:
        for v in vacancies:
            yield from _data_job(
                "台灣就業通",
                v.title,
                v.detail,
                company=v.company,
                place=v.place,
                salary=v.salary,
                min_years=experience_years(v.experience),
                min_education=education(v.education),
                posted=v.updated,
                url=v.url,
            )

    return merge_same_role(jobs())


def _data_job(source: str, title: str, text: str, *, place: str, **facts) -> Iterator[Job]:
    family = classify_posting(title, text)
    if family and (skills := extract(text)):
        where = city(place)
        yield Job(
            source=source,
            title=clean_title(title),
            family=family,
            cities=(where,) if where else (),
            skills=tuple(sorted(skills)),
            **facts,
        )


def merge_same_role(jobs: Iterable[Job]) -> list[Job]:
    """「【台北】…」「【新竹】…」是同一個職務開在兩地，只算一個職缺。"""
    merged: dict[tuple, Job] = {}
    for job in jobs:
        title = _PLACE_TAG.sub(" ", job.title).strip()
        key = (job.company, title, job.salary)
        first = merged.get(key)
        merged[key] = (
            replace(job, title=title)
            if first is None
            else replace(
                first,
                cities=tuple(dict.fromkeys(first.cities + job.cities)),
                skills=tuple(sorted({*first.skills, *job.skills})),
                posted=max(first.posted, job.posted),
                postings=first.postings + job.postings,
            )
        )
    return list(merged.values())
