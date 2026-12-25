import time
from pathlib import Path

import pytest

from jobmarket.http import AccessDenied, PoliteClient


@pytest.fixture
def client(tmp_path):
    return PoliteClient(tmp_path, min_interval=0, backoff=0)


def test_transient_server_error_is_retried(server, client):
    server.script["/a"] = [(503, "busy"), (200, "ok")]
    assert client.get(server.url + "/a", "a.txt") == "ok"


def test_connection_cut_mid_response_is_retried_not_saved_half_done(server, client, tmp_path):
    # 就業通的伺服器實際會傳到一半斷線
    server.script["/a"] = [(200, "TRUNCATED half"), (200, "whole")]
    assert client.get(server.url + "/a", "a.txt") == "whole"
    assert (tmp_path / "a.txt").read_text() == "whole"


def test_download_interrupted_while_saving_is_fetched_again(server, client, monkeypatch):
    server.script["/a"] = [(200, "whole")]
    write = Path.write_bytes

    def press_ctrl_c_half_way(path, body):
        write(path, body[:2])
        raise KeyboardInterrupt

    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(Path, "write_bytes", press_ctrl_c_half_way)
        client.get(server.url + "/a", "a.txt")
    assert client.get(server.url + "/a", "a.txt") == "whole"


@pytest.mark.parametrize("status", [401, 403, 429])
def test_refusal_stops_immediately_without_retry(server, client, status):
    server.script["/a"] = [(status, "no bots"), (200, "secret")]
    with pytest.raises(AccessDenied):
        client.get(server.url + "/a", "a.txt")
    assert len(server.requests) == 1


def test_gives_up_after_repeated_failures(server, client):
    server.script["/a"] = [(500, "down")]
    with pytest.raises(RuntimeError, match="/a"):
        client.get(server.url + "/a", "a.txt")
    assert len(server.requests) == 5


def test_saved_response_is_reused_instead_of_requested_again(server, client):
    server.script["/a"] = [(200, "first"), (200, "second")]
    client.get(server.url + "/a", "a.txt")
    assert client.get(server.url + "/a", "a.txt") == "first"
    assert len(server.requests) == 1


def test_requests_are_spaced_out(server, tmp_path):
    client = PoliteClient(tmp_path, min_interval=0.2)
    server.script = {"/a": [(200, "a")], "/b": [(200, "b")]}
    started = time.monotonic()
    client.get(server.url + "/a", "a.txt")
    client.get(server.url + "/b", "b.txt")
    assert time.monotonic() - started >= 0.2


def test_does_not_pretend_to_be_a_browser(server, client):
    server.script["/a"] = [(200, "ok")]
    client.get(server.url + "/a", "a.txt")
    agent = server.requests[0][1]["User-Agent"]
    assert "Mozilla" not in agent
    assert "bot" in agent


def test_cached_copy_is_identical_including_line_endings(server, client):
    server.script["/a"] = [(200, "x\r\ny")]
    first = client.get(server.url + "/a", "a.txt")
    assert first == client.get(server.url + "/a", "a.txt") == "x\r\ny"
