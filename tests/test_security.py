"""Security-focused regression tests: token leakage, logs, CLI defaults."""
import json
import logging
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

import truly
from app import TokenRedactingFilter, _client_is_local, create_app, redact_token
from config_store import ConfigStore
from control_loop import ControlEngine
from state import AppState
from tests.fakes import FakeController


def _make_client(tmp_path, token="s3cret", verbose=False):
    store = ConfigStore(str(tmp_path / "configs"))
    store.write_configs("r6.json", {})
    state = AppState.from_store(store)
    fake = FakeController()
    engine = ControlEngine(state, fake)
    app = create_app(state, store, engine, fake, token=token, verbose=verbose)
    return TestClient(app)


def test_redact_token_helper_and_logging_filter():
    assert (
        redact_token("GET /status?token=super-secret&x=1")
        == "GET /status?token=***&x=1"
    )
    assert redact_token("/ws?foo=1&TOKEN=abc%20def") == "/ws?foo=1&TOKEN=***"
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s" %d',
        ("127.0.0.1", "GET", "/status?token=super-secret", 200),
        None,
    )
    assert TokenRedactingFilter().filter(record) is True
    assert "super-secret" not in record.getMessage()
    assert "token=***" in record.getMessage()


def test_access_logs_never_contain_tokens(tmp_path, caplog):
    client = _make_client(tmp_path, token="topsecret123", verbose=True)
    with caplog.at_level(logging.INFO, logger="truly.access"):
        assert client.get("/status?token=topsecret123").status_code == 200
        assert client.get("/status?token=wrongtoken").status_code == 401
        assert client.get("/status").status_code == 401
        assert client.post("/auth", headers={"Authorization": "Bearer topsecret123"}).status_code == 204
        assert client.get("/status").status_code == 200
        assert client.get("/status", headers={"X-Auth-Token": "topsecret123"}).status_code == 200
        assert client.get("/status", headers={"Authorization": "Bearer wrongtoken"}).status_code == 401
        assert client.get("/?token=topsecret123").status_code == 200
    records = [r for r in caplog.records if r.name == "truly.access"]
    assert records, "expected sanitized access log records"
    log_text = "\n".join(r.getMessage() for r in records)
    assert "topsecret123" not in log_text
    assert "wrongtoken" not in log_text
    # Query strings are not logged at all; only method/path/status.
    assert "GET /status 200" in log_text
    assert "GET /status 401" in log_text
    assert "?" not in log_text


def test_default_concise_logging_suppresses_routine_requests(tmp_path, caplog):
    client = _make_client(tmp_path, token="s3cret", verbose=False)
    with caplog.at_level(logging.INFO, logger="truly.access"):
        assert client.get("/status").status_code == 401
        assert client.get("/status?token=s3cret").status_code == 200
        assert client.get("/static/app.js").status_code == 200
        assert client.post(
            "/toggle", headers={"Authorization": "Bearer s3cret"}
        ).status_code == 200
        assert client.get("/configs").status_code == 401
        records = [r for r in caplog.records if r.name == "truly.access"]
        # Only the non-/status 401 error is logged by default (as a warning).
        assert len(records) == 1
        assert records[0].levelno == logging.WARNING
        assert "GET /configs 401" in records[0].getMessage()
        assert "s3cret" not in records[0].getMessage()

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="truly.access"):
        # 404 on a config file is an actionable error and is logged.
        assert client.delete("/config-files/missing.json").status_code == 401
        assert client.post("/auth", headers={"Authorization": "Bearer s3cret"}).status_code == 204
        assert client.delete("/config-files/missing.json").status_code == 404
        records = [r for r in caplog.records if r.name == "truly.access"]
        assert any("DELETE /config-files/missing.json 404" in r.getMessage() for r in records)


def test_auth_errors_and_responses_never_echo_tokens(tmp_path):
    client = _make_client(tmp_path, token="s3cret")
    bad = "wrong-secret-token"
    responses = [
        client.get("/status"),
        client.get(f"/status?token={bad}"),
        client.get("/status", headers={"Authorization": f"Bearer {bad}"}),
        client.get("/status", headers={"X-Auth-Token": bad}),
        client.post("/auth", headers={"Authorization": f"Bearer {bad}"}),
    ]
    for response in responses:
        assert response.status_code == 401
        assert response.json() == {"detail": "Unauthorized"}
        assert bad not in response.text
        assert "s3cret" not in response.text
        assert all("token" not in k.lower() and "s3cret" not in v for k, v in response.headers.items())

    ok = client.post("/auth", headers={"Authorization": "Bearer s3cret"})
    assert ok.status_code == 204
    assert ok.text == ""
    # The token is only in the expected Set-Cookie header; no other header leaks it.
    for key, value in ok.headers.items():
        if key.lower() != "set-cookie":
            assert "s3cret" not in value


