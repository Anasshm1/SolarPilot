"""Address of the app as seen from a customer's phone (used in the customer space links).

On a real server, PUBLIC_BASE_URL (.env) gives the address. Without it (demo on a PC), the address
is found again each time a link is built, so links keep working when the Wi-Fi address changes.
"""
import os
import socket
import tomllib

from solarpilot import config

STREAMLIT_CONFIG = config.ROOT_DIR / ".streamlit" / "config.toml"
DEFAULT_PORT = 8501           # Streamlit's own default


def app_port() -> int:
    """Port of the app, read from .streamlit/config.toml."""
    try:
        with STREAMLIT_CONFIG.open("rb") as f:
            return int(tomllib.load(f).get("server", {}).get("port", DEFAULT_PORT))
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        return DEFAULT_PORT


def local_ip() -> str | None:
    """This PC's address on its current network (Wi-Fi or phone hotspot), None when offline.

    Connecting a UDP socket sends no packet: it only asks the system which network
    interface it would use, and that interface's address is the one phones can reach."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.254.254.254", 1))
            ip = s.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith(("127.", "0.")) else ip


def public_base_url() -> str:
    """http://<address>:<port> of the app for links sent to customers."""
    if config.PUBLIC_BASE_URL:
        return config.PUBLIC_BASE_URL
    return f"http://{local_ip() or 'localhost'}:{app_port()}"


def site_port() -> int:
    """Port of the installer website (solarpilot/website), next to the CRM."""
    return int(os.getenv("SOLARPILOT_SITE_PORT", "8600"))


def site_url() -> str:
    """Address of the installer website: PUBLIC_SITE_URL (.env) on a real server, else this PC."""
    return os.getenv("PUBLIC_SITE_URL", "").rstrip("/") or f"http://{local_ip() or 'localhost'}:{site_port()}"


def reachable_from_phone(url: str) -> bool:
    """False when the link only works on this PC (no network found)."""
    return "//localhost" not in url and "//127." not in url
