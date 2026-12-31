"""FastAPI application: REST/WebSocket API plus static frontend."""
from __future__ import annotations

import json
import logging
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config_store import (
    ConfigExistsError,
    ConfigNotFoundError,
    ConfigStore,
    DefaultConfigError,
    InvalidFilenameError,
    normalize_filename,
)
from control_loop import ControlEngine, MouseController
from sensitivity import SensitivityProfile, sensitivity_meta
from state import (
    DEFAULT_CONFIG_FILE,
    GUN_NAME_PATTERN,
    HORIZONTAL_DELAY_MAX,
    HORIZONTAL_DELAY_MIN,
    HORIZONTAL_DURATION_MAX,
    HORIZONTAL_DURATION_MIN,
    HORIZONTAL_MAX,
    HORIZONTAL_MIN,
    PULL_DOWN_MAX,
    PULL_DOWN_MIN,
    AppState,
    VALID_TOGGLE_BUTTONS,
)

logger = logging.getLogger(__name__)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# ---------------------------------------------------------------------------
# Websocket message handling
# ---------------------------------------------------------------------------


def _to_bool(value) -> bool:
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("false", "0", "no", "off", ""):
            return False
        if lowered in ("true", "1", "yes", "on"):
            return True
        raise ValueError(f"Cannot convert {value!r} to bool")
    return bool(value)


WS_SETTERS = {
    "pull_down": ("set_active_value", float),
    "horizontal": ("set_horizontal_value", float),
    "horizontal_delay_ms": ("set_horizontal_delay", int),
    "horizontal_duration_ms": ("set_horizontal_duration", int),
    "rapid_fire_enabled": ("set_rapid_fire_enabled", _to_bool),
    "rapid_fire_delay_ms": ("set_rapid_fire_delay_ms", int),
    "rapid_fire_random_enabled": ("set_rapid_fire_random_enabled", _to_bool),
    "rapid_fire_random_min": ("set_rapid_fire_random_min", int),
    "rapid_fire_random_max": ("set_rapid_fire_random_max", int),
    "rapid_fire_toggle_button": ("set_rapid_fire_toggle_button", str),
    "require_rmb": ("set_require_rmb", _to_bool),
    "current_gun": ("set_current_gun", str),
}


def apply_ws_message(state: AppState, msg) -> bool:
    """Apply a websocket update message to ``state``. Returns True if any field changed."""
    if not isinstance(msg, dict):
        return False
    changed = False
    for key, (setter_name, converter) in WS_SETTERS.items():
        if key not in msg:
            continue
        try:
            value = converter(msg[key])
        except (TypeError, ValueError):
            logger.warning("Invalid value for %s: %r", key, msg[key])
            continue
        result = getattr(state, setter_name)(value)
        if result is None:
            logger.warning("Rejected value for %s: %r", key, msg[key])
        else:
            changed = True
    return changed


# ---------------------------------------------------------------------------
# Debounced settings persistence
# ---------------------------------------------------------------------------


class SettingsPersister:
    """Coalesces rapid settings updates into periodic atomic writes."""

    def __init__(self, state: AppState, store: ConfigStore, interval: float = 0.25):
        self._state = state
        self._store = store
        self._interval = interval
        self._cond = threading.Condition()
        self._dirty = False
        self._stopped = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        with self._cond:
            self._stopped = False
        self._thread = threading.Thread(
            target=self._run, name="settings-persister", daemon=True
        )
        self._thread.start()

    def mark_dirty(self) -> None:
        with self._cond:
            self._dirty = True
            self._cond.notify_all()

    def flush(self) -> None:
        with self._cond:
            if not self._dirty:
                return
            self._dirty = False
        data = self._state.get_settings()
        try:
            self._store.save_settings(data)
        except OSError:
            logger.exception("Failed to save settings")
            with self._cond:
                self._dirty = True

    def _run(self) -> None:
        while True:
            with self._cond:
                while not self._dirty and not self._stopped:
                    self._cond.wait()
                if self._stopped:
                    break
                deadline = time.monotonic() + self._interval
                while not self._stopped:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self._cond.wait(remaining)
                if self._stopped:
                    break
            self.flush()
        self.flush()

    def stop(self) -> None:
        with self._cond:
            self._stopped = True
            self._cond.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self.flush()


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------


