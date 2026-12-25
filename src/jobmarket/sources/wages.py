"""勞動部「職類別薪資調查」：企業實際付的薪資，不是徵才開價。

政府資料開放授權條款第 1 版。沒有「資料分析師」這個職類，只能用最接近的職類參考。
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass

from jobmarket.http import PoliteClient

_URL = "https://apiservice.mol.gov.tw/OdService/download/A17000000J-{}"
# 行業 → 資源代碼；資料集頁面為 https://data.gov.tw/dataset/{41692,41693,…}
INDUSTRIES = {
    "出版影音及資通訊業": "030096-HbR",
    "金融及保險業": "030097-Uz7",
    "製造業": "030089-jka",
    "專業、科學及技術服務業": "030099-AJQ",
    "批發及零售業": "030093-F0a",
}


@dataclass(frozen=True)
class Wage:
    year: int
    industry: str
    occupation: str
    headcount: int
    monthly: int  # 調查當年 7 月的經常性薪資：本薪加上按月發的津貼和獎金
    annual_year: int
    annual: int  # 前一年整年都在職的全時員工，依扣繳憑單計算


def fetch_wages(client: PoliteClient) -> list[Wage]:
    return [
        wage
        for industry, resource in INDUSTRIES.items()
        for wage in parse_wages(
            client.get(_URL.format(resource), f"wages/{resource}.csv"), industry
        )
    ]


def parse_wages(text: str, industry: str) -> list[Wage]:
    """只取整個行業的合計列（行業代碼後九碼為 0），略過「-」「---」等未公布的數字。"""
    reader = csv.DictReader(io.StringIO(text.removeprefix("﻿")))
    names = reader.fieldnames or []
    headcount, monthly, annual = (
        next(n for n in names if key in n) for key in ("受僱員工人數", "經常性薪資", "全年薪資所得")
    )
    annual_year = 1911 + int(re.match(r"\d+", annual)[0])  # 「113年1月至113年12月全年薪資所得」
    return [
        Wage(
            year=int(r["年度"]),
            industry=industry,
            occupation=r["職類別"],
            headcount=int(r[headcount]),
            monthly=int(r[monthly]),
            annual_year=annual_year,
            annual=round(float(r[annual]) * 10_000),
        )
        for r in reader
        if r["行業別"].endswith("0" * 9) and not r[monthly].startswith("-")
    ]
