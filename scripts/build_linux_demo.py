"""Build a portable offline tarball of the enterprise demo for Linux x86_64."""

import argparse
import platform
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = "Intra-Linux-x86_64"
PYTHON_VERSION = "3.12.14"
MANAGED_PYTHON = f"cpython-{PYTHON_VERSION}-linux-x86_64-gnu"

START = r"""#!/bin/sh
set -eu

if [ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]; then
    printf '%s\n' '這份 DEMO 包適用於 Linux x86_64（Intel／AMD 64 位元）。' >&2
    exit 1
fi

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$HERE/app"
exec "$HERE/python/bin/python3" -I -B "$HERE/app/run_linux_demo.py" "$@"
"""

README = """Intra 企業知識助理｜Linux 離線 DEMO

適用於使用 glibc 的 Linux x86_64 電腦。需要可寫入的本機目錄與一個瀏覽器。
程式、Python、中文檢索模型與前後台都已封裝。現場離線執行即可。

1. 將整個壓縮檔解壓縮，打開 Intra-Linux-x86_64 資料夾。
2. 在該資料夾開啟終端機，執行 ./start.sh --open。
3. 服務啟動後會嘗試在這台電腦開啟前台，終端機也會印出前後台網址。
   通常是 http://127.0.0.1:3000/ 和 http://127.0.0.1:3000/admin。
   如果 3000 埠已在使用中，啟動器會印出這一次的其他本機埠。

建議示範流程

1. 前台選客服 A，查「客戶 C-017 的確認信問題處理到哪了？」並開啟來源。
2. 切成客服 B 問同一題，查看查閱權限。
3. 後台以客服主管身分進入，開啟 C-017／T-104 的待發布草稿。
   依序按「預覽發布前後」、「發布交接紀錄」、「確認發布」。
4. 回前台切回客服 A，查同一題確認 12/09 的新版來源。

同一個瀏覽器的前後台共用身分，換頁操作時依畫面切換。
按 Ctrl+C 結束。要重跑初始情境，執行 ./start.sh --open --fresh。
這會建立一份新的自編資料庫，保留原有 DEMO 紀錄。
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist") / (BUNDLE + ".tar.gz"))
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("請在 Linux x86_64 建置此壓縮檔。")
    uv = shutil.which("uv")
    if not uv:
        parser.error("建置環境需要 uv。使用已封裝的 DEMO 不需要 uv。")
    dist = ROOT / "web" / "dist"
    if not (dist / "index.html").is_file() or not any((dist / "assets").glob("*.js")):
        parser.error("請先執行 npm --prefix web run build。")
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="intra-linux-build-") as directory:
        work = Path(directory)
        managed = work / "managed-python"
        bundle = work / BUNDLE
        app = bundle / "app"
        app.mkdir(parents=True)
        subprocess.run(
            [uv, "python", "install", "--install-dir", str(managed), "--no-bin", PYTHON_VERSION],
            check=True,
        )
        runtime = bundle / "python"
        shutil.copytree(managed / MANAGED_PYTHON, runtime, symlinks=True)
        shutil.copytree(ROOT / "intra", app / "intra", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(dist, app / "web" / "dist")
        shutil.copyfile(ROOT / "scripts" / "run_linux_demo.py", app / "run_linux_demo.py")
        shutil.copyfile(ROOT / "requirements.txt", app / "requirements.txt")
        subprocess.run(
            [
                uv, "pip", "install", "--python", str(runtime / "bin" / "python3"),
                "--python-platform", "x86_64-manylinux_2_28", "--only-binary", ":all:",
                "--target", str(app / "vendor"), "--link-mode", "copy",
                "-r", str(ROOT / "requirements.txt"),
            ],
            check=True,
        )
        start = bundle / "start.sh"
        start.write_text(START, encoding="utf-8")
        start.chmod(0o755)
        (bundle / "README.txt").write_text(README, encoding="utf-8")
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".intra-linux-", delete=False) as f:
            temporary = Path(f.name)
        try:
            with tarfile.open(temporary, "w:gz", compresslevel=4) as archive:
                archive.add(bundle, arcname=BUNDLE)
            temporary.chmod(0o644)
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
    print(output)


if __name__ == "__main__":
    main()
