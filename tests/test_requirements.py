import pytest

from jobmarket.requirements import min_education, min_years


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("工作經歷: 2年以上\n學歷要求: 大學、碩士", 2),
        ("工作經歷: 不拘\n學歷要求: 大學以上", 0),
        ("- 3 年以上 DBA 或資料庫維運相關經驗", 3),
        ("資料分析相關經驗至少5年", 5),
        ("2. 至少一年 Python 程式語言開發經驗", 1),
        ("曾任科技業或金融業相關工作達二年(含)以上者。", 2),
        ("5-7年以上資料工程或大數據處理經驗", 5),
        ("2–5 年 商業 / 數據分析（零售 / 電商尤佳）", 2),
        ("· 5+ years of experience in data engineering, data platform architecture", 5),
        ("-At least 2 years of relevant experience in data engineering.", 2),
    ],
)
def test_reads_the_minimum_years(text, years):
    assert min_years(text) == years


def test_list_number_is_not_part_of_the_years():
    # 「1.5年以上」是第 1 點、5 年以上，不是一年半
    assert min_years("1.5年以上AI相關工作經驗\n2.具備演算法能力") == 5
    assert min_years("1.10年以上 HR 系統經驗，3–5 年團隊管理") == 10


def test_every_requirement_must_be_met_so_the_strictest_one_counts():
    assert min_years("工作經歷: 1年以上\n其他條件:\n1.具備2年以上機器學習開發經驗") == 2
    assert min_years("5+ years in data engineering, including at least 2 years of leadership") == 5


@pytest.mark.parametrize(
    "text",
    [
        "具 1–2 年以上相關工作經驗尤佳。",
        "具備數據產品的產品經理經驗（3 年以上尤佳）。",
        "具備 1年以上數據分析、專案管理相關經驗者佳。",
        "加分條件\n具 3 年以上電商經驗",
        "Nice to have\n3+ years of experience in marketplaces",
    ],
)
def test_nice_to_have_experience_is_not_a_requirement(text):
    assert min_years(text) is None


def test_preference_for_something_else_does_not_cancel_the_requirement():
    assert min_years("具備5年以上資料庫開發經驗(具Oracle證照尤佳)") == 5
    assert min_years("具備5年以上的相關經驗，兼具管理實務經驗尤佳") == 5


def test_unstated_experience_stays_unknown():
    # 沒寫不等於不拘
    assert min_years("熟悉 SQL、具備 Python 程式處理能力") is None
    assert min_years("需出差，一年但累積時間未定") is None


@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("工作經歷: 2年以上\n學歷要求: 大學、碩士", "大學"),
        ("學歷要求: 專科、大學、碩士", "專科"),
        ("學歷要求: 碩士以上", "碩士"),
        ("學歷要求: 不拘", "不拘"),
        ("學歷要求: 高中職以上", "高中職以下"),
        ("Bachelor’s or Master’s degree in Computer Science", "大學"),
        ("具備機器人、電腦科學或相關領域的碩士／博士學位", "碩士"),
        ("資訊工程、統計或相關領域的大學學歷", "大學"),
        ("1. Bachelor's degree or above in Business, Statistics; Master's degree a plus.", "大學"),
    ],
)
def test_reads_the_minimum_education(text, level):
    assert min_education(text) == level


def test_education_field_wins_over_a_bonus_mentioned_later():
    text = "學歷要求: 大學、碩士\n加分技能\n• 擁有資工、數學、電機等相關碩士學位"
    assert min_education(text) == "大學"
    assert min_education("加分技能\n• 擁有資工、數學、電機等相關碩士學位") is None


def test_unstated_education_stays_unknown():
    assert min_education("具 Scrum Master 證照") is None
    assert min_education("熟悉 SQL\n資訊 / 電機 / 統計相關科系") is None
    assert (
        min_education("Bachelor's degree in Accounting, Finance or Economics is preferred") is None
    )
