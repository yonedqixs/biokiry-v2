import sys

from desktop_auth import run_desktop_auth
from gui import App
from protocol_register import ensure_protocol_registered


def main():
    # Auto-register protocol for downloaded EXE on first manual launch.
    ensure_protocol_registered()

    if len(sys.argv) > 1 and str(sys.argv[1]).lower().startswith("biokiry://"):
        raise SystemExit(run_desktop_auth(sys.argv[1]))

    app = App()
    app.run()


if __name__ == "__main__":
    main()
