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
from app import TokenRedactingFilter, create_app, redact_token
from config_store import ConfigStore
from control_loop import ControlEngine
from state import AppState
from tests.fakes import FakeController


def _make_client(tmp_path, token="s3cret"):
    store = ConfigStore(str(tmp_path / "configs"))
    store.write_configs("r6.json", {})
    state = AppState.from_store(store)
    fake = FakeController()
    engine = ControlEngine(state, fake)
    app = create_app(state, store, engine, fake, token=token)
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
    client = _make_client(tmp_path, token="topsecret123")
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

    monkeypatch.setattr(truly, "build_app", lambda token=None: object())
    monkeypatch.setattr(truly, "get_local_ip", lambda: "192.0.2.10")
    monkeypatch.setattr(truly.uvicorn, "run", fake_run)
    truly.main(["--host", "0.0.0.0", "--port", "9000", "--token", "s3 cret&#"])
    out = capsys.readouterr().out
    # Token is in a URL fragment (never sent to the server) with percent-encoding.
    assert "#token=s3%20cret%26%23" in out
    assert "?token=" not in out
    assert "http://localhost:9000/" in out
    assert "http://192.0.2.10:9000/" in out
    assert "plain HTTP" in out
    # Uvicorn access log disabled; sanitized middleware logging is used instead.
    assert captured["access_log"] is False
    assert captured["host"] == "0.0.0.0"
    assert captured["port"] == 9000


def test_cli_localhost_default_prints_only_local_url(monkeypatch, capsys):
    captured = {}
    monkeypatch.setattr(truly, "build_app", lambda token=None: object())
    monkeypatch.setattr(truly, "get_local_ip", lambda: "192.0.2.10")
    monkeypatch.setattr(truly.uvicorn, "run", lambda app, **kw: captured.update(kw))
    truly.main([])
    out = capsys.readouterr().out
    assert "http://localhost:8000/" in out
    assert "192.0.2.10" not in out
    assert captured["host"] == "127.0.0.1"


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

    # Startup banner intentionally prints the token URL; logs must not contain it.
    log_lines = [
        line
        for line in output.splitlines()
        if "Open on this PC" not in line and "Open on another PC" not in line
    ]
    log_text = "\n".join(log_lines)
    assert "truly.access" in log_text
    assert "GET /status 200" in log_text
    assert "GET /status 401" in log_text
    assert token not in log_text
    assert "?token=" not in log_text
    # Uvicorn's own access log (which includes query strings) must be disabled.
    assert '"GET /status?token=' not in output
