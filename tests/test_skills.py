import time

import pytest

from jobmarket.skills import SKILLS, extract


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("熟悉 Python、R、SAS 程式分析能力", {"Python", "R", "SAS"}),
        ("精通 Python、R 或 SQL 等程式語言", {"Python", "R", "SQL"}),
        ("擅長工具: C#、Java、MS SQL、Excel", {"C#", "Java", "SQL", "SQL Server", "Excel"}),
        ("熟悉 Power BI、Tableau", {"Power BI", "Tableau"}),
        ("做成Looker儀表板，或 Google Data Studio", {"Looker", "視覺化／儀表板"}),
        ("熟悉Hadoop、Hive、Spark、Flink、Kafka", {"Hadoop／Hive", "Spark", "Flink", "Kafka"}),
        ("distributed computing (PySpark)", {"Python", "Spark"}),  # PySpark 就是用 Python 寫 Spark
        ("建立 ETL/ELT 流程（Apache Airflow、dbt）", {"ETL", "Airflow", "dbt"}),
        ("K8s 平台、Docker、CI/CD，GitLab 協作", {"Kubernetes", "Docker", "CI/CD", "Git"}),
        ("cloud platforms (AWS or Google Cloud Vertex AI)", {"AWS", "GCP"}),
        ("熟悉統計學、機器學習及深度學習相關理論", {"統計", "機器學習", "深度學習"}),
        ("導入大型語言模型（LLM）與 RAG", {"LLM／生成式 AI"}),
        ("資料倉儲 (Data Warehouse) 建置", {"資料倉儲"}),
        ("data analysis, excel reports", {"Excel"}),
    ],
)  # fmt: skip
def test_finds_the_skills_named_in_a_posting(text, expected):
    assert extract(text) == expected


@pytest.mark.parametrize(
    ("text", "not_this"),
    [
        ("Join our core R&D team", "R"),
        ("具備 SaaS 產品經驗", "SAS"),
        ("使用 SSAS、SSRS 製作報表", "SAS"),
        ("JavaScript／TypeScript 前端開發", "Java"),
        ("Excellent interpersonal skills, engineering excellence", "Excel"),
        ("熟練使用 GitHub Copilot、Cursor", "Git"),
        ("We digitize retail", "Git"),
        ("負責伺服器 BIOS 開發", "BI"),
        ("科系要求: 資訊管理相關、數理統計相關", "統計"),
        ("資訊 / 電機 / 統計相關科系", "統計"),
        ("Master's degree in Statistics, Operations Research", "統計"),
    ],
)
def test_lookalike_words_are_not_skills(text, not_this):
    assert not_this not in extract(text)


def test_mentioning_a_skill_twice_counts_once():
    assert extract("Python 開發\n加分：Python 套件") == {"Python"}


def test_long_text_without_punctuation_is_still_fast():
    # 曾經因為正規式回溯，三萬筆職缺要跑好幾分鐘
    start = time.perf_counter()
    extract("負責倉儲進出貨與盤點" * 1000)
    assert time.perf_counter() - start < 1


def test_every_skill_name_is_unique():
    names = [s.name for s in SKILLS]
    assert len(names) == len(set(names))
