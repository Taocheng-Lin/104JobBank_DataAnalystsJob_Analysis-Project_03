import pytest

from jobmarket.fields import city, clean_title, education, experience_years


@pytest.mark.parametrize(
    ("place", "expected"),
    [
        ("台北市中山區", "台北市"),
        ("臺中市", "台中市"),
        ("新竹市", "新竹市"),
        ("彰化縣員林市", "彰化縣"),
        ("新竹市新竹市", "新竹市"),
        ("越南", None),
        ("香港特別行政區", None),
        ("美國俄亥俄州", None),
        ("", None),
    ],
)
def test_city(place, expected):
    assert city(place) == expected


@pytest.mark.parametrize(
    ("text", "years"),
    [("經歷不拘", 0), ("無", 0), ("1年內", 0), ("1年以上", 1), ("10年以上", 10)],
)
def test_experience_years(text, years):
    assert experience_years(text) == years


@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("學歷不拘", "不拘"),
        ("不拘", "不拘"),
        ("國中", "高中職以下"),
        ("高職", "高中職以下"),
        ("高中以下", "高中職以下"),
        ("專科", "專科"),
        ("大學", "大學"),
        ("博士", "博士"),
    ],
)
def test_education(text, level):
    assert education(text) == level


@pytest.mark.parametrize("parse", [experience_years, education])
def test_unknown_wording_raises_instead_of_guessing(parse):
    with pytest.raises(ValueError, match="看不懂"):
        parse("隨緣")


@pytest.mark.parametrize(
    ("title", "cleaned"),
    [
        ("水電學徒【可直接電洽 0912345678】", "水電學徒【可直接電洽 …】"),
        ("技術員 洽王先生 0912-345-678或＋line聯繫", "技術員 洽王先生 …或＋line聯繫"),
        ("機電人員★歡迎來電(03)1234567★", "機電人員★歡迎來電…★"),
        ("業務助理 (速洽王小姐(02)1234-5678)", "業務助理 (速洽王小姐…)"),
        ("行政助理(意者請洽037-123456分機1234聯繫)", "行政助理(意者請洽…聯繫)"),
        ("客服 免付費電話 0800-123-456", "客服 免付費電話 …"),
        ("教保員 履歷寄a.b-c@mail.example.com", "教保員 履歷寄…"),
    ],
)
def test_contact_details_written_into_a_title_are_masked(title, cleaned):
    """刊登者常把手機寫進職稱；分析用不到，也不該永久留在公開的 repo。"""
    assert clean_title(title) == cleaned


@pytest.mark.parametrize(
    "title",
    [
        "約聘技術員(公告編號2026183延長公告)",
        "資訊網路系統工程師【JD-0000023】",
        "教保員1名(計畫薪資38700元)計畫期間1150701-1151231",
        "餐廳廚師 [正職 月薪 38000-40000 起]",
        "客服專員-【12/23(三)下午1430-1600，前金教會1樓】",
        "作業員 早班0900-1800",
        "作業員 早班09001800",
        "展場人員 0205-0301",
    ],
)
def test_other_numbers_in_a_title_are_kept(title):
    assert clean_title(title) == title


def test_title_is_put_on_one_line():
    assert clean_title("  資料\n分析師\t (台北) ") == "資料 分析師 (台北)"
