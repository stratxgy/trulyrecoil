"""Entry point for the truly recoil control web app."""
from __future__ import annotations

import argparse
import logging
import socket
from urllib.parse import quote

import uvicorn

from app import STATIC_DIR, TokenRedactingFilter, create_app
from config_store import DEFAULT_CONFIG_DIR, ConfigStore
from control_loop import ControlEngine
from mouse.makcu import makcu_controller
from state import AppState

logger = logging.getLogger(__name__)


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def build_app(
    *,
    config_dir: str = DEFAULT_CONFIG_DIR,
    controller=None,
    token: str | None = None,
    static_dir: str = STATIC_DIR,
):
    """Wire up store, state, control engine and FastAPI app."""
    store = ConfigStore(config_dir)
    state = AppState.from_store(store)
    controller = controller if controller is not None else makcu_controller
    engine = ControlEngine(state, controller)
    app = create_app(
        state, store, engine, controller, token=token, static_dir=static_dir
    )
    return app


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # Redact any ?token=... values from uvicorn/application logs as a safety net.
    for name in ("", "uvicorn", "uvicorn.error", "uvicorn.access", "truly.access"):
        log = logging.getLogger(name)
        if not any(isinstance(f, TokenRedactingFilter) for f in log.filters):
            log.addFilter(TokenRedactingFilter())


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="truly recoil control")
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Interface to bind (default: 127.0.0.1, local-only; use 0.0.0.0 for LAN access)",
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="Port to listen on (default: 8000)"
    )
    parser.add_argument(
        "--token",
        default=None,
        help=(
            "Optional shared token required for API/UI access. Open the printed URL "
            "(#token=... fragment) or send 'Authorization: Bearer <token>' / 'X-Auth-Token'."
        ),
    )
    parser.add_argument(
        "--ssl-certfile",
        default=None,
        help="Optional TLS certificate file (PEM) to serve HTTPS directly (with --ssl-keyfile).",
    )
    parser.add_argument(
        "--ssl-keyfile",
        default=None,
        help="Optional TLS private key file (PEM) to serve HTTPS directly (with --ssl-certfile).",
    )
    args = parser.parse_args(argv)
    if bool(args.ssl_certfile) != bool(args.ssl_keyfile):
        parser.error("--ssl-certfile and --ssl-keyfile must be provided together")
    return args


def main(argv=None) -> None:
    args = parse_args(argv)
    configure_logging()
    app = build_app(token=args.token)

    scheme = "https" if args.ssl_certfile else "http"
    token_suffix = f"#token={quote(args.token, safe='')}" if args.token else ""
    local_ip = get_local_ip()
    if args.host in ("0.0.0.0", "::"):
        display_host = "localhost"
    elif args.host in ("127.0.0.1", "::1", "localhost"):
        display_host = "localhost"
    else:
        display_host = args.host

    print(f"\n  Open on this PC:      {scheme}://{display_host}:{args.port}/{token_suffix}")
    if args.host in ("0.0.0.0", "::"):
        print(f"  Open on another PC:   {scheme}://{local_ip}:{args.port}/{token_suffix}")
        if args.token and scheme == "http":
            print("  Note: LAN traffic uses plain HTTP; use a trusted network or enable HTTPS.")
    print()

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        access_log=False,  # replaced by sanitized access logs that never include query strings
        ssl_certfile=args.ssl_certfile,
        ssl_keyfile=args.ssl_keyfile,
    )


if __name__ == "__main__":
    main()
