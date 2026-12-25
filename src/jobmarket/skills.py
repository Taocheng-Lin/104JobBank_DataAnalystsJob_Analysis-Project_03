"""從職缺內文找出提到的技能與工具。

比對的是「內文有沒有提到」，不分必備或加分。每個關鍵字都要避開長得像的字：
R 與 R&D、SAS 與 SaaS、Java 與 JavaScript、「統計」與「數理統計相關科系」。
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    pattern: re.Pattern


def _skill(name: str, pattern: str) -> Skill:
    return Skill(name, re.compile(pattern, re.I))


def _word(text: str) -> str:
    """前後都不接英文字母；不用 \\b，因為 \\b 會把中文字也算進單字裡。"""
    return rf"(?<![a-z])(?:{text})(?![a-z])"


SKILLS = (
    # 程式語言
    _skill("SQL", r"(?<!no)sql"),
    _skill("Python", r"python|pyspark"),
    _skill("R", r"(?-i:(?<![A-Za-z0-9&])R(?![A-Za-z0-9&]))"),
    _skill("SAS", r"(?-i:(?<![A-Za-z])SAS(?![A-Za-z]))"),
    _skill("Java", _word("java")),
    _skill("Scala", _word("scala")),
    _skill("C#", r"c#"),
    _skill("C++", r"c\+\+"),
    _skill("Shell", r"shell"),
    # 報表與視覺化
    _skill("Excel", _word("excel")),
    _skill("Tableau", r"tableau"),
    _skill("Power BI", r"power ?bi"),
    _skill("Looker", r"looker|data studio"),
    _skill("視覺化／儀表板", r"視覺化|儀表板|visuali[sz]|dashboard"),
    # 資料庫與倉儲
    _skill("SQL Server", r"ms ?sql|sql ?server"),
    _skill("PostgreSQL", r"postgres"),
    _skill("MySQL", r"mysql"),
    _skill("Oracle", r"oracle"),
    _skill("MongoDB", r"mongodb"),
    _skill("NoSQL", r"nosql"),
    _skill("BigQuery", r"bigquery"),
    _skill("Snowflake", r"snowflake"),
    _skill("資料倉儲", r"(?:資料|數據)倉儲|倉儲建置|data ?warehous"),
    _skill("資料建模", r"(?:資料|數據)(?:建模|模型)|data model"),
    _skill("資料治理", r"(?:資料|數據)治理|data governance"),
    # 資料管線
    _skill("ETL", _word("etl|elt")),
    _skill("Airflow", r"airflow"),
    _skill("dbt", _word("dbt")),
    _skill("Spark", r"spark"),
    _skill("Hadoop／Hive", r"hadoop|" + _word("hive")),
    _skill("Kafka", r"kafka"),
    _skill("Flink", r"flink"),
    # 雲端與工程
    _skill("AWS", _word("aws") + r"|amazon web"),
    _skill("GCP", _word("gcp") + r"|google cloud|vertex ai"),
    _skill("Azure", r"azure"),
    _skill("Docker", r"docker"),
    _skill("Kubernetes", r"kubernetes|k8s"),
    _skill("Linux", r"linux"),
    _skill("Git", _word("git(?:lab)?") + r"|github(?! copilot)"),
    _skill("CI/CD", r"ci ?/ ?cd"),
    # 統計與模型
    _skill("統計", r"統計(?!\S{0,4}(?:相關|科系|領域))|statistic"),
    _skill("機器學習", r"機器學習|machine learning|" + _word("ml")),
    _skill("深度學習", r"深度學習|deep learning"),
    _skill("PyTorch／TensorFlow", r"pytorch|tensorflow"),
    _skill("scikit-learn", r"scikit"),
    _skill(
        "LLM／生成式 AI",
        _word("llms?|rag|gen ?ai") + r"|大型語言模型|生成式 ?ai|generative ai",
    ),
    _skill("MLOps", r"mlops|mlflow"),
)

# 科系與學位條件會提到「統計」「資訊」，那是背景，不是技能
_BACKGROUND = re.compile(r"^科系要求[:：]|\bdegree\b", re.I)


def extract(text: str) -> set[str]:
    sentences = re.split(r"[.;](?=\s)|\n", text)
    text = "\n".join(s for s in sentences if not _BACKGROUND.search(s))
    return {skill.name for skill in SKILLS if skill.pattern.search(text)}
