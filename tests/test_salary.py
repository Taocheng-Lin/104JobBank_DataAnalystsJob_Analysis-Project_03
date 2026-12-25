import pytest

from jobmarket.salary import (
    ABOVE,
    BELOW,
    UNDISCLOSED,
    Salary,
    parse_legacy104,
    parse_taiwanjobs,
    parse_yourator,
)


@pytest.mark.parametrize(
    ("text", "period", "low", "high"),
    [
        ("月薪35,000~50,000元", "month", 35000, 50000),
        ("年薪1,300,000~1,500,000元", "year", 1300000, 1500000),
        ("時薪168元", "hour", 168, 168),
        ("日薪1,500~2,000元", "day", 1500, 2000),
    ],
)
def test_legacy104_reads_period_and_both_bounds(text, period, low, high):
    assert parse_legacy104(text) == Salary(period, low, high)


def test_open_ended_salary_has_no_upper_bound():
    # 舊版把「以上」的上限填成下限，等於宣稱雇主最多只給起薪
    assert parse_legacy104("月薪40,000元以上") == Salary("month", 40000, None)


def test_negotiable_salary_stays_unknown_instead_of_becoming_40000():
    s = parse_legacy104("待遇面議")
    assert s == Salary("negotiable", None, None)
    assert s.monthly_low is None


def test_piecework_is_not_mistaken_for_a_monthly_salary():
    assert parse_legacy104("論件計酬10,000~20,000元").monthly_low is None


def test_unreadable_salary_raises_instead_of_being_silently_dropped():
    with pytest.raises(ValueError, match="看不懂的薪資"):
        parse_legacy104("薪水很多")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("NT$ 40,000 - 60,000 (月薪)", Salary("month", 40000, 60000)),
        ("NT$ 50,000 -  (月薪)", Salary("month", 50000, None)),
        ("NT$ 810,000 - 1,080,000 (年薪)", Salary("year", 810000, 1080000)),
        ("NT$ 200 -  (時薪)", Salary("hour", 200, None)),
        ("NT$ 1,000 - 3,000 (論件計酬)", Salary("piece", 1000, 3000)),
        ("面議（經常性薪資達4萬元）", Salary("negotiable", None, None)),
    ],
)
def test_yourator_formats(text, expected):
    assert parse_yourator(text) == expected


def test_yourator_placeholder_maximum_means_no_upper_bound():
    # 刊登者把上限填成系統最大值，不是真的願意給月薪一千萬
    assert parse_yourator("NT$ 50,000 - 9,999,999 (月薪)") == Salary("month", 50000, None)


@pytest.mark.parametrize(
    ("kind", "low", "high", "expected"),
    [
        ("月薪", "30000", "33000", Salary("month", 30000, 33000)),
        ("月薪", "80000", "-", Salary("month", 80000, None)),
        ("時薪", "205", "210", Salary("hour", 205, 210)),
        ("論件計酬", "100", "350", Salary("piece", 100, 350)),
        ("部分工時(月薪)", "15000", "20000", Salary("parttime", 15000, 20000)),
        (
            "依學經歷、證照核薪(每月經常性薪資達4萬元以上)",
            "-",
            "-",
            Salary("negotiable", None, None),
        ),
    ],
)
def test_taiwanjobs_formats(kind, low, high, expected):
    assert parse_taiwanjobs(kind, low, high) == expected


def test_monthly_bounds_convert_annual_pay_by_twelve():
    s = Salary("year", 1_200_000, 1_800_000)
    assert (s.monthly_low, s.monthly_high) == (100_000, 150_000)


def test_hourly_and_daily_pay_are_not_converted_to_a_monthly_salary():
    # 時薪職缺多半是實習或兼職，乘 160 小時會變成不存在的「月薪」
    assert Salary("hour", 200, 250).monthly_low is None
    assert Salary("day", 2000, 2500).monthly_low is None
    assert Salary("parttime", 15000, 20000).monthly_low is None


@pytest.mark.parametrize(
    ("salary", "level"),
    [
        (Salary("month", 38000, 43000), BELOW),
        (Salary("month", 40000, None), ABOVE),
        (Salary("year", 480_000, 600_000), ABOVE),
        (Salary("negotiable", None, None), UNDISCLOSED),
    ],
)
def test_pay_is_sorted_by_whether_the_floor_reaches_40000(salary, level):
    assert salary.level(minimum_wage=29_500) == level


def test_pay_that_cannot_be_compared_has_no_level():
    assert Salary("hour", 250, 300).level(minimum_wage=29_500) is None
    # 真實案例：兼職老師填「月薪 300 元」，其實是時薪
    assert Salary("month", 300, 450).level(minimum_wage=29_500) is None
