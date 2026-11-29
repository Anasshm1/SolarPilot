"""Start the CRM and the installer website together, on the same database. Ctrl+C stops both.

    .venv/Scripts/python -m scripts.start

The CRM opens on port 8502 (.streamlit/config.toml), the website on port 8600 (SOLARPILOT_SITE_PORT).
Phones on the same Wi-Fi open both with the addresses printed below.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    crm = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.address", "0.0.0.0"],
                           cwd=ROOT)
    site = subprocess.Popen([sys.executable, "-m", "solarpilot.website.server"], cwd=ROOT)
    print("Ctrl+C arrête le CRM et le site.")
    try:
        crm.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in (crm, site):
            process.terminate()


if __name__ == "__main__":
    main()
