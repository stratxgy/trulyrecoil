"""Entry point for the truly recoil control web app."""
from __future__ import annotations

import argparse
import logging
import socket

import uvicorn

from app import STATIC_DIR, create_app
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


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="truly recoil control")
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Interface to bind (default: 0.0.0.0; use 127.0.0.1 for local-only)",
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="Port to listen on (default: 8000)"
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Optional shared token required for API/UI access (?token=... or X-Auth-Token)",
    )
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = build_app(token=args.token)
    token_suffix = f"?token={args.token}" if args.token else ""

    local_ip = get_local_ip()
    print(f"\n  Open on this PC:      http://localhost:{args.port}/{token_suffix}")
    if args.host in ("0.0.0.0", "::"):
        print(f"  Open on another PC:   http://{local_ip}:{args.port}/{token_suffix}")
    print()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
