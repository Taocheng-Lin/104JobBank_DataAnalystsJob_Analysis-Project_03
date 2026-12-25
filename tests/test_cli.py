import json
from pathlib import Path

import pytest

from jobmarket.cli import main
from jobmarket.snapshot import latest, load
from jobmarket.sources.taiwanjobs import CITIES
from jobmarket.sources.wages import INDUSTRIES
from tests.test_taiwanjobs import body, row
from tests.test_wages import CSV as WAGES


@pytest.fixture
def downloaded(tmp_path, fixture_text):
    """假裝當天的檔案都已經下載好：client 讀到快取就不會連網。"""
    raw = tmp_path / "raw/2026-12-24"
    listing = {
        "id": 1,
        "name": "【台北】數據分析師",
        "path": "/companies/demo/jobs/1",
        "salary": "NT$ 50,000 -  (月薪)",
        "location": "臺北市",
        "company": {"brand": "範例公司"},
    }
    files = {
        "yourator/list/0001.json": json.dumps({"payload": {"hasMore": False, "jobs": [listing]}}),
        "yourator/job/1.html": fixture_text("yourator_job.html"),
        **{f"taiwanjobs/{code}_all.csv": "﻿" for code in CITIES},
        "taiwanjobs/01_all.csv": body(row(1), row(2))[1],
        **{f"wages/{resource}.csv": WAGES for resource in INDUSTRIES.values()},
    }
    for name, content in files.items():
        (raw / name).parent.mkdir(parents=True, exist_ok=True)
        (raw / name).write_text(content, "utf-8")
    return tmp_path


def test_fetch_turns_the_downloaded_files_into_a_snapshot(downloaded, capsys):
    assert main(["--data", str(downloaded), "fetch", "--day", "2026-12-24"]) == 0
    s = load(latest(downloaded / "snapshots"))
    assert s.jobs["title"].tolist() == ["數據分析師"]
    assert (len(s.yourator), len(s.taiwanjobs), len(s.wages)) == (1, 2, 10)
    assert "資料職缺 1" in capsys.readouterr().out


def test_command_is_required(capsys):
    with pytest.raises(SystemExit):
        main([])
    assert "fetch" in capsys.readouterr().err


def test_report_is_written_from_the_newest_snapshot(downloaded, capsys):
    legacy = Path(__file__).parents[1] / "data/legacy-2022"
    (downloaded / "legacy-2022").symlink_to(legacy)
    for day in ("2026-12-23", "2026-12-24"):
        (downloaded / f"raw/{day}").exists() or (downloaded / f"raw/{day}").symlink_to(
            downloaded / "raw/2026-12-24"
        )
        main(["--data", str(downloaded), "fetch", "--day", day])
    out = downloaded / "site/index.html"
    assert main(["--data", str(downloaded), "report", "--out", str(out)]) == 0
    assert "2026-12-24" in out.read_text("utf-8")
    assert str(out) in capsys.readouterr().out
