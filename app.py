"""FastAPI application: REST/WebSocket API plus static frontend."""
from __future__ import annotations

import ipaddress
import json
import logging
import math
import os
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from urllib.parse import quote, unquote

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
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
from humanization import HumanizationSettings, humanization_meta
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
from version import __version__

logger = logging.getLogger(__name__)
access_logger = logging.getLogger("truly.access")

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

TOKEN_COOKIE_NAME = "truly_token"
_TOKEN_QUERY_RE = re.compile(r"(?i)([?&]token=)([^&\s\"']+)")


def redact_token(text: str) -> str:
    """Redact ``token=...`` query values from text before logging."""
    return _TOKEN_QUERY_RE.sub(r"\1***", text)


def _sanitize_json_value(value):
    """Make validation error context JSON-safe (reject NaN/Infinity echoes)."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _sanitize_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json_value(item) for item in value]
    return value


def _client_is_local(host: str | None) -> bool:
    """True for loopback/private/link-local/shared clients (or non-IP test hosts).

    Used when listening on all interfaces for opt-in LAN access so public
    internet clients cannot reach the UI even if a firewall/router allows them.
    """
    if not host:
        return True
    try:
        address = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        # TestClient and some local transports use non-IP host identifiers.
        return True
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return not address.is_global


class TokenRedactingFilter(logging.Filter):
    """Logging filter that removes ``token=...`` values from any log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_token(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_token(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    key: redact_token(value) if isinstance(value, str) else value
                    for key, value in record.args.items()
                }
        return True


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None
    value = value.strip()
    return value or None


def _extract_supplied_token(headers, query_params, cookies) -> str | None:
    """Extract a token using standard Bearer auth, legacy header/query, or cookie."""
    supplied = _bearer_token(headers.get("authorization"))
    if supplied:
        return supplied
    supplied = headers.get("x-auth-token")
    if supplied:
        return supplied
    supplied = query_params.get("token")
    if supplied:
        return supplied
    cookie = cookies.get(TOKEN_COOKIE_NAME)
    if cookie:
        return unquote(cookie)
    return None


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
    verbose: bool = False,
    restrict_local_clients: bool = False,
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

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        # Starlette's JSONResponse refuses NaN/Infinity; sanitize echoed input
        # so invalid non-finite payloads return a proper 422 instead of a 500.
        errors = _sanitize_json_value(jsonable_encoder(exc.errors()))
        return JSONResponse(status_code=422, content={"detail": errors})

    app.state.app_state = state
    app.state.store = store
    app.state.engine = engine
    app.state.persister = persister
    app.state.token = token
    app.state.verbose = verbose
    app.state.restrict_local_clients = restrict_local_clients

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
        path = request.url.path
        if restrict_local_clients and not _client_is_local(
            request.client.host if request.client else None
        ):
            response = JSONResponse({"detail": "Forbidden"}, status_code=403)
            _log_access(request, response.status_code)
            return response
        # The HTML shell, static assets, and /auth are reachable without a token so
        # the browser can load and exchange a URL-fragment token for a cookie.
        if token and path not in ("/", "/auth") and not path.startswith("/static/"):
            supplied = _extract_supplied_token(
                request.headers, request.query_params, request.cookies
            )
            if not _token_ok(supplied):
                response = JSONResponse({"detail": "Unauthorized"}, status_code=401)
                _log_access(request, response.status_code)
                return response
        response = await call_next(request)
        _log_access(request, response.status_code)
        return response

    def _log_access(request: Request, status_code: int) -> None:
        # Default console output stays concise: suppress successful requests (including
        # the UI's /status polling) and the expected /status 401 when no token is
        # present. Errors are logged as warnings; --verbose logs every request.
        path = request.url.path
        if not verbose:
            if status_code < 400:
                return
            if path == "/status" and status_code == 401:
                return
        client = request.client.host if request.client else "-"
        access_logger.log(
            logging.WARNING if status_code >= 400 else logging.INFO,
            "%s %s %s %s",
            client,
            request.method,
            path,
            status_code,
        )

    @app.post("/auth", status_code=204)
    async def authenticate(request: Request):
        supplied = _extract_supplied_token(
            request.headers, request.query_params, request.cookies
        )
        if token and not _token_ok(supplied):
            raise HTTPException(status_code=401, detail="Unauthorized")
        response = Response(status_code=204)
        if token:
            response.set_cookie(
                key=TOKEN_COOKIE_NAME,
                value=quote(token, safe=""),
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
                path="/",
            )
        return response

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
        if restrict_local_clients and not _client_is_local(
            websocket.client.host if websocket.client else None
        ):
            await websocket.close(code=1008)
            return
        if token:
            supplied = _extract_supplied_token(
                websocket.headers, websocket.query_params, websocket.cookies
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
        status["version"] = __version__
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

    # -- humanization -----------------------------------------------------
    @app.get("/humanization", response_class=JSONResponse)
    async def get_humanization():
        return {
            "profile": state.get_humanization_settings().model_dump(),
            "meta": humanization_meta(),
        }

    @app.put("/humanization", response_class=JSONResponse)
    async def put_humanization(profile: HumanizationSettings):
        saved = state.set_humanization_settings(profile)
        persister.mark_dirty()
        return {
            "profile": saved.model_dump(),
            "meta": humanization_meta(),
        }

    @app.post("/humanization/reset", response_class=JSONResponse)
    async def reset_humanization():
        saved = state.reset_humanization_settings()
        persister.mark_dirty()
        return {
            "profile": saved.model_dump(),
            "meta": humanization_meta(),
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
