"""把分析結果排成一頁可以直接用瀏覽器打開的報告。

- page.html  版面與文字；不隨篩選改變的圖表都在這裡直接畫好
- page.css   樣式，深色與淺色各自配色
- page.js    只負責「資料職缺」那一區的篩選與圖表

三個檔案合成單一 HTML，打開時不需要網路。
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path

import jinja2
from markupsafe import Markup

from jobmarket.fields import EDUCATION_LEVELS
from jobmarket.pay import EXPERIENCE_BANDS
from jobmarket.roles import FAMILIES
from jobmarket.salary import ABOVE, BELOW, UNDISCLOSED

_HERE = Path(__file__).parent


def render(summary: dict) -> str:
    template = _environment().get_template("page.html")
    return template.render(
        **summary,
        date=date.fromisoformat(summary["day"]),
        # 由左到右的順序：最深的一塊緊鄰「未滿 4 萬」，4 萬的分界才看得清楚
        levels=((UNDISCLOSED, "hidden-pay"), (ABOVE, "above"), (BELOW, "below")),
        families=FAMILIES,
        data={
            "jobs": summary["jobs"],
            "bands": EXPERIENCE_BANDS,
            "educations": EDUCATION_LEVELS,
            "undisclosed": UNDISCLOSED,
        },
        css=Markup((_HERE / "page.css").read_text("utf-8")),
        js=Markup((_HERE / "page.js").read_text("utf-8")),
    )


def _environment() -> jinja2.Environment:
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(_HERE),
        autoescape=True,
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters |= {
        "pct": lambda x: f"{math.floor(x * 100 + 0.5)}%",  # 和 page.js 的 Math.round 同一種進位
        "num": lambda x: f"{x:,.0f}",
        "wan": lambda x: f"{x / 10_000:,.1f}".removesuffix(".0"),
        "json": _json,
        "keep_units": _keep_units,
    }
    return env


def _keep_units(html: str) -> Markup:
    """數字和後面的中文字之間改成不斷行空白，才不會「4」在行尾、「萬」在下一行。"""
    return Markup(re.sub(r"(\d) (?=[一-鿿])", "\\1\u00a0", html))


def _json(value: object) -> Markup:
    """放進 <script> 的 JSON；「<」改成跳脫寫法，職稱才不可能提早結束資料區塊。"""
    return Markup(json.dumps(value, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c"))
