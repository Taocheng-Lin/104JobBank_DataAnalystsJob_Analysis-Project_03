"""勞動部「台灣就業通網站職缺清單」，政府資料開放授權條款第 1 版。

資料集說明：https://data.gov.tw/dataset/44062

文件沒寫、實測才知道的三件事：
- 不指定縣市時只回台北市。
- 超過 1000 筆就直接截斷，沒有任何提示。
- 查無職缺時連標題列都沒有，只回一個 BOM。
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from jobmarket.http import PoliteClient
from jobmarket.salary import Salary, parse_taiwanjobs

URL = "https://free.taiwanjobs.gov.tw/webservice_taipei/Webservice.ashx"
LIMIT = 1000
CITIES = {
    "01": "台北市", "31": "新北市", "11": "基隆市", "33": "桃園市", "12": "新竹市", "34": "新竹縣",
    "35": "苗栗縣", "13": "台中市", "38": "南投縣", "37": "彰化縣", "39": "雲林縣", "14": "嘉義市",
    "40": "嘉義縣", "15": "台南市", "02": "高雄市", "43": "屏東縣", "32": "宜蘭縣", "45": "花蓮縣",
    "46": "台東縣", "44": "澎湖縣", "23": "金門縣", "24": "連江縣",
}  # fmt: skip
CATEGORIES = tuple(f"{i:02d}" for i in range(1, 23))
_SUBCODES = tuple(f"{i:02d}" for i in range(1, 10))


@dataclass(frozen=True)
class Vacancy:
    id: str
    title: str
    company: str
    category: str
    subcategory: str
    place: str
    work_type: str
    detail: str
    experience: str
    education: str
    salary: Salary
    updated: str
    url: str


def fetch_vacancies(
    client: PoliteClient,
    cities: Iterable[str] = CITIES,
    url: str = URL,
    limit: int = LIMIT,
) -> list[Vacancy]:
    found: dict[str, Vacancy] = {}
    for city in cities:
        found |= _fetch(client, url, limit, city, "")
    return list(found.values())


def _fetch(client: PoliteClient, url: str, limit: int, city: str, code: str) -> dict[str, Vacancy]:
    query = {"city": city, **({"jobno": code} if code else {}), "count": limit, "T": "CSV"}
    rows = _parse(client.get(url, f"taiwanjobs/{city}_{code or 'all'}.csv", query))
    if len(rows) < limit:
        return rows
    if len(code) == 4:
        raise RuntimeError(f"縣市 {city} 職類 {code} 仍超過 {limit} 筆，需要更細的切分")
    whole: dict[str, Vacancy] = {}
    for part in _SUBCODES if code else CATEGORIES:
        whole |= _fetch(client, url, limit, city, code + part)
    if missing := rows.keys() - whole.keys():
        raise RuntimeError(f"縣市 {city} 切分後漏掉 {len(missing)} 筆，職類代碼可能改了")
    return whole


def _parse(text: str) -> dict[str, Vacancy]:
    # 欄名長這樣：「OCCU_DESC（職務名稱）」，只取括號前的英文代號
    reader = csv.reader(io.StringIO(text.removeprefix("﻿")))
    names = [h.split("（")[0] for h in next(reader, [])]
    rows = (dict(zip(names, r, strict=True)) for r in reader if r)
    return {v.id: v for v in map(_vacancy, rows)}


def _vacancy(r: dict[str, str]) -> Vacancy:
    day = r["TRANDATE"]
    return Vacancy(
        id=parse_qs(urlparse(r["URL_QUERY"]).query)["HIRE_ID"][0],
        title=r["OCCU_DESC"].strip(),
        company=r["COMPNAME"].strip(),
        category=r["CJOB_NAME1"],
        subcategory=r["CJOB_NAME2"],
        place=r["CITYNAME"],
        work_type=r["WK_TYPE"],
        detail=r["JOB_DETAIL"],
        experience=r["EXPERIENCE"],
        education=r["EDGRDESC"],
        salary=parse_taiwanjobs(r["SALARYCD"], r["NT_L"], r["NT_U"]),
        updated=f"{day[:4]}-{day[4:6]}-{day[6:]}",
        url=r["URL_QUERY"],
    )
