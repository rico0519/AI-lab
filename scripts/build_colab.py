"""Package the enterprise demo as a standalone Google Colab notebook."""

import argparse
import base64
import io
import json
import textwrap
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "Intra-企業知識助理-DEMO.ipynb"


def package_app():
    dist = ROOT / "web" / "dist"
    if not (dist / "index.html").is_file() or not any((dist / "assets").glob("*.js")):
        raise SystemExit("先執行 npm run build --prefix web，建立 web/dist。")
    files = [*sorted((ROOT / "intra").glob("*.py")), ROOT / "requirements.txt"]
    files.extend(path for path in sorted(dist.rglob("*")) if path.is_file())
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(ROOT).as_posix())
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, path.read_bytes())
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def markdown(cell_id, body):
    return {
        "cell_type": "markdown",
        "id": cell_id,
        "metadata": {"id": cell_id},
        "source": textwrap.dedent(body).lstrip("\n").splitlines(keepends=True),
    }


def code(cell_id, body):
    return {
        "cell_type": "code",
        "id": cell_id,
        "metadata": {"id": cell_id, "cellView": "form"},
        "source": textwrap.dedent(body).lstrip("\n").splitlines(keepends=True),
        "execution_count": None,
        "outputs": [],
    }


INTRO = """
# Intra 企業知識助理｜客服交接 DEMO

在 Google Colab 選 **執行階段 → 全部執行**。筆記本會在目前的執行階段安裝套件、啟動網站，並在最後一格顯示客服前台和管理後台。第一次執行需下載套件，使用預設 CPU 即可。

1. 在客服前台選 **客服 A**，問「客戶 C-017 的確認信問題處理到哪了？」。開啟來源，核對目前「待重寄」的紀錄。
2. 切到管理後台，選 **客服主管**。點 T-104 的 12/09 草稿，再依序按 **預覽發布前後 → 發布交接紀錄 → 確認發布**。
3. 回到客服前台，以客服 A 重問，查看更新後的狀態與來源。按 **切換身分** 選 **客服 B** 問同一題，查看權限限制。

這裡使用自編工單，變更存於目前的 Colab 執行階段。要從預設資料重新示範，請重新啟動執行階段再執行全部。
"""


SETUP = r'''
# @title 1. 準備程式與套件
from base64 import b64decode
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import venv
from zipfile import ZipFile


def stop_intra_server():
    process = globals().get("INTRA_SERVER")
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


stop_intra_server()
if "INTRA_RUNTIME" not in globals():
    INTRA_RUNTIME = Path(tempfile.mkdtemp(prefix="intra-enterprise-"))
INTRA_APP = INTRA_RUNTIME / "app"
INTRA_APP.mkdir(exist_ok=True)

# The notebook includes the server source and the compiled frontend.
payload = """__INTRA_ARCHIVE__"""
with ZipFile(BytesIO(b64decode(payload))) as bundle:
    bundle.extractall(INTRA_APP)

environment = INTRA_RUNTIME / "venv"
INTRA_PYTHON = environment / "bin" / "python"
if not INTRA_PYTHON.exists():
    venv.EnvBuilder().create(environment)

model_packages = {"spacy", "spacy-pkuseg", "zh-core-web-md"}
core, semantic = [], []
for line in (INTRA_APP / "requirements.txt").read_text(encoding="utf-8").splitlines():
    requirement = line.strip()
    if not requirement or requirement.startswith("#"):
        continue
    package = requirement.split()[0].split("==", 1)[0].lower().replace("_", "-")
    (semantic if package in model_packages else core).append(requirement)

core_path = INTRA_RUNTIME / "core.txt"
model_path = INTRA_RUNTIME / "semantic.txt"
core_path.write_text("\n".join(core) + "\n", encoding="utf-8")
model_path.write_text("\n".join(semantic) + "\n", encoding="utf-8")
pip = [sys.executable, "-m", "pip", "--python", str(INTRA_PYTHON), "install",
       "--disable-pip-version-check", "--retries", "1", "--timeout", "20"]
print("正在安裝網站套件…", flush=True)
subprocess.run([*pip, "--quiet", "-r", str(core_path)], check=True)
if semantic:
    print("正在準備中文語意檢索模型…", flush=True)
    installed = subprocess.run([*pip, "--quiet", "-c", str(core_path), "-r", str(model_path)])
    if installed.returncode:
        print("中文語意模型安裝未完成，這次會先使用 BM25 文字檢索。")
print("程式已準備完成。")
'''


START = r'''
# @title 2. 啟動 Intra DEMO
import json
import os
import re
import time
from urllib.error import URLError
from urllib.request import urlopen


stop_intra_server()
log_file = INTRA_RUNTIME / "server.log"
env = {key: value for key, value in os.environ.items() if not key.startswith("INTRA_")}
env.update({
    "INTRA_DEMO": "1",
    "INTRA_DATA": str(INTRA_RUNTIME / "data"),
    "INTRA_COLAB_EMBED": "1",
})
with log_file.open("w", encoding="utf-8") as log:
    INTRA_SERVER = subprocess.Popen(
        [str(INTRA_PYTHON), "-m", "uvicorn", "intra.api:app", "--host", "127.0.0.1", "--port", "0"],
        cwd=INTRA_APP,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )

print("正在啟動客服網站…", flush=True)
for _ in range(240):
    server_log = log_file.read_text(encoding="utf-8", errors="replace")
    if INTRA_SERVER.poll() is not None:
        raise RuntimeError(server_log[-4000:])
    match = re.search(r"Uvicorn running on http://127\.0\.0\.1:(\d+)", server_log)
    if match:
        INTRA_PORT = int(match.group(1))
        try:
            with urlopen(f"http://127.0.0.1:{INTRA_PORT}/api/info", timeout=1) as response:
                INTRA_INFO = json.load(response)
            break
        except (URLError, TimeoutError):
            pass
    time.sleep(0.5)
else:
    stop_intra_server()
    raise RuntimeError("網站啟動逾時。\n" + server_log[-4000:])

retrieval = "BM25 與中文向量混合檢索" if INTRA_INFO.get("semantic") else "BM25 文字檢索"
print(f"網站已就緒，使用{retrieval}。")
'''


OPEN = r'''
# @title 3. 開啟客服前台與管理後台
from html import escape
from urllib.parse import urljoin, urlsplit
from google.colab import output
from IPython.display import HTML, display


output.serve_kernel_port_as_iframe(INTRA_PORT, path="/", height=820)
try:
    proxy_url = output.eval_js(f"google.colab.kernel.proxyPort({INTRA_PORT})", timeout_sec=5)
except Exception:
    # The iframe above remains available if the optional links cannot be resolved.
    proxy_url = None
if isinstance(proxy_url, str) and urlsplit(proxy_url).scheme == "https":
    links = []
    for title, path in [("客服前台", "/"), ("管理後台", "/admin")]:
        url = escape(urljoin(proxy_url, path), quote=True)
        links.append(f'<a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>')
    display(HTML("新分頁預覽　" + "　／　".join(links)))
print("可在內嵌網站頂端切換「客服前台」與「管理後台」。")
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    output = parser.parse_args().output
    payload = "\n".join(textwrap.wrap(package_app(), 120))
    setup = code("intra-setup", SETUP)
    setup["source"] = "".join(setup["source"]).replace("__INTRA_ARCHIVE__", payload).splitlines(keepends=True)
    notebook = {
        "cells": [markdown("intra-intro", INTRO), setup, code("intra-server", START), code("intra-open", OPEN)],
        "metadata": {
            "colab": {"provenance": []},
            "kernelspec": {"display_name": "Python 3", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
