import pytest

from jobmarket.roles import (
    ANALYTICS,
    ENGINEERING,
    OTHER,
    SCIENCE,
    classify,
    classify_posting,
    is_borderline,
)


@pytest.mark.parametrize(
    ("title", "family"),
    [
        ("數據分析師", ANALYTICS),
        ("資深數據分析師 (年薪 80-150萬)", ANALYTICS),
        ("跨國團隊！Business Intelligence Analyst [E08]", ANALYTICS),
        ("【德商DHL】新竹(竹東)－資料分析專員－KW", ANALYTICS),
        ("調查及資料分析員(中小學師資資料庫建置、維護及應用計畫)", ANALYTICS),
        ("數據暨策略分析師", ANALYTICS),
        ("【台北】BI 數據分析工程師", ANALYTICS),
        ("商業智慧(BI)工程師", ANALYTICS),
        ("【Taipei】電商資料分析 PM", ANALYTICS),
        ("藥物安全組-統計分析師(碩士以上)", ANALYTICS),
        ("系統開發部-資料分析工程 (內湖區)", ANALYTICS),
        ("節目製播部－影音數據分析", ANALYTICS),
        ("軟體類--Power BI 專家(竹北)", ANALYTICS),
        ("BI 工程師", ANALYTICS),  # 中間有空格
        ("資深 BI 分析師", ANALYTICS),
        ("Power BI 報表工程師", ANALYTICS),
        ("數據工程師", ENGINEERING),
        ("數位轉型部-前端數據工程師", ENGINEERING),
        ("巨量資料分析平台工程師", ENGINEERING),
        ("ETL開發工程師 （兼職可以）", ENGINEERING),
        ("PD0764 大數據架構師_理級(內湖)", ENGINEERING),
        ("PA0496 車用電子AI影像資料處理工程師(內湖)", ENGINEERING),
        ("Data Engineering Team Lead", ENGINEERING),
        ("Senior API & Data Integration Engineer ", ENGINEERING),
        ("資料平台暨全端工程師  Data Platform & Full-Stack Engineer", ENGINEERING),
        ("資料倉儲工程師 Data Engineer -數據科技科(數數發中心, DDT)", ENGINEERING),
        ("資料科學家", SCIENCE),
        ("5L新光人壽-資料科學分析師 (數位)", SCIENCE),
        ("DATA SCIENTIST, Full Stack Development", SCIENCE),
        ("【ML】Machine Learning Engineer / 機器學習工程師", SCIENCE),
        ("PB0554 AI機器學習設計經理(內湖)", SCIENCE),
        ("DBA 資料庫管理師", OTHER),
        ("數據產品經理", OTHER),
        ("雲端數據平台管理師- 雲端數據發展 (數數發中心, DDT)", OTHER),
    ],
)
def test_data_roles_land_in_the_right_family(title, family):
    assert classify(title) == family


@pytest.mark.parametrize(
    "title",
    [
        # 「數據」只出現在部門名稱
        "Angular程式設計師 Software Engineer -集團徵才-數據科技科(數數發中心, DDT)",
        "雲端技術專案管理師- 雲端數據發展 (數數發中心, DDT)",
        "【核心功能服務】創新與數據分析部 - 程式設計師",
        "聯播廣告優化專員（數據行銷部）",
        # Data Center 是機房
        "DN-Data Center NPI Program Manager(工作地:湖口工業區)",
        # 分析的對象不是資料
        "系統分析師(台北)",
        "資安分析師｜Security Analyst",
        "結構分析工程師",
        # 數據分析是加分條件，不是職務
        "行銷業務企劃_熟數據分析尤佳",
        "201_【派遣雀巢】SFE Assistant_1 year contractor_需有數據分析經驗者",
        "數位行銷企劃｜成效投放與數據分析",
        # BIOS 是韌體，不是 BI
        "Server BIOS工程師/高級工程師/主任/副理(台北/桃園)_15775",
        "BIOS工程師【智能方案事業群】",
        # 其他常見誤中
        "網頁前端開發工程師 (AI/機器學習平台)｜Frontend Engineer (AI/ML Platform)",
        "資料庫暨雲端應用工程師",
        "資料處理員",
        "機率工程師",
        "艋舺雞排總公司行銷企劃專員",
    ],
)
def test_lookalikes_are_not_data_roles(title):
    assert classify(title) is None


def test_first_explicit_role_in_the_title_decides():
    assert classify("Data Engineer / Analyst") == ENGINEERING
    assert classify("(高階)數據分析師 Data Analyst／Data Scientist") == ANALYTICS


@pytest.mark.parametrize(
    "title",
    [
        "商業分析師 Business Analyst",
        "產業分析師",
        "CRM數據暨行銷自動化資深人員(總公司)",
        "PB0563 Market Intelligence Analyst",
        "數位行銷企劃｜成效投放與數據分析",
        "流程自動化與數據管理_副理 - TWPP2501",
        "BI 專員",
        "Tableau 儀表板設計師",
    ],
)
def test_borderline_titles_are_flagged_for_a_closer_look(title):
    assert classify(title) is None
    assert is_borderline(title)


@pytest.mark.parametrize(
    "title",
    [
        "數據分析師",
        "資安分析師",
        "行銷企劃",
        "Data Center 維運",
        # 中英並列時，英文那段也要認得是系統分析
        "【台北】系統分析師(System Analyst)",
        "Supply Chain Planning Systems Analyst",
        # 分析的是零件、材料、噪音，不是資料
        "DN-失效分析工程師(工作地:新竹工業區_湖口)",
        "SR Package Reliability Physical Failure Analysis Engineer 物性失效分析工程師",
        "DN-品質可靠度分析工程師(工作地:新竹工業區_湖口)",
        "PB0123 伺服器噪音分析工程師(台北/平鎮)",
        "RDA HVM Process Engineer/缺陷分析製程工程師",
        "Yield Analysis Engineer/良率分析工程師",
        "『葡萄王生物科技研究所(龍潭分公司)』化學分析研究員",
    ],
)
def test_clear_cases_are_not_borderline(title):
    assert not is_borderline(title)


ANALYST_WORK = "分析會員數據資料，產出數據分析報告\n熟悉 SQL，會用 Python 做資料處理"


def test_borderline_title_counts_when_the_job_text_is_data_analysis():
    assert classify_posting("商業分析師", ANALYST_WORK) == ANALYTICS
    assert classify_posting("商業分析師", "負責數據分析，建立 Tableau 儀表板，熟 SQL") == ANALYTICS


@pytest.mark.parametrize(
    "text",
    [
        "訪談客戶需求，撰寫規格書。熟悉 SQL、Python",  # 會寫程式，但不是做分析
        "具備良好的數據分析能力與溝通能力",  # 只是場面話，沒有任何工具
        "具數據分析與商業敏感度，具 Power BI、Tableau 經驗",  # 兩個工具同一類
        "擅長工具: Excel\n工作技能: 數據分析、資料庫軟體應用、Python",  # 勾選欄位不算內文
    ],
)
def test_borderline_title_is_dropped_when_the_text_does_not_back_it_up(text):
    assert classify_posting("商業分析師", text) is None


def test_job_text_never_overrides_a_clear_title():
    assert classify_posting("行銷企劃", ANALYST_WORK) is None
    assert classify_posting("資料工程師", "維護報表") == ENGINEERING
