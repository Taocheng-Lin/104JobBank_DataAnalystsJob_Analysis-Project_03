"""有禮貌的下載器：限速、快取、失敗重試；被拒絕就停。"""

from __future__ import annotations

import time
from pathlib import Path

import requests

USER_AGENT = "job-market-study-bot/2.0"
ATTEMPTS = 5
_REFUSED = {401, 403, 429}


class AccessDenied(RuntimeError):
    """網站拒絕程式存取。這是對方的決定，不重試也不換身分繞過。"""


class PoliteClient:
    def __init__(self, raw_dir: Path, min_interval: float = 1.5, backoff: float = 3.0):
        self.raw_dir = Path(raw_dir)
        self.min_interval = min_interval
        self.backoff = backoff
        self._last_request = float("-inf")
        self._session = requests.Session()
        self._session.headers["User-Agent"] = USER_AGENT

    def get(self, url: str, save_as: str, params: dict | None = None) -> str:
        """回傳內容；同一個 save_as 已經抓過就直接讀檔。"""
        path = self.raw_dir / save_as
        if not path.exists():
            body = self._download(url, params)
            path.parent.mkdir(parents=True, exist_ok=True)
            # 寫完才改成正式檔名，中途被打斷就不會留下半個檔案
            unfinished = path.with_name(path.name + ".part")
            unfinished.write_bytes(body)
            unfinished.replace(path)
        return path.read_bytes().decode("utf-8")

    def _download(self, url: str, params: dict | None) -> bytes:
        error: Exception | None = None
        for attempt in range(ATTEMPTS):
            if attempt:
                time.sleep(self.backoff * attempt)
            self._wait_turn()
            try:
                r = self._session.get(url, params=params, timeout=60)
                if r.status_code in _REFUSED:
                    raise AccessDenied(f"{url} 拒絕存取（HTTP {r.status_code}）")
                r.raise_for_status()
            except requests.RequestException as e:
                error = e
                continue
            return r.content
        raise RuntimeError(f"{url} 連續 {ATTEMPTS} 次失敗") from error

    def _wait_turn(self) -> None:
        delay = self._last_request + self.min_interval - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._last_request = time.monotonic()
