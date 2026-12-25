from jobmarket.sources.wages import Wage, parse_wages

CSV = """﻿"序號","年度","職類別","行業別","7月底受僱員工人數","7月經常性薪資（金額元）","113年1月至113年12月全年薪資所得（金額萬元）"
"1","2025","專業人員","K000000000","55424","74567","138.6"
"2","2025","統計及精算專業人員","K000000000","1222","82939","136.2"
"3","2025","統計調查訪談人員","K000000000","---","---","---"
"4","2025","補教業教師","K000000000","-","-","-"
"5","2025","專業人員","K641200000","30000","70000","130"
"""  # noqa: E501


def test_reads_industry_totals_and_converts_annual_pay_to_dollars():
    assert parse_wages(CSV, "金融及保險業") == [
        Wage(2025, "金融及保險業", "專業人員", 55424, 74567, 2024, 1_386_000),
        Wage(2025, "金融及保險業", "統計及精算專業人員", 1222, 82939, 2024, 1_362_000),
    ]


def test_year_of_the_annual_pay_comes_from_the_column_name():
    # 月薪是調查當年 7 月，年薪是前一年整年；欄名每年都會變
    next_year = CSV.replace("113年1月至113年12月", "114年1月至114年12月")
    assert {w.annual_year for w in parse_wages(CSV, "金融及保險業")} == {2024}
    assert {w.annual_year for w in parse_wages(next_year, "金融及保險業")} == {2025}
