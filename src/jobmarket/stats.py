"""報告用到的三種統計，都適合「樣本不大、薪資有大量重複值」的情況。"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np
import pandas as pd

Z95 = 1.959964


class Median(NamedTuple):
    value: float
    low: float | None
    high: float | None


def median_ci(values: Sequence[float]) -> Median:
    """中位數與 95% 信賴區間（次序統計量法，不假設薪資呈常態）。

    樣本少於 6 筆時，連最小到最大都蓋不到 95%，區間回傳 None。
    """
    x = np.sort(np.asarray(values, dtype=float))
    n = len(x)
    below, k = 0.0, 0
    while (below := below + _coin_flips(n, k)) <= 0.025:
        k += 1
    if k == 0:
        return Median(float(np.median(x)), None, None)
    return Median(float(np.median(x)), float(x[k - 1]), float(x[n - k]))


def _coin_flips(n: int, k: int) -> float:
    """丟 n 次公正硬幣剛好 k 次正面的機率；用對數算，n 上萬也不會溢位。"""
    log = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
    return math.exp(log - n * math.log(2))


def wilson(hits: int, n: int) -> tuple[float, float]:
    """比例的 95% 信賴區間；比例接近 0 或 1 時仍然可靠。"""
    p, z2 = hits / n, Z95**2
    centre = p + z2 / (2 * n)
    spread = Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    low, high = (centre - spread) / (1 + z2 / n), (centre + spread) / (1 + z2 / n)
    return max(low, 0.0), min(high, 1.0)


def share(hits: int, n: int) -> dict:
    low, high = wilson(hits, n)
    return {"hits": int(hits), "n": int(n), "share": hits / n, "low": low, "high": high}


def median(values: Sequence[float]) -> dict:
    return {"n": len(values), **median_ci(values)._asdict()}


def permutation_p(
    values: Sequence[float],
    groups: Sequence,
    group,
    strata: Sequence | None = None,
    rounds: int = 20_000,
) -> float:
    """「group 這一組的數值特別高或特別低」是不是碰巧的雙尾 p 值。

    用名次而不是金額，少數極高薪才不會主導結果。給了 strata 就只在同一層裡
    交換組別，例如只拿同年資的職缺互相比較。
    """
    ranks = pd.Series(values, dtype=float).rank().to_numpy()
    member = np.array([g == group for g in groups])
    layer = np.zeros(len(ranks)) if strata is None else np.asarray(strata)
    rng = np.random.default_rng(0)
    expected, shuffled = 0.0, np.zeros(rounds)
    for s in np.unique(layer):
        here = layer == s
        expected += ranks[here].mean() * member[here].sum()
        shuffled += rng.permuted(np.tile(member[here], (rounds, 1)), axis=1) @ ranks[here]
    observed = abs(ranks[member].sum() - expected)
    return float((np.sum(np.abs(shuffled - expected) >= observed - 1e-9) + 1) / (rounds + 1))
