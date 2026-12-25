"""Yourator（數位與新創人才平台）的公開職缺。

使用前於 2026-12-24 確認：robots.txt 只排除 /r/*，服務條款沒有禁止程式讀取。
徵才文案的著作權屬於對方，所以職缺內文只在本機分析，不寫進 repo。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import count

from bs4 import BeautifulSoup

from jobmarket.http import PoliteClient

BASE_URL = "https://www.yourator.co"


@dataclass(frozen=True)
class Listing:
    id: int
    title: str
    company: str
    city: str
    salary_text: str
    url: str


@dataclass(frozen=True)
class JobDetail:
    duties: str
    requirements: str
    bonus: str
    date_posted: str
    employment_type: str

    @property
    def text(self) -> str:
        return "\n".join((self.duties, self.requirements, self.bonus))


def fetch_listings(client: PoliteClient, base_url: str = BASE_URL) -> list[Listing]:
    """走完全站職缺列表。抓取途中有新刊登會讓職缺往後一頁移，所以用 id 去重。"""
    found: dict[int, Listing] = {}
    for page in count(1):
        raw = client.get(
            f"{base_url}/api/v4/jobs", f"yourator/list/{page:04d}.json", {"page": page}
        )
        payload = json.loads(raw)["payload"]
        for job in payload["jobs"]:
            found[job["id"]] = Listing(
                id=job["id"],
                title=job["name"].strip(),
                company=job["company"]["brand"].strip(),
                city=job["location"] or "",
                salary_text=job["salary"].strip(),
                url=base_url + job["path"],
            )
        if not payload["hasMore"]:
            return list(found.values())
    raise AssertionError("unreachable")


def fetch_detail(client: PoliteClient, listing: Listing) -> JobDetail:
    return parse_job_page(client.get(listing.url, f"yourator/job/{listing.id}.html"))


def parse_job_page(html: str) -> JobDetail:
    soup = BeautifulSoup(html, "html.parser")
    posting = _job_posting(soup)
    sections = {
        heading.get_text(strip=True): _text(heading.find_next_sibling("section"))
        for heading in soup.select("h2.job-heading")
    }
    if posting is None or "工作內容" not in sections:
        raise ValueError("Yourator 職缺頁的版面跟預期不同，解析規則需要更新")
    return JobDetail(
        duties=sections["工作內容"],
        requirements=sections.get("條件要求", ""),
        bonus=sections.get("加分條件", ""),
        date_posted=posting["datePosted"][:10],
        employment_type=posting["employmentType"],
    )


def _job_posting(soup: BeautifulSoup) -> dict | None:
    for script in soup.select('script[type="application/ld+json"]'):
        data = json.loads(script.string, strict=False)
        if data.get("@type") == "JobPosting":
            return data
    return None


def _text(section) -> str:
    if section is None:
        return ""
    lines = section.get_text("\n").replace("\xa0", " ").splitlines()
    return "\n".join(line.strip() for line in lines if line.strip())
