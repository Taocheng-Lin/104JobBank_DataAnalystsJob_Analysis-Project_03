"""把各來源的地點、年資、學歷寫法統一。"""

from __future__ import annotations

import re

CITIES = (
    "台北市", "新北市", "基隆市", "桃園市", "新竹市", "新竹縣", "苗栗縣", "台中市", "彰化縣",
    "南投縣", "雲林縣", "嘉義市", "嘉義縣", "台南市", "高雄市", "屏東縣", "宜蘭縣", "花蓮縣",
    "台東縣", "澎湖縣", "金門縣", "連江縣",
)  # fmt: skip
EDUCATION_LEVELS = ("不拘", "高中職以下", "專科", "大學", "碩士", "博士")

_EDUCATION = {
    "學歷不拘": "不拘",
    "國小": "高中職以下",
    "國中": "高中職以下",
    "高中": "高中職以下",
    "高職": "高中職以下",
    "高中以下": "高中職以下",
    **{level: level for level in EDUCATION_LEVELS},
}

# 電話含區碼至少 9 碼；少於 9 碼的多半是公告編號、日期或上班時間
_CONTACT = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
    r"|(?<!\d)(?=(?:[()（） -]*\d){9})"
    r"[(（]?0[2-9]\d{0,2}[)）]?[ -]?\d{3,4}[ -]?\d{3,4}(?!\d)"
    r"(?: *(?:分機|轉|#) *\d+)?"
)


def clean_title(text: str) -> str:
    """把職稱收成一行，並遮掉刊登者寫在裡面的電話和信箱。"""
    return _CONTACT.sub("…", " ".join(text.split()))


def city(place: str) -> str | None:
    """縣市名稱；海外或沒填就回傳 None。"""
    name = place.replace("臺", "台")[:3]
    return name if name in CITIES else None


def experience_years(text: str) -> int:
    """最低年資要求；「不拘」「無」「1年內」都是 0。"""
    if text in ("經歷不拘", "無", "1年內"):
        return 0
    if m := re.fullmatch(r"(\d+)年以上", text):
        return int(m[1])
    raise ValueError(f"看不懂的年資：{text!r}")


def education(text: str) -> str:
    if text not in _EDUCATION:
        raise ValueError(f"看不懂的學歷：{text!r}")
    return _EDUCATION[text]
