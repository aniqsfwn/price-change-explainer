import os
import socket
import threading
import time
import webbrowser

import uvicorn

from src.server import create_app
from src.settings import load_settings

DEFAULT_PORT = 8765


def free_port(preferred: int) -> int:
    for port in [preferred] + list(range(preferred + 1, preferred + 50)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(open_browser: bool = True) -> None:
    configured = load_settings().pce_port
    port = free_port(int(configured) if configured.isdigit() else DEFAULT_PORT)
    url = f"http://127.0.0.1:{port}/"
    print("Price change explainer")
    print(f"Open {url} in your browser. Close this window to stop the program.")
    if open_browser and not os.environ.get("PCE_NO_BROWSER"):
        threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True).start()
    uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
