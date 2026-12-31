import json

import pytest
from fastapi.testclient import TestClient

from app import create_app
from config_store import ConfigStore
from control_loop import ControlEngine
from sensitivity import SensitivityProfile, SensitivityUser
from state import AppState
from tests.fakes import FakeController


class SensEnv:
    def __init__(self, tmp_path):
        self.store = ConfigStore(str(tmp_path / "configs"))
        self.store.write_configs(
            "r6.json",
            {
                "f2": {"pull_down": 130.0, "horizontal": -7.0,
                       "horizontal_delay_ms": 0, "horizontal_duration_ms": 0},
                "mp5": {"pull_down": 35.0, "horizontal": -2.0,
                        "horizontal_delay_ms": 0, "horizontal_duration_ms": 0},
            },
        )
        self.store.write_configs(
            "rust.json",
            {"ak": {"pull_down": 50.0, "horizontal": 0.0,
                    "horizontal_delay_ms": 0, "horizontal_duration_ms": 0}},
        )
        self.state = AppState.from_store(self.store)
        self.fake = FakeController()
        self.engine = ControlEngine(self.state, self.fake)
        self.app = create_app(self.state, self.store, self.engine, self.fake)
        self.client = TestClient(self.app)
        self.persister = self.app.state.persister


@pytest.fixture
def env(tmp_path):
    return SensEnv(tmp_path)


def make_profile(**user_overrides):
    return SensitivityProfile(
        enabled=True, user=SensitivityUser(**user_overrides)
    ).model_dump()


def test_get_sensitivity_defaults(env):
    data = env.client.get("/sensitivity").json()
    assert data["profile"]["enabled"] is False
    assert data["profile"]["baseline"]["ads"] == {"1.0x": 60.0, "2.5x": 67.0}
    assert data["profile"]["baseline"]["fov"] == 90.0
    assert data["profile"]["baseline"]["aspect"] == pytest.approx(4 / 3)
    ids = [z["id"] for z in data["meta"]["zoom_levels"]]
    assert "1.0x" in ids and "2.5x" in ids
    assert data["info"]["enabled"] is False
    assert data["info"]["scale_x"] == 1.0
    assert data["info"]["scale_y"] == 1.0


def test_put_sensitivity_updates_status_and_persists(env, tmp_path):
    # 1600 DPI with 2-2 (same cm/360 as baseline 800@4) -> 2x counts needed.
    payload = make_profile(
        dpi=1600, hip_h=2, hip_v=2, ads={"1.0x": 60, "2.5x": 67}
    )
    r = env.client.put("/sensitivity", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["profile"]["enabled"] is True
    assert body["profile"]["user"]["dpi"] == 1600

    # No gun selected yet -> baseline zoom falls back to Holo (1.0x).
    info = env.client.get("/status").json()["sensitivity"]
    assert info["enabled"] is True
    assert info["baseline_zoom"] == "1.0x"
    assert info["scale_x"] == pytest.approx(2.0)
    assert info["scale_y"] == pytest.approx(2.0)

    env.persister.flush()
    # Simulate restart: persisted profile is restored.
    store2 = ConfigStore(str(tmp_path / "configs"))
    state2 = AppState.from_store(store2)
    restored = state2.get_sensitivity_profile()
    assert restored.enabled is True
    assert restored.user.dpi == 1600
    assert restored.user.hip_h == 2


def test_put_sensitivity_rejects_invalid(env):
    base = make_profile()
    bad_payloads = [
        {**base, "user": {**base["user"], "hip_h": 0}},
        {**base, "baseline": {"ads": {"1.0x": 60}}},  # missing ACOG
        {**base, "user": {**base["user"], "zoom": "8.0x"}},
        {**base, "gun_zooms": {"mp5": "3.5x"}},  # not calibrated
        {**base, "user": {**base["user"], "ads": {"1.0x": 999, "2.5x": 67}}},
    ]
    for payload in bad_payloads:
        r = env.client.put("/sensitivity", json=payload)
        assert r.status_code == 422
    assert env.state.get_sensitivity_profile().enabled is False


def test_ws_current_gun_drives_auto_scope(env):
    # 2x hipfire scale, but ACOG ADS doubled too -> ACOG gun scale 1.0.
    payload = make_profile(
        hip_h=2, hip_v=2, ads={"1.0x": 60, "2.5x": 134}
    )
    assert env.client.put("/sensitivity", json=payload).status_code == 200

    with env.client.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"current_gun": "mp5"}))
        assert _wait_until(lambda: env.state.get_current_gun() == "mp5")
        info = env.client.get("/status").json()["sensitivity"]
        assert info["baseline_zoom"] == "1.0x"
        assert info["user_zoom"] == "1.0x"
        assert info["scale_y"] == pytest.approx(2.0)

        ws.send_text(json.dumps({"current_gun": "f2"}))
        assert _wait_until(lambda: env.state.get_current_gun() == "f2")
        info = env.client.get("/status").json()["sensitivity"]
        assert info["baseline_zoom"] == "2.5x"
        assert info["user_zoom"] == "2.5x"
        assert info["scale_y"] == pytest.approx(1.0)

        # Invalid gun names are rejected and don't overwrite the current gun.
        ws.send_text(json.dumps({"current_gun": "bad!name"}))
        ws.send_text(json.dumps({"current_gun": "mp5"}))
        assert _wait_until(lambda: env.state.get_current_gun() == "mp5")


