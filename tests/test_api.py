import json
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import create_app
from config_store import ConfigStore
from control_loop import ControlEngine
from state import AppState, Settings
from tests.fakes import FakeController


class Env:
    def __init__(self, tmp_path, token=None):
        self.tmp_path = tmp_path
        self.config_dir = str(tmp_path / "configs")
        self.store = ConfigStore(self.config_dir)
        self.store.write_configs(
            "r6.json",
            {
                "m4": {
                    "pull_down": 84.0,
                    "horizontal": -3.0,
                    "horizontal_delay_ms": 0,
                    "horizontal_duration_ms": 0,
                }
            },
        )
        self.state = AppState.from_store(self.store)
        self.fake = FakeController()
        self.engine = ControlEngine(self.state, self.fake)
        self.app = create_app(
            self.state, self.store, self.engine, self.fake, token=token
        )
        self.persister = self.app.state.persister
        self.client = TestClient(self.app)


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


def wait_until(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


# ---------------------------------------------------------------------------
# Status / toggle
# ---------------------------------------------------------------------------


def test_status_includes_hardware_connection(env):
    data = env.client.get("/status").json()
    assert data["version"] == "2.0.0"
    assert data["makcu_connected"] is True
    assert data["is_enabled"] is False
    assert data["toggle_button"] == "M5"
    assert data["current_config_file"] == "r6.json"

    env.fake.connected = False
    assert env.client.get("/status").json()["makcu_connected"] is False


def test_toggle_endpoint(env):
    assert env.client.post("/toggle").json() == {"is_enabled": True}
    assert env.client.post("/toggle").json() == {"is_enabled": False}


def test_toggle_button_endpoint_and_persistence(env):
    r = env.client.post("/toggle-button", json={"button": "M4"})
    assert r.status_code == 200
    assert r.json() == {"toggle_button": "M4"}

    r = env.client.post("/toggle-button", json={"button": ""})
    assert r.status_code == 200
    assert r.json() == {"toggle_button": ""}

    r = env.client.post("/toggle-button", json={"button": "LMB"})
    assert r.status_code == 400

    env.persister.flush()
    assert env.store.load_settings()["toggle_button"] == ""


# ---------------------------------------------------------------------------
# Config files
# ---------------------------------------------------------------------------


def test_config_files_list(env):
    data = env.client.get("/config-files").json()
    assert data == {"files": ["r6.json"], "current": "r6.json"}


def test_create_switch_delete_config_file(env):
    r = env.client.post("/config-files", json={"filename": "rust"})
    assert r.status_code == 200
    assert "rust.json" in r.json()["files"]

    r = env.client.post("/config-files/switch", json={"filename": "rust"})
    assert r.status_code == 200
    assert r.json() == {"current_config_file": "rust.json", "guns": {}}
    env.persister.flush()
    assert Settings.model_validate(env.store.load_settings()).current_config_file == "rust.json"

    # Guns are now written to the newly selected file.
    r = env.client.post(
        "/configs",
        json={
            "gun_name": "ak12",
            "pull_down_value": 85.0,
            "horizontal_value": -5.0,
            "horizontal_delay_ms": 0,
            "horizontal_duration_ms": 0,
        },
    )
    assert r.status_code == 200
    assert "ak12" in env.store.read_configs("rust.json")
    assert "ak12" not in env.store.read_configs("r6.json")

    r = env.client.delete("/config-files/rust.json")
    assert r.status_code == 200
    assert r.json()["files"] == ["r6.json"]
    assert env.state.get_current_config_file() == "r6.json"
    env.persister.flush()
    assert Settings.model_validate(env.store.load_settings()).current_config_file == "r6.json"


def test_create_config_file_rejects_invalid_duplicate_and_reserved(env):
    assert env.client.post("/config-files", json={"filename": "r6"}).status_code == 400
    assert env.client.post("/config-files", json={"filename": "../evil"}).status_code == 400
    assert env.client.post("/config-files", json={"filename": "bad!name"}).status_code == 400
    assert env.client.post("/config-files", json={"filename": "settings"}).status_code == 400
    # Traversal attempts must not create files outside the config directory.
    assert not (env.tmp_path / "evil.json").exists()
    assert env.client.get("/config-files").json()["files"] == ["r6.json"]


def test_switch_missing_or_invalid_config_file(env):
    assert env.client.post("/config-files/switch", json={"filename": "missing"}).status_code == 404
    assert env.client.post("/config-files/switch", json={"filename": "../evil"}).status_code == 400


def test_delete_default_or_missing_config_file(env):
    for name in ("r6.json", "R6.json", "r6"):
        assert env.client.delete(f"/config-files/{name}").status_code == 400
    assert env.client.delete("/config-files/missing.json").status_code == 404
    assert env.client.delete("/config-files/..%5Cevil.json").status_code == 400


def test_switch_is_case_insensitive_on_existing_names(env):
    r = env.client.post("/config-files/switch", json={"filename": "R6.JSON"})
    assert r.status_code == 200
    assert r.json()["current_config_file"] == "r6.json"


# ---------------------------------------------------------------------------
# Guns
# ---------------------------------------------------------------------------


def test_gun_crud(env):
    guns = env.client.get("/configs").json()
    assert list(guns) == ["m4"]

    r = env.client.post(
        "/configs",
        json={
            "gun_name": "ak12",
            "pull_down_value": 85.0,
            "horizontal_value": -5.0,
            "horizontal_delay_ms": 10,
            "horizontal_duration_ms": 20,
        },
    )
    assert r.status_code == 200
    assert r.json() == {"message": "Config saved successfully."}
    assert env.client.get("/configs").json()["ak12"] == {
        "pull_down": 85.0,
        "horizontal": -5.0,
        "horizontal_delay_ms": 10,
        "horizontal_duration_ms": 20,
    }

    # Overwrite existing gun.
    env.client.post(
        "/configs",
        json={"gun_name": "ak12", "pull_down_value": 1.0},
    )
    saved = env.client.get("/configs").json()["ak12"]
    assert saved == {
        "pull_down": 1.0,
        "horizontal": 0.0,
        "horizontal_delay_ms": 500,
        "horizontal_duration_ms": 2000,
    }

    assert env.client.delete("/configs/ak12").json() == {
        "message": "Config deleted successfully."
    }
    assert env.client.delete("/configs/ak12").status_code == 404


def test_gun_validation(env):
    base = {"gun_name": "m4", "pull_down_value": 10.0}
    assert env.client.post("/configs", json={**base, "gun_name": "bad!name"}).status_code == 422
    assert env.client.post("/configs", json={**base, "gun_name": ""}).status_code == 422
    assert env.client.post("/configs", json={**base, "pull_down_value": 301}).status_code == 422
    assert env.client.post("/configs", json={**base, "pull_down_value": -1}).status_code == 422
    assert env.client.post("/configs", json={**base, "horizontal_value": 301}).status_code == 422
    assert env.client.post("/configs", json={**base, "horizontal_delay_ms": 5001}).status_code == 422
    assert env.client.post("/configs", json={**base, "horizontal_duration_ms": 10001}).status_code == 422


# ---------------------------------------------------------------------------
# Websocket
# ---------------------------------------------------------------------------


def test_websocket_updates_state_and_persists(env):
    with env.client.websocket_connect("/ws") as ws:
        ws.send_text(
            json.dumps(
                {
                    "pull_down": 123.5,
                    "horizontal": -12.5,
                    "horizontal_delay_ms": 250,
                    "horizontal_duration_ms": 1500,
                    "rapid_fire_enabled": True,
                    "rapid_fire_delay_ms": 75,
                    "rapid_fire_random_enabled": True,
                    "rapid_fire_random_min": 25,
                    "rapid_fire_random_max": 125,
                    "rapid_fire_toggle_button": "M4",
                    "require_rmb": True,
                }
            )
        )
        assert wait_until(lambda: env.state.get_active_value() == 123.5)
        assert env.state.get_horizontal_value() == -12.5
        assert env.state.get_horizontal_delay() == 250
        assert env.state.get_horizontal_duration() == 1500
        assert env.state.get_rapid_fire_enabled() is True
        assert env.state.get_rapid_fire_delay_ms() == 75
        assert env.state.get_rapid_fire_random_enabled() is True
        assert env.state.get_rapid_fire_random_min() == 25
        assert env.state.get_rapid_fire_random_max() == 125
        assert env.state.get_rapid_fire_toggle_button() == "M4"
        assert env.state.get_require_rmb() is True

        # Clamping through the websocket.
        ws.send_text(json.dumps({"rapid_fire_delay_ms": 99999, "pull_down": 999}))
        assert wait_until(lambda: env.state.get_rapid_fire_delay_ms() == 5000)
        assert env.state.get_active_value() == 300.0

        # Malformed and partially invalid messages must not break the loop.
        ws.send_text("not json")
        ws.send_text(json.dumps({"pull_down": "abc", "horizontal": 42}))
        assert wait_until(lambda: env.state.get_horizontal_value() == 42.0)

    env.persister.flush()
    saved = Settings.model_validate(env.store.load_settings())
    assert saved.rapid_fire_delay_ms == 5000
    assert saved.rapid_fire_toggle_button == "M4"
    assert saved.require_rmb is True


# ---------------------------------------------------------------------------
# Static frontend
# ---------------------------------------------------------------------------


def test_index_and_static_assets(env):
    r = env.client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "/static/app.js" in r.text
    assert "/static/style.css" in r.text
    assert 'name="referrer" content="no-referrer"' in r.text
    assert 'id="toggle-btn"' in r.text
    assert 'id="tab-sensitivity"' in r.text
    assert 'id="app-version"' in r.text
    assert "v2.0.0" in r.text

    assert env.client.get("/static/app.js").status_code == 200
    assert env.client.get("/static/style.css").status_code == 200


# ---------------------------------------------------------------------------
# Token auth
# ---------------------------------------------------------------------------


def test_token_auth(tmp_path):
    env = Env(tmp_path, token="s3cret")
    c = env.client

    # The HTML shell is public so the browser can bootstrap auth from #token=...
    assert c.get("/").status_code == 200

    assert c.get("/status").status_code == 401
    assert c.get("/status?token=wrong").status_code == 401
    assert c.get("/status?token=s3cret").status_code == 200
    assert c.get("/status", headers={"X-Auth-Token": "s3cret"}).status_code == 200
    # Standard Bearer auth (scheme is case-insensitive).
    assert c.get("/status", headers={"Authorization": "Bearer s3cret"}).status_code == 200
    assert c.get("/status", headers={"Authorization": "bearer s3cret"}).status_code == 200
    assert c.get("/status", headers={"Authorization": "Basic s3cret"}).status_code == 401

    # /auth validates the token and sets an HttpOnly SameSite=Strict cookie.
    assert c.post("/auth", headers={"Authorization": "Bearer wrong"}).status_code == 401
    r = c.post("/auth", headers={"Authorization": "Bearer s3cret"})
    assert r.status_code == 204
    set_cookie = r.headers["set-cookie"]
    assert "truly_token=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=strict" in set_cookie
    assert "s3cret" not in r.text
    assert c.get("/status").status_code == 200  # via cookie jar

    # Static assets are not secret and stay accessible without a token.
    assert c.get("/static/app.js").status_code == 200

    with c.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"pull_down": 78}))
        assert wait_until(lambda: env.state.get_active_value() == 78.0)

    c.cookies.clear()

    with c.websocket_connect("/ws?token=s3cret") as ws:
        ws.send_text(json.dumps({"pull_down": 77}))
        assert wait_until(lambda: env.state.get_active_value() == 77.0)

    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/ws") as ws:
            pass

    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/ws?token=wrong") as ws:
            pass


def test_token_cookie_roundtrips_special_characters(tmp_path):
    token = "p@ss w/rd&?=#"
    env = Env(tmp_path, token=token)
    c = env.client
    r = c.post("/auth", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 204
    assert c.get("/status").status_code == 200
    assert c.get("/status", headers={"Authorization": f"Bearer {token}"}).status_code == 200


# ---------------------------------------------------------------------------
# Lifespan: debounced settings are flushed on shutdown
# ---------------------------------------------------------------------------


def test_lifespan_starts_engine_and_flushes_settings_on_shutdown(tmp_path):
    env = Env(tmp_path)
    with TestClient(env.app) as client:
        r = client.post("/toggle-button", json={"button": "M4"})
        assert r.status_code == 200
        assert env.engine.is_running()

    assert not env.engine.is_running()
    assert env.store.load_settings()["toggle_button"] == "M4"


def test_state_restored_from_settings_after_restart(tmp_path):
    env = Env(tmp_path)
    env.client.post("/toggle-button", json={"button": ""})
    env.persister.flush()

    # Simulate a restart: fresh store/state from the same directory.
    store = ConfigStore(env.config_dir)
    state = AppState.from_store(store)
    assert state.get_toggle_button() == ""
