"""Entry point for the truly recoil control web app."""
from __future__ import annotations

import argparse
import ipaddress
import logging
import socket
from urllib.parse import quote

import uvicorn

from app import STATIC_DIR, TokenRedactingFilter, create_app
from config_store import DEFAULT_CONFIG_DIR, ConfigStore
from control_loop import ControlEngine
from mouse.makcu import makcu_controller
from state import AppState
from version import __version__

logger = logging.getLogger(__name__)


def _usable_lan_ip(ip: str) -> bool:
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return not (
        addr.is_loopback
        or addr.is_link_local
        or addr.is_unspecified
        or addr.is_multicast
        or addr.is_reserved
    )


def get_local_ips() -> list[str]:
    """Return usable local IPv4 addresses, primary/default-route address first.

    Combines the OS default-route address with all hostname-resolved IPv4
    addresses, filtering loopback, link-local and unspecified addresses. All
    remaining addresses are returned so Ethernet + Wi-Fi + VPN/virtual adapters
    are all shown to the user.
    """
    primary = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            # UDP connect performs route selection only (no packet is sent).
            s.connect(("8.8.8.8", 80))
            candidate = s.getsockname()[0]
            if _usable_lan_ip(candidate):
                primary = candidate
    except OSError:
        pass

    candidates: list[str] = []
    if primary:
        candidates.append(primary)
    try:
        for info in socket.getaddrinfo(
            socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM
        ):
            candidates.append(info[4][0])
    except OSError:
        pass
    try:
        candidates.extend(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass

    ips: list[str] = []
    for ip in candidates:
        if ip and ip not in ips and _usable_lan_ip(ip):
            ips.append(ip)

    def rank(ip: str) -> int:
        if ip == primary:
            return 0
        return 1 if ipaddress.IPv4Address(ip).is_private else 2

    ips.sort(key=rank)
    return ips


def get_local_ip() -> str:
    """Backward-compatible helper returning the primary LAN IPv4 or loopback."""
    ips = get_local_ips()
    return ips[0] if ips else "127.0.0.1"


def build_app(
    *,
    config_dir: str = DEFAULT_CONFIG_DIR,
    controller=None,
    token: str | None = None,
    static_dir: str = STATIC_DIR,
    verbose: bool = False,
    restrict_local_clients: bool = False,
):
    """Wire up store, state, control engine and FastAPI app."""
    store = ConfigStore(config_dir)
    state = AppState.from_store(store)
    controller = controller if controller is not None else makcu_controller
    engine = ControlEngine(state, controller)
    app = create_app(
        state,
        store,
        engine,
        controller,
        token=token,
        static_dir=static_dir,
        verbose=verbose,
        restrict_local_clients=restrict_local_clients,
    )
    return app


def configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger().setLevel(level)
    # Redact any ?token=... values from uvicorn/application logs as a safety net.
    for name in ("", "uvicorn", "uvicorn.error", "uvicorn.access", "truly.access"):
        log = logging.getLogger(name)
        if not any(isinstance(f, TokenRedactingFilter) for f in log.filters):
            log.addFilter(TokenRedactingFilter())


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="truly recoil control")
    parser.add_argument(
        "--host",
        default=None,
        help=(
            "Interface to bind (default: 127.0.0.1, local-only; "
            "use 0.0.0.0 for LAN access or use --lan)"
        ),
    )
    parser.add_argument(
        "--lan",
        action="store_true",
        help="Allow access from other devices on your LAN (same as --host 0.0.0.0)",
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
    parser.add_argument(
        "-v",
        "--verbose",
        "--debug",
        dest="verbose",
        action="store_true",
        help="Enable verbose/debug logging (including every HTTP request).",
    )
    args = parser.parse_args(argv)
    if args.lan:
        if args.host not in (None, "0.0.0.0", "::"):
            parser.error("Use either --lan or --host, not both.")
        args.host = "0.0.0.0"
    elif args.host is None:
        args.host = "127.0.0.1"
    if bool(args.ssl_certfile) != bool(args.ssl_keyfile):
        parser.error("--ssl-certfile and --ssl-keyfile must be provided together")
    return args


def print_startup_banner(args, app) -> None:
    scheme = "https" if args.ssl_certfile else "http"
    token_suffix = f"#token={quote(args.token, safe='')}" if args.token else ""
    lines = ["", f"  Truly Recoil v{__version__}"]

    app_state_obj = getattr(app, "state", None)
    state = getattr(app_state_obj, "app_state", None)
    store = getattr(app_state_obj, "store", None)
    if state is not None and store is not None:
        config_file = state.get_current_config_file()
        guns = store.read_configs(config_file)
        lines.append(f"  Config: {config_file} ({len(guns)} presets)")

    if args.host in ("0.0.0.0", "::"):
        lines.append(f"  Local:    {scheme}://localhost:{args.port}/{token_suffix}")
        ips = get_local_ips()
        if ips:
            lines.append(f"  Network:  {scheme}://{ips[0]}:{args.port}/{token_suffix}")
            for ip in ips[1:]:
                lines.append(f"            {scheme}://{ip}:{args.port}/{token_suffix}")
        else:
            lines.append("  Network:  no LAN IPv4 address detected")
        if scheme == "http":
            lines.append("  Note: LAN access uses plain HTTP; add --token on untrusted networks.")
        lines.append("  Note: Only local/private network clients are accepted.")
        lines.append(
            "  If another device cannot connect, allow Python/port "
            f"{args.port} through Windows Firewall (see README)."
        )
    else:
        display_host = (
            "localhost"
            if args.host in ("127.0.0.1", "::1", "localhost")
            else args.host
        )
        lines.append(f"  Local:    {scheme}://{display_host}:{args.port}/{token_suffix}")
        lines.append("  LAN/phone access: start.bat --lan   (localhost-only by default)")
    lines.append("")
    print("\n".join(lines), flush=True)


def main(argv=None) -> None:
    args = parse_args(argv)
    configure_logging(args.verbose)
    # Wildcard LAN binds accept only loopback/private/local clients.
    restrict_local = args.host in ("0.0.0.0", "::")
    app = build_app(
        token=args.token,
        verbose=args.verbose,
        restrict_local_clients=restrict_local,
    )
    print_startup_banner(args, app)

    try:
        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            # Default = concise console; sanitized middleware logs replace uvicorn access logs.
            log_level="debug" if args.verbose else "warning",
            access_log=False,
            ssl_certfile=args.ssl_certfile,
            ssl_keyfile=args.ssl_keyfile,
        )
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
