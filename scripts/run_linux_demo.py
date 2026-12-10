"""Start the packaged demo with a local database and a loopback listener."""

import argparse
import errno
import os
import socket
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, help="TCP port, default 3000 or a free local port")
    parser.add_argument("--fresh", action="store_true", help="Start with a new copy of the sample data")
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
        print(f"客服前台  http://{host}:{port}/", flush=True)
        print(f"管理後台  http://{host}:{port}/admin", flush=True)
        print("服務啟動完成後用瀏覽器開啟。按 Ctrl+C 停止服務。", flush=True)
        config = uvicorn.Config("intra.api:app", host=host, port=port)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
