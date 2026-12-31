"""Real-browser end-to-end tests using Playwright.

Uses a temporary copy of the shipped configs and the fake hardware controller.
The browser is a locally installed Edge/Chrome (channel) when available,
falling back to Playwright's bundled Chromium (`playwright install chromium`).
"""
import json
import shutil
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

import truly  # noqa: E402
from config_store import ConfigStore  # noqa: E402
from state import AppState  # noqa: E402
from tests.fakes import FakeController  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


def wait_ui(page, predicate, timeout=5.0):
    """Like wait_until, but pumps Playwright events (e.g. dialogs) while waiting."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        page.wait_for_timeout(25)
    return predicate()


class LiveServer:
    def __init__(self, tmp_path, token=None):
        self.config_dir = tmp_path / "configs"
        self.config_dir.mkdir()
        for name in ("r6.json", "rust.json"):
            shutil.copy(ROOT / "configs" / name, self.config_dir / name)
        self.fake = FakeController()
        self.token = token
        self.app = truly.build_app(
            config_dir=str(self.config_dir), controller=self.fake, token=token
        )
        self.state = self.app.state.app_state
        self.store = self.app.state.store
        self.engine = self.app.state.engine
        self.port = _free_port()
        self.server = uvicorn.Server(
            uvicorn.Config(
                self.app, host="127.0.0.1", port=self.port, log_level="warning"
            )
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        self.thread.start()
        wait_url = self.url + "/static/app.js"
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            try:
                if httpx.get(wait_url, timeout=0.25).status_code == 200:
                    return self
            except Exception:
                time.sleep(0.05)
        raise RuntimeError("Live server did not start in time")

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=8.0)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        instance = None
        for channel in ("msedge", "chrome"):
            try:
                instance = p.chromium.launch(channel=channel, headless=True)
                break
            except Exception:
                continue
        if instance is None:
            try:
                instance = p.chromium.launch(headless=True)
            except Exception:
                pytest.skip(
                    "No Playwright browser available; run 'playwright install chromium'"
                )
        yield instance
        instance.close()


@pytest.fixture
def server(tmp_path):
    srv = LiveServer(tmp_path).start()
    try:
        yield srv
    finally:
        srv.stop()


def new_page(browser, viewport=None):
    context = browser.new_context(
        viewport=viewport or {"width": 1280, "height": 900}
    )
    page = context.new_page()
    page.set_default_timeout(5000)
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    return context, page, dialogs


def fill_and_commit(page, selector, value):
    locator = page.locator(selector)
    locator.fill(str(value))
    locator.press("Tab")


def test_full_desktop_ui_flow(browser, server):
    context, page, dialogs = new_page(browser)
    try:
        page.goto(server.url, wait_until="load")
        expect(page.locator("#toggle-btn")).to_have_text("OFF")
        expect(page.locator("#device-status")).to_have_text("MAKCU: connected")
        expect(page.locator("#app-version")).to_have_text("v2.0.0")

        # --- Tabs / navigation -------------------------------------------
        expect(page.locator("#tab-recoil")).to_be_visible()
        page.locator('.tab[data-tab="rapidfire"]').click()
        expect(page.locator("#tab-rapidfire")).to_be_visible()
        expect(page.locator("#tab-recoil")).to_be_hidden()
        page.locator('.tab[data-tab="sensitivity"]').click()
        expect(page.locator("#tab-sensitivity")).to_be_visible()
        # Wait for the sensitivity form to be loaded from the API.
        expect(page.locator("#sens-optic option")).not_to_have_count(0)
        expect(page.locator("#sens-dpi")).to_have_value("800")
        page.locator('.tab[data-tab="humanization"]').click()
        expect(page.locator("#tab-humanization")).to_be_visible()
        expect(page.locator("#hum-toggle")).to_have_text("OFF")
        page.locator('.tab[data-tab="settings"]').click()
        expect(page.locator("#tab-settings")).to_be_visible()

        # --- Recoil controls ---------------------------------------------
        page.locator('.tab[data-tab="recoil"]').click()
        fill_and_commit(page, "#slider-value", 84.5)
        assert wait_until(lambda: server.state.get_active_value() == 84.5)
        # The range input snaps to whole numbers while the number box keeps precision.
        expect(page.locator("#recoil-slider")).to_have_value("85")
        expect(page.locator("#slider-value")).to_have_value("84.5")

        page.locator("#horizontal-slider").fill("-12")
        assert wait_until(lambda: server.state.get_horizontal_value() == -12.0)
        expect(page.locator("#horizontal-value")).to_have_value("-12")

        fill_and_commit(page, "#delay-value", 250)
        assert wait_until(lambda: server.state.get_horizontal_delay() == 250)
        fill_and_commit(page, "#duration-value", 1500)
        assert wait_until(lambda: server.state.get_horizontal_duration() == 1500)

        page.locator("#require-rmb").check()
        assert wait_until(lambda: server.state.get_require_rmb() is True)

        page.locator("#toggle-button-select").select_option("M4")
        assert wait_until(lambda: server.state.get_toggle_button() == "M4")
        expect(page.locator("#toggle-btn")).to_have_text("OFF")

        page.locator("#toggle-btn").click()
        assert wait_until(lambda: server.state.get_enabled() is True)
        expect(page.locator("#toggle-btn")).to_have_text("ON")

        # Engine with fake controller: RMB is required, then recoil moves.
        server.fake.buttons["LMB"] = True
        time.sleep(0.08)
        assert server.fake.moves == []
        server.fake.buttons["RMB"] = True
        assert wait_until(lambda: len(server.fake.moves) > 0, timeout=2.0)
        server.fake.buttons["LMB"] = False
        server.fake.buttons["RMB"] = False
        page.locator("#toggle-btn").click()
        assert wait_until(lambda: server.state.get_enabled() is False)

        # --- Rapid fire controls -----------------------------------------
        page.locator('.tab[data-tab="rapidfire"]').click()
        expect(page.locator("#rf-toggle")).to_have_text("OFF")
        page.locator("#rf-toggle").click()
        expect(page.locator("#rf-toggle")).to_have_text("ON")
        assert wait_until(lambda: server.state.get_rapid_fire_enabled() is True)

        fill_and_commit(page, "#rf-delay-value", 120)
        assert wait_until(lambda: server.state.get_rapid_fire_delay_ms() == 120)
        page.locator("#rf-random-toggle").check()
        assert wait_until(lambda: server.state.get_rapid_fire_random_enabled() is True)
        fill_and_commit(page, "#rf-random-min-value", 30)
        assert wait_until(lambda: server.state.get_rapid_fire_random_min() == 30)
        fill_and_commit(page, "#rf-random-max-value", 90)
        assert wait_until(lambda: server.state.get_rapid_fire_random_max() == 90)
        page.locator("#rf-toggle-button-select").select_option("M4")
        assert wait_until(lambda: server.state.get_rapid_fire_toggle_button() == "M4")

        # Rapid fire arms after 2 seconds, then the fake M4 press toggles it on
        # and the fake controller receives clicks from the engine thread.
        time.sleep(2.15)
        server.fake.buttons["M4"] = True
        assert wait_until(lambda: server.engine.rapid_fire_active, timeout=2.0)
        server.fake.buttons["M4"] = False
        assert wait_until(lambda: server.fake.clicks >= 1, timeout=2.0)

        # --- Sensitivity controls ----------------------------------------
        page.locator('.tab[data-tab="sensitivity"]').click()
        expect(page.locator("#sens-result")).to_contain_text("Conversion off")
        page.locator("#sens-enabled").check()
        assert wait_until(lambda: server.state.get_sensitivity_profile().enabled)
        expect(page.locator("#sens-result")).to_contain_text("Conversion active")

        fill_and_commit(page, "#sens-dpi", 1600)
        fill_and_commit(page, "#sens-hip-h", 2)
        fill_and_commit(page, "#sens-hip-v", 2)
        assert wait_until(
            lambda: (
                (p := server.state.get_sensitivity_profile()).user.dpi == 1600
                and p.user.hip_h == 2
                and p.user.hip_v == 2
            )
        )
        profile = server.state.get_sensitivity_profile()
        assert profile.user.hip_h == 2 and profile.user.hip_v == 2
        expect(page.locator("#sens-result")).to_contain_text("×2.000")
        expect(page.locator("#sens-preview")).to_contain_text("84.5 → 169")

        # DPI helper: 3200 DPI -> 1-1, 1600 DPI -> 2-2.
        fill_and_commit(page, "#sens-dpi", 3200)
        page.locator("#sens-dpi-help").click()
        expect(page.locator("#sens-dpi-hint")).to_contain_text("3200 DPI")
        expect(page.locator("#sens-hip-h")).to_have_value("1")
        expect(page.locator("#sens-hip-v")).to_have_value("1")
        fill_and_commit(page, "#sens-dpi", 1600)
        page.locator("#sens-dpi-help").click()
        expect(page.locator("#sens-hip-h")).to_have_value("2")
        expect(page.locator("#sens-hip-v")).to_have_value("2")
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().user.hip_h == 2
            and server.state.get_sensitivity_profile().user.dpi == 1600
        )

        # ADS mode switching + per-scope values.
        page.locator("#sens-ads-mode").select_option("standard")
        expect(page.locator("#sens-ads-standard-wrap")).to_be_visible()
        expect(page.locator("#sens-ads-advanced-wrap")).to_be_hidden()
        fill_and_commit(page, "#sens-ads-standard", 60)
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().user.ads_mode == "standard"
        )
        assert server.state.get_sensitivity_profile().user.ads_standard == 60
        page.locator("#sens-ads-mode").select_option("advanced")
        expect(page.locator("#sens-ads-advanced-wrap")).to_be_visible()

        # Issue #2 example: 6-6, holo 39, ACOG 67.
        fill_and_commit(page, "#sens-hip-h", 6)
        fill_and_commit(page, "#sens-hip-v", 6)
        fill_and_commit(page, '#sens-ads-advanced-wrap .sens-ads-input[data-zoom="1.0x"]', 39)
        fill_and_commit(page, '#sens-ads-advanced-wrap .sens-ads-input[data-zoom="2.5x"]', 67)
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().user.hip_h == 6
            and server.state.get_sensitivity_profile().user.ads["1.0x"] == 39
            and server.state.get_sensitivity_profile().user.ads["2.5x"] == 67
        )
        expect(page.locator("#sens-result")).to_contain_text("×1.026")

        # Invalid input is rejected by client-side validation (no save).
        fill_and_commit(page, "#sens-fov", 100)
        expect(page.locator("#sens-result")).to_contain_text("valid value")
        assert server.state.get_sensitivity_profile().user.fov == 90.0
        fill_and_commit(page, "#sens-fov", 90)
        expect(page.locator("#sens-result")).to_contain_text("Conversion active")

        # --- Advanced settings section -----------------------------------
        details = page.locator("details.advanced-section")
        details.locator("summary").click()
        expect(details).to_have_attribute("open", "")
        expect(page.locator("#sens-base-fov")).to_have_value("90")
        expect(page.locator("#sens-base-dpi")).to_have_value("800")
        expect(page.locator("#sens-base-ads-1x")).to_have_value("60")
        expect(page.locator("#sens-base-ads-25x")).to_have_value("67")
        assert page.locator("#sens-base-aspect").evaluate(
            "el => parseFloat(el.value)"
        ) == pytest.approx(4 / 3)

        fill_and_commit(page, '#sens-other-ads .sens-ads-input[data-zoom="3.5x"]', 80)
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().user.ads["3.5x"] == 80
        )
        fill_and_commit(page, "#sens-trim", 1.1)
        assert wait_until(lambda: server.state.get_sensitivity_profile().trim == 1.1)
        expect(page.locator("#sens-result")).to_contain_text("×1.128")
        fill_and_commit(page, "#sens-trim", 1.0)
        assert wait_until(lambda: server.state.get_sensitivity_profile().trim == 1.0)

        # Baseline settings are editable and persisted.
        fill_and_commit(page, "#sens-base-fov", 84)
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().baseline.fov == 84
        )
        fill_and_commit(page, "#sens-base-fov", 90)
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().baseline.fov == 90
        )

        # Per-gun baseline scope overrides.
        gun_select = page.locator('.gun-zoom-select[data-gun="mp5"]')
        gun_select.select_option("2.5x")
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().gun_zooms.get("mp5") == "2.5x"
        )
        gun_select.select_option("")
        assert wait_until(lambda: "mp5" not in server.state.get_sensitivity_profile().gun_zooms)

        # --- Settings tab: gun selection drives Auto scope ----------------
        page.locator('.tab[data-tab="settings"]').click()
        expect(page.locator("#configs-dropdown option")).not_to_have_count(0)
        page.locator("#configs-dropdown").select_option("mp5")
        assert wait_until(lambda: server.state.get_current_gun() == "mp5")
        info = server.state.get_sensitivity_info()
        assert info["baseline_zoom"] == "1.0x" and info["user_zoom"] == "1.0x"
        expect(page.locator("#sens-result")).to_contain_text("mp5")
        expect(page.locator("#sens-result")).to_contain_text("Holo")

        page.locator("#configs-dropdown").select_option("f2")
        assert wait_until(lambda: server.state.get_current_gun() == "f2")
        info = server.state.get_sensitivity_info()
        assert info["baseline_zoom"] == "2.5x" and info["user_zoom"] == "2.5x"
        assert info["scale_y"] == pytest.approx(4 / 6, rel=1e-6)
        expect(page.locator("#sens-result")).to_contain_text("×0.667")
        expect(page.locator("#sens-result")).to_contain_text("ACOG")

        # Explicit optic override (user uses Holo on an ACOG-baseline gun).
        page.locator('.tab[data-tab="sensitivity"]').click()
        page.locator("#sens-optic").select_option("1.0x")
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().user.zoom == "1.0x"
        )
        info = server.state.get_sensitivity_info()
        assert info["baseline_zoom"] == "2.5x" and info["user_zoom"] == "1.0x"
        expect(page.locator("#sens-result")).to_contain_text("vs baseline")
        page.locator("#sens-optic").select_option("auto")
        assert wait_until(
            lambda: server.state.get_sensitivity_profile().user.zoom == "auto"
        )

        # Search filter in gun config dropdown.
        page.locator('.tab[data-tab="settings"]').click()
        page.locator("#config-search").fill("f2")
        expect(page.locator("#configs-dropdown option")).to_have_count(2)  # placeholder + f2
        page.locator("#config-search").fill("")

        # --- Config file CRUD + error handling ----------------------------
        expect(page.locator("#config-files-dropdown option")).to_have_count(2)
        page.locator("#new-config-name").fill("my test cfg")
        page.locator("#create-config-btn").click()
        assert wait_until(lambda: (server.config_dir / "my test cfg.json").exists())
        assert wait_ui(page, lambda: any("created" in m for m in dialogs))
        expect(
            page.locator('#config-files-dropdown option[value="my test cfg.json"]')
        ).to_have_count(1)

        # Duplicate create -> readable server error via alert.
        dialogs.clear()
        page.locator("#new-config-name").fill("my test cfg")
        page.locator("#create-config-btn").click()
        assert wait_ui(page, lambda: any("already exists" in m for m in dialogs))

        # Invalid filename -> readable server error via alert.
        dialogs.clear()
        page.locator("#new-config-name").fill("../evil")
        page.locator("#create-config-btn").click()
        assert wait_ui(page, lambda: any("Invalid config filename" in m for m in dialogs))
        assert not (server.config_dir.parent / "evil.json").exists()

        # Switching to the new file, then deleting it resets to r6.json.
        page.locator("#config-files-dropdown").select_option("my test cfg.json")
        assert wait_until(
            lambda: server.state.get_current_config_file() == "my test cfg.json"
        )
        page.locator("#delete-config-btn").click()
        assert wait_until(lambda: not (server.config_dir / "my test cfg.json").exists())
        assert wait_until(
            lambda: server.state.get_current_config_file() == "r6.json"
        )
        expect(
            page.locator('#config-files-dropdown option[value="my test cfg.json"]')
        ).to_have_count(0)

        # Legacy numeric gun format still loads (backward compatibility).
        configs = server.store.read_configs("r6.json")
        configs["legacygun"] = 42
        server.store.write_configs("r6.json", configs)
        # Switch away and back to refresh the gun list.
        page.locator("#config-files-dropdown").select_option("rust.json")
        wait_until(lambda: server.state.get_current_config_file() == "rust.json")
        page.locator("#config-files-dropdown").select_option("r6.json")
        wait_until(lambda: server.state.get_current_config_file() == "r6.json")
        expect(page.locator("#configs-dropdown option")).not_to_have_count(0)
        page.locator("#configs-dropdown").select_option("legacygun")
        expect(page.locator("#slider-value")).to_have_value("42")
        expect(page.locator("#horizontal-value")).to_have_value("0")

        # --- Rust config unaffected + gun CRUD ----------------------------
        page.locator("#config-files-dropdown").select_option("rust.json")
        assert wait_until(
            lambda: server.state.get_current_config_file() == "rust.json"
        )
        expect(page.locator("#sens-enabled")).not_to_be_checked()
        page.locator('.tab[data-tab="sensitivity"]').click()
        expect(page.locator("#sens-result")).to_contain_text("Conversion off")

        page.locator('.tab[data-tab="settings"]').click()
        expect(page.locator('#configs-dropdown option[value="HMLMG"]')).to_have_count(1)
        page.locator("#configs-dropdown").select_option("HMLMG")
        expect(page.locator("#slider-value")).to_have_value("50")
        expect(page.locator("#horizontal-value")).to_have_value("20")
        assert wait_until(lambda: server.state.get_current_gun() == "HMLMG")
        assert server.state.get_recoil_scale() == (1.0, 1.0)

        page.locator("#gun-name").fill("e2e gun")
        page.locator("#save-btn").click()
        assert wait_until(lambda: "e2e gun" in server.store.read_configs("rust.json"))
        expect(page.locator('#configs-dropdown option[value="e2e gun"]')).to_have_count(1)
        page.locator("#configs-dropdown").select_option("e2e gun")
        page.locator("#delete-btn").click()
        assert wait_until(lambda: "e2e gun" not in server.store.read_configs("rust.json"))
        expect(page.locator('#configs-dropdown option[value="e2e gun"]')).to_have_count(0)

        # Switch back: R6 profile is remembered.
        page.locator("#config-files-dropdown").select_option("r6.json")
        assert wait_until(
            lambda: server.state.get_current_config_file() == "r6.json"
        )
        expect(page.locator("#sens-enabled")).to_be_checked()
        expect(page.locator("#sens-hip-h")).to_have_value("6")
        expect(page.locator("#sens-dpi")).to_have_value("1600")

        # --- Persistence to settings.json & reload ------------------------
        settings_path = server.config_dir / "settings.json"

        def settings_saved():
            try:
                data = json.loads(settings_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return False
            profile = data.get("sensitivity", {}).get("r6.json", {})
            return (
                data.get("toggle_button") == "M4"
                and data.get("rapid_fire_enabled") is True
                and data.get("rapid_fire_delay_ms") == 120
                and data.get("require_rmb") is True
                and data.get("current_config_file") == "r6.json"
                and profile.get("enabled") is True
                and profile.get("user", {}).get("dpi") == 1600
                and profile.get("user", {}).get("hip_h") == 6
            )

        assert wait_until(settings_saved, timeout=5.0), (
            settings_path.read_text(encoding="utf-8")
            if settings_path.exists()
            else "settings.json not written"
        )
        saved = json.loads(settings_path.read_text(encoding="utf-8"))
        assert saved["rapid_fire_toggle_button"] == "M4"
        restored = AppState.from_store(ConfigStore(str(server.config_dir)))
        assert restored.get_toggle_button() == "M4"
        profile = restored.get_sensitivity_profile()
        assert profile.enabled is True
        assert profile.user.hip_h == 6 and profile.user.ads["1.0x"] == 39
        assert profile.user.ads["3.5x"] == 80

        # The fake M4 press also toggled the master switch (M4 is the chosen
        # master toggle button); turn it back off before checking reload state.
        if server.state.get_enabled():
            page.locator("#toggle-btn").click()
            assert wait_until(lambda: server.state.get_enabled() is False)

        # Reload the page and confirm persisted UI values are restored.
        page.reload(wait_until="load")
        expect(page.locator("#toggle-btn")).to_have_text("OFF")
        expect(page.locator("#toggle-button-select")).to_have_value("M4")
        expect(page.locator("#require-rmb")).to_be_checked()
        expect(page.locator("#rf-toggle")).to_have_text("ON")
        expect(page.locator("#rf-delay-value")).to_have_value("120")
        page.locator('.tab[data-tab="sensitivity"]').click()
        expect(page.locator("#sens-enabled")).to_be_checked()
        expect(page.locator("#sens-dpi")).to_have_value("1600")
        expect(page.locator("#sens-hip-h")).to_have_value("6")
        expect(page.locator("#sens-optic")).to_have_value("auto")
        expect(page.locator("#sens-result")).to_contain_text("Conversion active")
    finally:
        context.close()


def test_mobile_responsiveness(browser, server):
    for width, height in ((390, 844), (375, 812), (320, 640)):
        context, page, _ = new_page(browser, {"width": width, "height": height})
        try:
            page.goto(server.url, wait_until="load")
            expect(page.locator("#toggle-btn")).to_have_text("OFF")

            def assert_no_horizontal_overflow(label):
                metrics = page.evaluate(
                    """() => ({
                        scroll: document.documentElement.scrollWidth,
                        inner: window.innerWidth,
                        bodyScroll: document.body.scrollWidth,
                    })"""
                )
                assert metrics["scroll"] <= metrics["inner"] + 1, (
                    f"{label} overflows at {width}px: {metrics}"
                )
                assert metrics["bodyScroll"] <= metrics["inner"] + 1, (
                    f"{label} body overflows at {width}px: {metrics}"
                )

            # All five tabs fit inside the viewport and don't overlap.
            tabs = page.locator(".tab")
            assert tabs.count() == 5
            boxes = [tabs.nth(i).bounding_box() for i in range(5)]
            for box in boxes:
                assert box is not None
                assert box["x"] >= -1 and box["x"] + box["width"] <= width + 1
            for left, right in zip(boxes, boxes[1:]):
                assert left["x"] + left["width"] <= right["x"] + 1

            assert_no_horizontal_overflow("recoil")
            page.locator('.tab[data-tab="rapidfire"]').click()
            assert_no_horizontal_overflow("rapidfire")
            page.locator('.tab[data-tab="sensitivity"]').click()
            expect(page.locator("#sens-dpi")).to_be_visible()
            assert_no_horizontal_overflow("sensitivity")
            # Advanced details open on mobile and remain usable.
            page.locator("details.advanced-section summary").click()
            expect(page.locator("#sens-base-fov")).to_be_visible()
            assert_no_horizontal_overflow("sensitivity advanced")
            page.locator('.tab[data-tab="humanization"]').click()
            expect(page.locator("#hum-toggle")).to_be_visible()
            assert_no_horizontal_overflow("humanization")
            page.locator("#hum-mode-advanced").click()
            expect(page.locator("#hum-vertical-value")).to_be_visible()
            assert_no_horizontal_overflow("humanization advanced")
            page.locator('.tab[data-tab="settings"]').click()
            assert_no_horizontal_overflow("settings")

            # A core control remains tappable on the narrow viewport.
            page.locator('.tab[data-tab="sensitivity"]').click()
            page.locator("#sens-enabled").check()
            assert wait_until(lambda: server.state.get_sensitivity_profile().enabled)
            page.locator("#sens-enabled").uncheck()
            assert wait_until(lambda: not server.state.get_sensitivity_profile().enabled)
        finally:
            context.close()


def test_humanization_ui_flow(browser, server):
    context, page, _ = new_page(browser)
    try:
        page.goto(server.url, wait_until="load")
        expect(page.locator("#toggle-btn")).to_have_text("OFF")
        page.locator('.tab[data-tab="humanization"]').click()
        expect(page.locator("#tab-humanization")).to_be_visible()

        # Defaults: disabled, simple mode, safe default values.
        expect(page.locator("#hum-toggle")).to_have_text("OFF")
        expect(page.locator("#hum-status")).to_contain_text("Humanization is off")
        expect(page.locator("#hum-simple-panel")).to_be_visible()
        expect(page.locator("#hum-advanced-panel")).to_be_hidden()
        expect(page.locator("#hum-movement-value")).to_have_value("8")
        expect(page.locator("#hum-timing-value")).to_have_value("10")
        expect(page.locator("#hum-seed")).to_have_value("1337")

        # Master toggle enables Humanization and shows a live summary.
        page.locator("#hum-toggle").click()
        expect(page.locator("#hum-toggle")).to_have_text("ON")
        assert wait_until(lambda: server.state.get_humanization_settings().enabled)
        expect(page.locator("#hum-status")).to_contain_text("Humanization active")

        # Simple mode: movement slider controls both axes together.
        fill_and_commit(page, "#hum-movement-value", 12.5)
        assert wait_until(
            lambda: (
                (p := server.state.get_humanization_settings()).vertical_jitter_pct == 12.5
                and p.horizontal_jitter_pct == 12.5
            )
        )
        fill_and_commit(page, "#hum-timing-value", 15)
        assert wait_until(
            lambda: server.state.get_humanization_settings().timing_jitter_pct == 15.0
        )
        expect(page.locator("#hum-status")).to_contain_text("±12.5% vertical")
        expect(page.locator("#hum-status")).to_contain_text("±15%")

        # Invalid/extreme values are rejected client-side until fixed.
        fill_and_commit(page, "#hum-timing-value", 99)
        expect(page.locator("#hum-message")).to_contain_text("valid value")
        assert server.state.get_humanization_settings().timing_jitter_pct == 15.0
        fill_and_commit(page, "#hum-timing-value", 16)
        expect(page.locator("#hum-message")).to_have_text("")
        assert wait_until(
            lambda: server.state.get_humanization_settings().timing_jitter_pct == 16.0
        )

        # Advanced mode reveals separate axes and variation interval.
        page.locator("#hum-mode-advanced").click()
        expect(page.locator("#hum-advanced-panel")).to_be_visible()
        expect(page.locator("#hum-simple-panel")).to_be_hidden()
        expect(page.locator("#hum-vertical-value")).to_have_value("12.5")
        expect(page.locator("#hum-horizontal-value")).to_have_value("12.5")
        assert wait_until(
            lambda: server.state.get_humanization_settings().mode == "advanced"
        )
        fill_and_commit(page, "#hum-vertical-value", 20)
        fill_and_commit(page, "#hum-horizontal-value", 10)
        fill_and_commit(page, "#hum-interval-value", 250)
        assert wait_until(
            lambda: (
                (p := server.state.get_humanization_settings()).vertical_jitter_pct == 20.0
                and p.horizontal_jitter_pct == 10.0
                and p.variation_interval_ms == 250
            )
        )
        expect(page.locator("#hum-status")).to_contain_text("250 ms")

        # Seed is editable and New Seed picks a different reproducible seed.
        fill_and_commit(page, "#hum-seed", 424242)
        assert wait_until(lambda: server.state.get_humanization_settings().seed == 424242)
        page.locator("#hum-new-seed").click()
        assert wait_until(lambda: server.state.get_humanization_settings().seed != 424242)
        expect(page.locator("#hum-seed")).not_to_have_value("424242")

        # Reset to Defaults restores defaults and disables Humanization.
        page.locator("#hum-reset").click()
        assert wait_until(
            lambda: (
                (p := server.state.get_humanization_settings()).enabled is False
                and p.mode == "simple"
                and p.vertical_jitter_pct == 8.0
                and p.horizontal_jitter_pct == 8.0
                and p.timing_jitter_pct == 10.0
                and p.variation_interval_ms == 100
                and p.seed == 1337
            )
        )
        expect(page.locator("#hum-toggle")).to_have_text("OFF")
        expect(page.locator("#hum-simple-panel")).to_be_visible()
        expect(page.locator("#hum-advanced-panel")).to_be_hidden()
        expect(page.locator("#hum-movement-value")).to_have_value("8")
        expect(page.locator("#hum-seed")).to_have_value("1337")
        expect(page.locator("#hum-status")).to_contain_text("Humanization is off")

        # Persistence across reload (settings.json).
        page.locator("#hum-toggle").click()
        fill_and_commit(page, "#hum-movement-value", 12.5)
        fill_and_commit(page, "#hum-timing-value", 15)
        fill_and_commit(page, "#hum-seed", 777)
        assert wait_until(
            lambda: (
                (p := server.state.get_humanization_settings()).enabled is True
                and p.vertical_jitter_pct == 12.5
                and p.horizontal_jitter_pct == 12.5
                and p.timing_jitter_pct == 15.0
                and p.seed == 777
            )
        )
        settings_path = server.config_dir / "settings.json"

        def humanization_saved():
            try:
                data = json.loads(settings_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return False
            h = data.get("humanization", {})
            return (
                h.get("enabled") is True
                and h.get("vertical_jitter_pct") == 12.5
                and h.get("horizontal_jitter_pct") == 12.5
                and h.get("timing_jitter_pct") == 15.0
                and h.get("seed") == 777
            )

        assert wait_until(humanization_saved, timeout=5.0), "humanization settings not saved"
        page.reload(wait_until="load")
        page.locator('.tab[data-tab="humanization"]').click()
        expect(page.locator("#hum-toggle")).to_have_text("ON")
        expect(page.locator("#hum-simple-panel")).to_be_visible()
        expect(page.locator("#hum-movement-value")).to_have_value("12.5")
        expect(page.locator("#hum-timing-value")).to_have_value("15")
        expect(page.locator("#hum-seed")).to_have_value("777")
        expect(page.locator("#hum-status")).to_contain_text("Humanization active")
    finally:
        context.close()


def test_token_auth_in_browser(browser, tmp_path):
    srv = LiveServer(tmp_path, token="s3cret").start()
    context, page, _ = new_page(browser)
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    try:
        # The shell is public; without a token the API returns 401 and the UI says so.
        response = page.goto(srv.url, wait_until="load")
        assert response.status == 200
        expect(page.locator("#toggle-btn")).to_have_text("TOKEN REQUIRED")

        # Fragment token: not sent in the initial request, exchanged for an HttpOnly cookie,
        # then stripped from the address bar/history.
        page.goto(srv.url + "/#token=s3cret", wait_until="load")
        expect(page.locator("#toggle-btn")).to_have_text("OFF")
        expect(page).to_have_url(srv.url + "/")
        expect(page.locator("#device-status")).to_have_text("MAKCU: connected")
        expect(page.locator("#config-files-dropdown option")).to_have_count(2)
        # CSS loaded.
        assert page.evaluate("() => document.styleSheets.length") >= 1
        # Tokens never appear in any browser request URL.
        assert all("s3cret" not in url for url in requests)
        cookies = {c["name"]: c for c in context.cookies(srv.url)}
        assert "truly_token" in cookies
        assert cookies["truly_token"]["httpOnly"] is True
        assert cookies["truly_token"]["sameSite"] == "Strict"

        # REST calls authenticate via the cookie.
        page.locator("#toggle-button-select").select_option("M4")
        assert wait_until(lambda: srv.state.get_toggle_button() == "M4")

        # WebSocket calls authenticate via the cookie.
        page.locator('.tab[data-tab="recoil"]').click()
        fill_and_commit(page, "#slider-value", 55)
        assert wait_until(lambda: srv.state.get_active_value() == 55.0)

        # Sensitivity API calls authenticate via the cookie.
        page.locator('.tab[data-tab="sensitivity"]').click()
        page.locator("#sens-enabled").check()
        assert wait_until(lambda: srv.state.get_sensitivity_profile().enabled)
        expect(page.locator("#sens-result")).to_contain_text("Conversion active")

        # Reload keeps working via the session cookie and never re-adds the token.
        page.reload(wait_until="load")
        expect(page.locator("#toggle-btn")).to_have_text("OFF")
        expect(page.locator("#toggle-button-select")).to_have_value("M4")
        expect(page).to_have_url(srv.url + "/")
        assert all("s3cret" not in url for url in requests)
    finally:
        context.close()
        srv.stop()
