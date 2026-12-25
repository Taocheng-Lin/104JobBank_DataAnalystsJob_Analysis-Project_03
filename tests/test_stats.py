import pytest

from jobmarket.stats import median_ci, permutation_p, wilson


def test_median_interval_uses_the_textbook_order_statistics():
    # n=10 時，95% 信賴區間是第 2 小到第 9 小的值（二項分布表，實際涵蓋率 97.9%）
    assert median_ci([10, 20, 30, 40, 50, 60, 70, 80, 90, 100]) == (55, 20, 90)


def test_too_few_values_give_no_interval_instead_of_a_misleading_one():
    # 5 筆時就算取最小到最大，涵蓋率也只有 93.75%
    assert median_ci([1, 2, 3, 4, 5]) == (3, None, None)
    assert median_ci([1, 2, 3, 4, 5, 6]) == (3.5, 1, 6)


def test_large_samples_match_the_normal_approximation():
    # 大樣本時，下界名次約為 (n - 1.96√n) / 2 = 4902
    m = median_ci(range(1, 10_001))
    assert m.value == 5000.5
    assert m.low == pytest.approx(4902, abs=1)
    assert m.high == 10_001 - m.low


def test_order_of_the_input_does_not_matter():
    assert median_ci([3, 1, 2, 6, 5, 4]) == median_ci([1, 2, 3, 4, 5, 6])


def test_wilson_interval_matches_published_values():
    assert wilson(8, 10) == pytest.approx((0.490, 0.943), abs=0.001)
    assert wilson(0, 10) == pytest.approx((0, 0.278), abs=0.001)


def test_wilson_stays_inside_zero_and_one():
    assert wilson(32, 32)[1] <= 1
    assert wilson(0, 32)[0] >= 0


def test_permutation_test_agrees_with_the_exact_answer():
    # 3 對 3 完全分開：20 種分法裡只有 2 種一樣極端，p = 0.1
    assert permutation_p([1, 2, 3, 4, 5, 6], list("aaabbb"), "a") == pytest.approx(0.1, abs=0.01)


def test_permutation_test_finds_nothing_when_groups_are_alike():
    assert permutation_p([1, 2, 1, 2, 1, 2, 1, 2], list("aabbaabb"), "a") > 0.9


def test_strata_remove_a_difference_caused_by_the_other_variable():
    # b 看起來薪水高，只是因為 b 都是資深；同年資裡兩組一樣
    values = [10, 11, 10, 11, 10, 11, 30, 31, 30, 31, 30, 31]
    groups = list("aaaaababbbbb")
    seniority = [0] * 6 + [1] * 6
    assert permutation_p(values, groups, "a") < 0.05
    assert permutation_p(values, groups, "a", strata=seniority) > 0.3
