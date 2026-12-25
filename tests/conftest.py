import threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


class ScriptedServer:
    """真的 HTTP 伺服器：每個路徑依序回應預先排好的 (狀態碼, 內容)，最後一個會重複。"""

    def __init__(self):
        self.script = {}
        self.requests = []
        self._served = defaultdict(int)
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.requests.append((self.path, dict(self.headers)))
                replies = outer.script[self.path]
                i = min(outer._served[self.path], len(replies) - 1)
                outer._served[self.path] += 1
                status, body = replies[i]
                data = body.encode()
                self.send_response(status)
                # 宣告的長度比實際長，模擬傳到一半斷線
                truncated = status == 200 and body.startswith("TRUNCATED")
                self.send_header("Content-Length", str(len(data) + (50 if truncated else 0)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._httpd.server_port}"
        threading.Thread(target=self._httpd.serve_forever, args=(0.01,), daemon=True).start()

    def close(self):
        self._httpd.shutdown()
        self._httpd.server_close()


@pytest.fixture
def server():
    s = ScriptedServer()
    yield s
    s.close()


@pytest.fixture
def fixture_text():
    return lambda name: (FIXTURES / name).read_text("utf-8")
