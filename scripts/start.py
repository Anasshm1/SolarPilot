"""Start the CRM (API + React screens) and the installer website together, on the same database.
Ctrl+C stops both.

    cd web; npm install; npm run build; cd ..      (once, and after each change of the screens)
    .venv/Scripts/python -m scripts.start

The CRM and the customer space open on port 8502 (SOLARPILOT_PORT), the website on port 8600
(SOLARPILOT_SITE_PORT). Phones on the same Wi-Fi open both with the addresses printed below.
The data folder is SOLARPILOT_STORAGE (default: storage/).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    import uvicorn

    from solarpilot import config, network

    if not (ROOT / "web" / "dist" / "index.html").is_file():
        sys.exit("Écrans pas encore construits : cd web; npm install; npm run build")
    site = subprocess.Popen([sys.executable, "-m", "solarpilot.website.server"], cwd=ROOT)
    print(f"CRM : {network.public_base_url()}   Site : {network.site_url()}   Données : {config.STORAGE_DIR}")
    print("Ctrl+C arrête le CRM et le site.")
    try:
        uvicorn.run("solarpilot.api:app", host="0.0.0.0", port=network.app_port(),
                    ssl_certfile=config.SSL_CERT or None, ssl_keyfile=config.SSL_KEY or None)
    finally:
        site.terminate()


if __name__ == "__main__":
    main()