class GunConfig(BaseModel):
    gun_name: str = Field(
        ..., min_length=1, max_length=50, pattern=GUN_NAME_PATTERN
    )
    pull_down_value: float = Field(..., ge=PULL_DOWN_MIN, le=PULL_DOWN_MAX)
    horizontal_value: float = Field(
        default=0, ge=HORIZONTAL_MIN, le=HORIZONTAL_MAX
    )
    horizontal_delay_ms: int = Field(
        default=500, ge=HORIZONTAL_DELAY_MIN, le=HORIZONTAL_DELAY_MAX
    )
    horizontal_duration_ms: int = Field(
        default=2000, ge=HORIZONTAL_DURATION_MIN, le=HORIZONTAL_DURATION_MAX
    )


class ToggleButtonConfig(BaseModel):
    button: str


class ConfigFileRequest(BaseModel):
    filename: str


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


def create_app(
    state: AppState,
    store: ConfigStore,
    engine: ControlEngine,
    controller: MouseController,
    *,
    token: str | None = None,
    static_dir: str = STATIC_DIR,
) -> FastAPI:
    persister = SettingsPersister(state, store)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine.start()
        persister.start()
        try:
            yield
        finally:
            engine.stop()
            persister.stop()

    app = FastAPI(lifespan=lifespan)
    app.state.app_state = state
    app.state.store = store
    app.state.engine = engine
    app.state.persister = persister
    app.state.token = token

    def _token_ok(supplied: str | None) -> bool:
        if not token:
            return True
        if not supplied:
            return False
        return secrets.compare_digest(
            supplied.encode("utf-8"), token.encode("utf-8")
        )

    @app.middleware("http")
    async def auth_middleware(request: Request, call_next):
        if token and not request.url.path.startswith("/static/"):
            supplied = request.headers.get("x-auth-token") or request.query_params.get(
                "token"
            )
            if not _token_ok(supplied):
                return JSONResponse({"detail": "Unauthorized"}, status_code=401)
        return await call_next(request)

    # -- helpers -----------------------------------------------------------
    def _resolve_existing(filename: str) -> str:
        name = normalize_filename(filename)
        for existing in store.list_config_files():
            if existing.casefold() == name.casefold():
                return existing
        raise ConfigNotFoundError("Config file not found.")

    # -- websocket ---------------------------------------------------------
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        if token:
            supplied = websocket.headers.get("x-auth-token") or websocket.query_params.get(
                "token"
            )
            if not _token_ok(supplied):
                await websocket.close(code=1008)
                return
        await websocket.accept()
        try:
            while True:
                data = await websocket.receive_text()
                try:
                    msg = json.loads(data)
                except json.JSONDecodeError:
                    logger.warning("Ignoring malformed websocket message: %r", data[:200])
                    continue
                try:
                    if apply_ws_message(state, msg):
                        persister.mark_dirty()
                except Exception:
                    logger.exception("Error applying websocket message")
        except WebSocketDisconnect:
            pass

    # -- status / master toggle -------------------------------------------
    @app.get("/status", response_class=JSONResponse)
    async def get_status():
        status = state.get_status()
        status["makcu_connected"] = bool(controller.is_connected())
        status["sensitivity"] = state.get_sensitivity_info()
        return status

    # -- sensitivity conversion -------------------------------------------
    @app.get("/sensitivity", response_class=JSONResponse)
    async def get_sensitivity():
        return {
            "profile": state.get_sensitivity_profile().model_dump(),
            "meta": sensitivity_meta(),
            "info": state.get_sensitivity_info(),
        }

    @app.put("/sensitivity", response_class=JSONResponse)
    async def put_sensitivity(profile: SensitivityProfile):
        saved = state.set_sensitivity_profile(profile)
        persister.mark_dirty()
        return {
            "profile": saved.model_dump(),
            "info": state.get_sensitivity_info(),
        }

    @app.post("/toggle", response_class=JSONResponse)
    async def toggle_status():
        is_enabled = state.toggle_enabled()
        return {"is_enabled": is_enabled}

    @app.post("/toggle-button", response_class=JSONResponse)
    async def set_toggle_button(config: ToggleButtonConfig):
        result = state.set_toggle_button(config.button)
        if result is None:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid button. Must be one of: {list(VALID_TOGGLE_BUTTONS)}",
            )
        persister.mark_dirty()
        return {"toggle_button": result}

    # -- config files ------------------------------------------------------
    @app.get("/config-files", response_class=JSONResponse)
    async def get_config_files():
        return {
            "files": store.list_config_files(),
            "current": state.get_current_config_file(),
        }

    @app.post("/config-files", response_class=JSONResponse)
    async def create_config_file_action(req: ConfigFileRequest):
        try:
            filename = store.create_config_file(req.filename)
        except (InvalidFilenameError, ConfigExistsError) as e:
            raise HTTPException(status_code=400, detail=str(e))
        except OSError as e:
            raise HTTPException(
                status_code=500, detail=f"Failed to create config file: {e}"
            )
        return {
            "message": f"Config file '{filename}' created.",
            "files": store.list_config_files(),
        }

    @app.post("/config-files/switch", response_class=JSONResponse)
    async def switch_config_file(req: ConfigFileRequest):
        try:
            filename = _resolve_existing(req.filename)
        except InvalidFilenameError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except ConfigNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        state.set_current_config_file(filename)
        persister.mark_dirty()
        return {
            "current_config_file": filename,
            "guns": store.read_configs(filename),
        }

    @app.delete("/config-files/{filename}", response_class=JSONResponse)
    async def delete_config_file_action(filename: str):
        try:
            existing = _resolve_existing(filename)
            store.delete_config_file(existing)
        except InvalidFilenameError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except ConfigNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except DefaultConfigError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except OSError as e:
            raise HTTPException(
                status_code=500, detail=f"Failed to delete config file: {e}"
            )
        if (
            state.get_current_config_file().casefold() == existing.casefold()
            and existing.casefold() != DEFAULT_CONFIG_FILE.casefold()
        ):
            state.set_current_config_file(DEFAULT_CONFIG_FILE)
            persister.mark_dirty()
        state.remove_sensitivity_profile(existing)
        return {
            "message": "Config file deleted.",
            "files": store.list_config_files(),
        }

    # -- guns --------------------------------------------------------------
    @app.get("/configs", response_class=JSONResponse)
    async def get_configs():
        return store.read_configs(state.get_current_config_file())

    @app.post("/configs", response_class=JSONResponse)
    async def create_config(config: GunConfig):
        current_file = state.get_current_config_file()
        store.save_gun(
            current_file,
            config.gun_name,
            {
                "pull_down": config.pull_down_value,
                "horizontal": config.horizontal_value,
                "horizontal_delay_ms": config.horizontal_delay_ms,
                "horizontal_duration_ms": config.horizontal_duration_ms,
            },
        )
        return {"message": "Config saved successfully."}

    @app.delete("/configs/{gun_name}", response_class=JSONResponse)
    async def delete_config(gun_name: str):
        current_file = state.get_current_config_file()
        if not store.delete_gun(current_file, gun_name):
            raise HTTPException(status_code=404, detail="Config not found.")
        return {"message": "Config deleted successfully."}

    # -- static frontend ---------------------------------------------------
    if os.path.isdir(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/")
    async def index():
        index_path = os.path.join(static_dir, "index.html")
        if not os.path.isfile(index_path):
            raise HTTPException(status_code=404, detail="Frontend not found.")
        return FileResponse(index_path, media_type="text/html")

    return app
