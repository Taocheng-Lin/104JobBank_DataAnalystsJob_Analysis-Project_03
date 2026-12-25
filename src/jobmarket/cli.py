"""命令列工具。

jobmarket fetch     下載今天的公開職缺，存成 data/snapshots/<日期>/
jobmarket report    用最新的快照產生 docs/index.html
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from jobmarket import snapshot as snapshots
from jobmarket.analysis import summarise
from jobmarket.http import PoliteClient
from jobmarket.jobs import from_taiwanjobs, from_yourator
from jobmarket.legacy import load_2022, recheck
from jobmarket.report import render
from jobmarket.sources.taiwanjobs import fetch_vacancies
from jobmarket.sources.wages import fetch_wages
from jobmarket.sources.yourator import fetch_listings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobmarket", description="台灣資料職缺分析")
    parser.add_argument("--data", type=Path, default=Path("data"), help="資料夾（預設 data）")
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="下載公開職缺並存成快照（約 20 分鐘，可中斷再續）")
    fetch.add_argument("--day", default=date.today().isoformat(), help="快照日期（預設今天）")
    fetch.set_defaults(run=lambda a: _fetch(a.data, a.day))

    report = commands.add_parser("report", help="用最新的快照產生報告網頁")
    report.add_argument("--out", type=Path, default=Path("docs/index.html"), help="輸出檔案")
    report.set_defaults(run=lambda a: _report(a.data, a.out))

    args = parser.parse_args(argv)
    args.run(args)
    return 0


def _fetch(data: Path, day: str) -> None:
    client = PoliteClient(data / "raw" / day)
    print("下載 Yourator 職缺列表…", flush=True)
    listings = fetch_listings(client)
    print(f"  {len(listings):,} 筆。打開可能是資料職的內文頁…", flush=True)
    jobs = from_yourator(client, listings)
    print("下載台灣就業通全部職缺…", flush=True)
    vacancies = fetch_vacancies(client)
    print(f"  {len(vacancies):,} 筆。下載勞動部薪資調查…", flush=True)
    jobs += from_taiwanjobs(vacancies)
    result = snapshots.build(day, jobs, listings, vacancies, fetch_wages(client))
    folder = snapshots.save(result, data / "snapshots")
    print(f"資料職缺 {len(jobs)} 個，快照存在 {folder}")


def _report(data: Path, out: Path) -> None:
    old = data / "legacy-2022"
    legacy = recheck(load_2022(old / "raw_2022-05.csv"), load_2022(old / "raw_2022-06.csv"))
    newest = snapshots.load(snapshots.latest(data / "snapshots"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(summarise(newest, legacy)), "utf-8")
    print(f"{newest.day} 的報告寫在 {out}")