def test_truly_loggers_have_redacting_filters():
    truly.configure_logging()
    for name in ("", "uvicorn", "uvicorn.error", "uvicorn.access", "truly.access"):
        filters = logging.getLogger(name).filters
        assert any(isinstance(f, TokenRedactingFilter) for f in filters), name


def test_cli_defaults_to_localhost_and_prints_fragment_token(monkeypatch, capsys):
    args = truly.parse_args([])
    assert args.host == "127.0.0.1"
    assert args.port == 8000
    assert args.token is None
    assert args.ssl_certfile is None and args.ssl_keyfile is None

    with pytest.raises(SystemExit):
        truly.parse_args(["--ssl-certfile", "cert.pem"])
    with pytest.raises(SystemExit):
        truly.parse_args(["--ssl-keyfile", "key.pem"])

    captured = {}

    def fake_run(app, **kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(truly, "build_app", lambda **kwargs: object())
    monkeypatch.setattr(
        truly, "get_local_ips", lambda: ["192.0.2.10", "10.0.0.5"]
    )
    monkeypatch.setattr(truly.uvicorn, "run", fake_run)
    truly.main(["--lan", "--port", "9000", "--token", "s3 cret&#"])
    out = capsys.readouterr().out
    # Token is in a URL fragment (never sent to the server) with percent-encoding.
    assert "Truly Recoil v" in out
    assert "#token=s3%20cret%26%23" in out
    assert "?token=" not in out
    assert "http://localhost:9000/" in out
    assert "http://192.0.2.10:9000/" in out
    assert "http://10.0.0.5:9000/" in out
    assert "plain HTTP" in out
    assert "local/private network clients" in out
    assert "Windows Firewall" in out
    # 0.0.0.0 is a bind address, never shown as a browser URL.
    assert "0.0.0.0" not in out
    # Uvicorn access log disabled; sanitized middleware logging is used instead.
    assert captured["access_log"] is False
    assert captured["log_level"] == "warning"
    assert captured["host"] == "0.0.0.0"
    assert captured["port"] == 9000


def test_cli_localhost_default_prints_only_local_url(monkeypatch, capsys):
    captured = {}
    monkeypatch.setattr(truly, "build_app", lambda **kwargs: object())
    monkeypatch.setattr(truly, "get_local_ips", lambda: ["192.0.2.10"])
    monkeypatch.setattr(truly.uvicorn, "run", lambda app, **kw: captured.update(kw))
    truly.main([])
    out = capsys.readouterr().out
    assert "Truly Recoil v" in out
    assert "http://localhost:8000/" in out
    assert "192.0.2.10" not in out
    assert "0.0.0.0" not in out
    assert captured["host"] == "127.0.0.1"
    assert captured["log_level"] == "warning"


def test_cli_lan_flag_parsing_and_conflicts():
    args = truly.parse_args(["--lan"])
    assert args.host == "0.0.0.0" and args.lan is True
    assert truly.parse_args(["--host", "0.0.0.0"]).host == "0.0.0.0"
    assert truly.parse_args(["--host", "192.168.1.50"]).host == "192.168.1.50"
    with pytest.raises(SystemExit):
        truly.parse_args(["--lan", "--host", "127.0.0.1"])
    args = truly.parse_args(["--verbose"])
    assert args.verbose is True
    assert truly.parse_args(["-v"]).verbose is True


def test_lan_ip_detection_filters_unusable_addresses():
    assert truly._usable_lan_ip("192.168.1.20") is True
    assert truly._usable_lan_ip("10.0.0.5") is True
    for bad in ("127.0.0.1", "169.254.10.20", "0.0.0.0", "224.0.0.1", "not-an-ip"):
        assert truly._usable_lan_ip(bad) is False
    ips = truly.get_local_ips()
    assert len(ips) == len(set(ips))
    assert all(truly._usable_lan_ip(ip) for ip in ips)


def test_local_client_detection_for_lan_restriction():
    for host in (
        "127.0.0.1",
        "::1",
        "192.168.1.50",
        "10.0.0.8",
        "172.16.5.4",
        "169.254.10.2",
        "100.64.1.9",
        "::ffff:192.168.1.5",
        "203.0.113.10",  # documentation/reserved range (not globally routed)
        "testclient",
        None,
        "",
    ):
        assert _client_is_local(host) is True, host
    for host in ("8.8.8.8", "1.1.1.1", "2001:4860:4860::8888"):
        assert _client_is_local(host) is False, host


def test_wildcard_lan_bind_accepts_local_clients_only(tmp_path):
    store = ConfigStore(str(tmp_path / "configs"))
    store.write_configs("r6.json", {})
    state = AppState.from_store(store)
    fake = FakeController()
    engine = ControlEngine(state, fake)
    app = create_app(
        state, store, engine, fake, restrict_local_clients=True, verbose=True
    )

    public = TestClient(app, client=("8.8.8.8", 50000))
    assert public.get("/").status_code == 403
    assert public.get("/static/app.js").status_code == 403
    assert public.get("/status").status_code == 403
    assert public.get("/status").json() == {"detail": "Forbidden"}
    with pytest.raises(Exception):
        with public.websocket_connect("/ws"):
            pass

    private = TestClient(app, client=("192.168.1.25", 50000))
    assert private.get("/").status_code == 200
    assert private.get("/status").status_code == 200
    with private.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"pull_down": 41}))
        deadline = time.monotonic() + 2.0
        while state.get_active_value() != 41.0 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert state.get_active_value() == 41.0

    loopback = TestClient(app, client=("127.0.0.1", 50000))
    assert loopback.get("/").status_code == 200
    assert loopback.post("/toggle").status_code == 200


