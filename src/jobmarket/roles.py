"""從職稱判斷是不是資料職，以及屬於哪一類。

2022 版直接採用 104 的關鍵字搜尋結果，混進了行銷企劃、後端工程師，
甚至雞排總公司。這裡的判斷原則：

1. 先用括號、斜線、直線等分隔符把職稱切段。
2. 同一段裡要同時有「資料領域詞」和「職務名稱」才算。
   「Angular 程式設計師-數據科技科」的「數據」在部門名稱裡，不算。
3. 一個職稱寫了好幾種職務時，以最先出現的為準。
4. 只看職稱無法確定的（例如「商業分析師」），內文要明說做資料分析，
   而且用到兩類以上的資料工具才算。
"""

from __future__ import annotations

import re
import unicodedata

ANALYTICS = "資料分析／BI"
ENGINEERING = "資料工程"
SCIENCE = "資料科學／ML"
OTHER = "資料管理／產品"
FAMILIES = (ANALYTICS, ENGINEERING, SCIENCE, OTHER)

_DATA = r"(?:數據|資料)(?!庫)"
_BI = r"(?<![a-z])bi(?![a-z]) ?"  # 前後都不接英文字母，才不會認到 BIOS；「BI 工程師」有空格
_RULES = (
    (
        SCIENCE,
        r"(?:資料|數據)科學(?:家|\S{0,2}(?:工程師|分析師|實習))"
        r"|機器學習\S{0,4}?(?:工程師|經理|研究員|科學家)"
        r"|data scien(?:tist|ce (?:lead|manager|engineer|intern))"
        r"|(?:machine learning|\bml) (?:engineer|scientist|工程師)",
    ),
    (
        ENGINEERING,
        rf"{_DATA}(?:[^\s分部處科]{{0,5}}|處理|分析平台)(?:工程師|架構師|工程人員|開發人員)"
        r"|(?:資料|數據)工程$"
        r"|etl\S{0,2} ?(?:工程師|developer|engineer)"
        r"|\bdata (?!center|analy|scien)(?:\S+ ){0,2}?engineer"
        r"|\bdata architect",
    ),
    (
        ANALYTICS,
        rf"(?:{_DATA}|統計|商業智慧|{_BI}|數值)\S{{0,3}}?分析"
        r"(?:\S{0,2}?(?:工程師|管理師|企劃師|程式設計師|師|員|主管|經理|顧問|企劃|助理|實習生)|\s*pm\b)"
        r"|(?:資料|數據)分析工程$"
        rf"|(?:商業智慧|{_BI})\S{{0,3}}工程師"
        r"|\bdata analy(?:st|tics)|\banalytics engineer"
        rf"|(?:{_BI}|\bbusiness intelligence) (?:analyst|engineer|developer)|\bga analyst"
        rf"|\bdata & business analyst|{_BI} (?:專家|specialist)",
    ),
    (
        OTHER,
        r"\bdba\b|database administrator|(?:資料庫|數據庫)管理(?:師|人員)"
        rf"|{_DATA}(?:平台|產品|技術|應用|模型|治理)?"
        r"(?:管理師|產品經理|經理|主管|專員|規劃師|企畫|pm\b)"
        r"|\bdata (?:product manager|steward|governance)",
    ),
)
_JOB_NOUN = (
    r"師|員|企劃|經理|主管|助理|實習生|顧問|pm\b"
    r"|manager|assistant|engineer|analyst|specialist|intern"
)
_SEPARATORS = r"[|/\\_,;:!~()\[\]{}<>、。【】《》「」『』〔〕★☆◆●▲■#*—–-]+"
_NOT_ABOUT_DATA = (
    r"系統分析|systems? analyst|資安|security|data center"
    r"|(?:結構|失效|可靠度|噪音|缺陷|良率|化學)分析|(?:failure|yield) analysis"
)
_DOES_ANALYSIS = r"(?:數據|資料)分析|data analy"
_TOOL_KINDS = (
    r"(?<![a-z])(?:python|sas)(?![a-z])|(?<![a-z])r ?語言",
    r"(?<![a-z])sql(?![a-z])|資料庫|database|bigquery",
    rf"tableau|power ?bi|looker|data studio|{_BI}|dashboard|儀表板|看板",
)
_CHECKBOX_FIELDS = re.compile(r"^(?:科系要求|工作技能)[:：].*$", re.M)


def classify(title: str) -> str | None:
    """回傳職務類別；不是資料職就回傳 None。"""
    segments = _segments(title)
    for segment in segments:
        hits = [
            (m.start(), order, family)
            for order, (family, pattern) in enumerate(_RULES)
            if (m := re.search(pattern, segment))
        ]
        if hits:
            return min(hits)[2]
    # 「影音數據分析」沒寫職務名稱：整個職稱都找不到其他職務時才算
    if any(re.search(r"(?:資料|數據|統計)分析$", s) for s in segments) and not any(
        re.search(_JOB_NOUN, s) for s in segments
    ):
        return ANALYTICS
    return None


def classify_posting(title: str, text: str) -> str | None:
    """職稱明確就以職稱為準；沾到邊的才看內文。"""
    family = classify(title)
    if family or not is_borderline(title):
        return family
    # 「工作技能」是刊登時勾選的欄位，常常整排都勾，不能當作工作內容
    prose = _CHECKBOX_FIELDS.sub("", text).lower()
    kinds = sum(bool(re.search(pattern, prose)) for pattern in _TOOL_KINDS)
    return ANALYTICS if re.search(_DOES_ANALYSIS, prose) and kinds >= 2 else None


def is_borderline(title: str) -> bool:
    """職稱沾到資料或分析，但光看職稱無法確定，要看工作內容。"""
    if classify(title):
        return False
    return any(
        re.search(
            rf"分析(?!部|處|科)|\banalyst|\banalytics|\bdata\b|{_DATA}\S*(?:{_JOB_NOUN})|{_DATA}管理$"
            rf"|{_BI}|tableau",
            s,
        )
        for s in _segments(title)
        if not re.search(_NOT_ABOUT_DATA, s)
    )


def _segments(title: str) -> list[str]:
    text = unicodedata.normalize("NFKC", title).lower().replace("(bi)", "")
    return [" ".join(s.split()) for s in re.split(_SEPARATORS, text) if s.strip()]
