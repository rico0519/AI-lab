"""Start the packaged demo with a local database and a loopback listener."""

import argparse
import errno
import os
import socket
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path


def open_browser(url):
    try:
        if webbrowser.open_new_tab(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print("請用這台電腦的瀏覽器開啟上方網址。", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, help="TCP port, default 3000 or a free local port")
    parser.add_argument("--fresh", action="store_true", help="Start with a new copy of the sample data")
    parser.add_argument("--open", action="store_true", help="Open the customer portal after startup")
    args = parser.parse_args()
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("--port 要介於 1 和 65535 之間")

    app_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(app_dir))
    sys.path.insert(0, str(app_dir / "vendor"))
    import uvicorn

    data_root = app_dir.parent / "data"
    data_root.mkdir(exist_ok=True)
    data = (
        Path(tempfile.mkdtemp(prefix="rehearsal-", dir=data_root))
        if args.fresh else data_root / "demo"
    )
    for name in tuple(os.environ):
        if name.startswith("INTRA_"):
            del os.environ[name]
    os.environ.update(INTRA_DATA=str(data), INTRA_DEMO="1")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        host = "127.0.0.1"
        try:
            listener.bind((host, args.port or 3000))
        except OSError as error:
            if args.port is not None or error.errno != errno.EADDRINUSE:
                parser.exit(1, f"無法開啟本機埠（{error}）。\n")
            listener.bind((host, 0))
        port = listener.getsockname()[1]
        front = f"http://{host}:{port}/"
        config = uvicorn.Config("intra.api:app", host=host, port=port)

        class DemoServer(uvicorn.Server):
            async def startup(self, sockets=None):
                await super().startup(sockets=sockets)
                if not self.started:
                    return
                print(f"客服前台  {front}", flush=True)
                print(f"管理後台  {front}admin", flush=True)
                print("按 Ctrl+C 停止服務。", flush=True)
                if args.open:
                    threading.Thread(target=open_browser, args=(front,), daemon=True).start()

        server = DemoServer(config)
        server.run(sockets=[listener])
        if not server.started:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