def test_cli_restricts_wildcard_bind_to_local_clients(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        truly,
        "build_app",
        lambda **kwargs: captured.update(kwargs) or object(),
    )
    monkeypatch.setattr(truly, "get_local_ips", lambda: ["192.0.2.10"])
    monkeypatch.setattr(truly.uvicorn, "run", lambda *a, **kw: None)

    truly.main(["--lan"])
    assert captured["restrict_local_clients"] is True
    truly.main(["--host", "127.0.0.1"])
    assert captured["restrict_local_clients"] is False
    truly.main(["--host", "0.0.0.0"])
    assert captured["restrict_local_clients"] is True


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_real_cli_logs_never_contain_token():
    token = "super-secret-cli-token"
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            str(Path(__file__).resolve().parent.parent / "truly.py"),
            "--verbose",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--token",
            token,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(base + "/static/app.js", timeout=0.25).status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            pytest.fail("truly.py CLI did not start in time")

        # Exercise legacy query token (the most likely way to end up in access logs).
        assert httpx.get(base + f"/status?token={token}", timeout=2).status_code == 200
        assert httpx.get(base + "/status", timeout=2).status_code == 401
        auth = httpx.post(
            base + "/auth", headers={"Authorization": f"Bearer {token}"}, timeout=2
        )
        assert auth.status_code == 204
        assert token not in auth.text
        cookie = auth.cookies.get("truly_token")
        assert httpx.get(base + "/status", cookies={"truly_token": cookie}, timeout=2).status_code == 200
        time.sleep(0.15)
    finally:
        proc.terminate()
        try:
            output, _ = proc.communicate(timeout=5)
        except Exception:
            proc.kill()
            output, _ = proc.communicate()

    # Startup banner (indented lines) intentionally prints the token URL; logs must not contain it.
    banner_lines = [line for line in output.splitlines() if line.startswith("  ")]
    assert any(f"#token={token}" in line for line in banner_lines)
    log_lines = [line for line in output.splitlines() if not line.startswith("  ")]
    log_text = "\n".join(log_lines)
    assert "truly.access" in log_text
    assert "GET /status 200" in log_text
    assert "GET /status 401" in log_text
    assert token not in log_text
    assert "?token=" not in log_text
    # Uvicorn's own access log (which includes query strings) must be disabled.
    assert '"GET /status?token=' not in output


def test_real_cli_default_output_is_concise():
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            str(Path(__file__).resolve().parent.parent / "truly.py"),
            "--port",
            str(port),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(base + "/static/app.js", timeout=0.25).status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            pytest.fail("truly.py CLI did not start in time")
        for _ in range(3):
            assert httpx.get(base + "/status", timeout=2).status_code == 200
            assert httpx.get(base + "/static/app.js", timeout=2).status_code == 200
        time.sleep(0.15)
    finally:
        proc.terminate()
        try:
            output, _ = proc.communicate(timeout=5)
        except Exception:
            proc.kill()
            output, _ = proc.communicate()

    assert f"Truly Recoil v" in output
    assert "http://localhost:" in output
    assert "LAN/phone access" in output
    assert "truly.access" not in output   # routine successful requests suppressed
    assert "GET /status" not in output
    assert "GET /static/app.js" not in output
    # Uvicorn's own startup chatter is quiet by default.
    assert "Started server process" not in output
    assert "Application startup complete" not in output