def test_explicit_user_zoom_overrides_auto(env):
    payload = make_profile(
        hip_h=4, hip_v=4, zoom="1.0x", ads={"1.0x": 60, "2.5x": 67}
    )
    env.client.put("/sensitivity", json=payload)
    with env.client.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"current_gun": "f2"}))
        assert _wait_until(lambda: env.state.get_current_gun() == "f2")
    info = env.client.get("/status").json()["sensitivity"]
    assert info["baseline_zoom"] == "2.5x"
    assert info["user_zoom"] == "1.0x"
    assert info["scale_y"] == pytest.approx(0.4478, abs=1e-3)


def test_per_gun_baseline_override(env):
    payload = {**make_profile(), "gun_zooms": {"mp5": "2.5x"}}
    assert env.client.put("/sensitivity", json=payload).status_code == 200
    info_fn = env.state.get_sensitivity_info
    assert info_fn("mp5")["baseline_zoom"] == "2.5x"
    assert info_fn("f2")["baseline_zoom"] == "2.5x"


def test_rust_config_unaffected_by_default_and_separate_profile(env):
    # Enable conversion on r6.json with scale 2.
    env.client.put(
        "/sensitivity",
        json=make_profile(
            dpi=1600, hip_h=2, hip_v=2, ads={"1.0x": 60, "2.5x": 67}
        ),
    )
    assert env.state.get_recoil_scale() == (pytest.approx(2.0), pytest.approx(2.0))

    # Switching to Rust disables scaling: Rust has its own default profile.
    r = env.client.post("/config-files/switch", json={"filename": "rust.json"})
    assert r.status_code == 200
    assert env.state.get_recoil_scale() == (1.0, 1.0)
    info = env.client.get("/sensitivity").json()
    assert info["profile"]["enabled"] is False
    assert info["info"]["enabled"] is False

    # Rust config CRUD still works normally.
    r = env.client.post(
        "/configs",
        json={"gun_name": "thompson", "pull_down_value": 22.0},
    )
    assert r.status_code == 200
    assert "thompson" in env.store.read_configs("rust.json")
    assert "thompson" not in env.store.read_configs("r6.json")

    # Back to R6: profile still enabled with scale 2.
    env.client.post("/config-files/switch", json={"filename": "r6.json"})
    assert env.state.get_recoil_scale() == (pytest.approx(2.0), pytest.approx(2.0))


def test_profile_is_per_config_file(env):
    env.client.post("/config-files", json={"filename": "r6_alt"})
    env.client.post("/config-files/switch", json={"filename": "r6_alt.json"})
    assert env.client.get("/sensitivity").json()["profile"]["enabled"] is False

    env.client.put("/sensitivity", json=make_profile(hip_h=8, hip_v=8))
    env.client.post("/config-files/switch", json={"filename": "r6.json"})
    assert env.client.get("/sensitivity").json()["profile"]["enabled"] is False
    env.client.post("/config-files/switch", json={"filename": "r6_alt.json"})
    assert env.client.get("/sensitivity").json()["profile"]["user"]["hip_h"] == 8


def test_delete_config_file_removes_profile(env, tmp_path):
    store = ConfigStore(str(tmp_path / "configs"))
    env.client.post("/config-files", json={"filename": "temp"})
    env.client.post("/config-files/switch", json={"filename": "temp.json"})
    env.client.put("/sensitivity", json=make_profile(hip_h=8, hip_v=8))
    env.persister.flush()
    assert "temp.json" in store.load_settings()["sensitivity"]

    env.client.delete("/config-files/temp.json")
    env.persister.flush()
    assert "temp.json" not in store.load_settings()["sensitivity"]
    assert env.state.get_current_config_file() == "r6.json"


def _wait_until(predicate, timeout=2.0):
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()
