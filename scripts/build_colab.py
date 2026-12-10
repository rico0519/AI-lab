"""Bundle the application and its CPU web dependencies in a single Colab notebook."""

import argparse
import base64
import io
import json
import re
import shutil
import subprocess
import tempfile
import textwrap
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "Intra-企業知識助理-DEMO.ipynb"
PYTHON_VERSIONS = ("3.10", "3.11", "3.12", "3.13", "3.14")
MODEL_REQUIREMENTS = {"numpy", "spacy", "spacy-pkuseg", "zh-core-web-md"}


def bundle_file(archive, path, name):
    info = zipfile.ZipInfo(name)
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, path.read_bytes())


def package_app():
    dist = ROOT / "web" / "dist"
    if not (dist / "index.html").is_file() or not any((dist / "assets").glob("*.js")):
        raise SystemExit("先執行 npm --prefix web run build，建立 web/dist。")
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("建置這份筆記本時需要 uv。Colab 執行筆記本時可直接使用內含套件。")
    files = [*sorted((ROOT / "intra").glob("*.py")), ROOT / "requirements.txt"]
    files.extend(path for path in sorted(dist.rglob("*")) if path.is_file())
    requirements = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        package = re.match(r"^[-a-zA-Z0-9_]+", line)
        if package and package[0].lower().replace("_", "-") not in MODEL_REQUIREMENTS:
            requirements.append(line)

    buffer = io.BytesIO()
    with tempfile.TemporaryDirectory(prefix="intra-colab-build-") as directory:
        work = Path(directory)
        core = work / "requirements.txt"
        core.write_text("\n".join(requirements) + "\n", encoding="utf-8")
        targets = {}
        for version in PYTHON_VERSIONS:
            target = work / version
            subprocess.run(
                [uv, "pip", "install", "--python-version", version, "--python-platform",
                 "x86_64-manylinux_2_28", "--only-binary", ":all:", "--target", str(target),
                 "-r", str(core)],
                check=True,
            )
            targets[version] = {
                path.relative_to(target).as_posix(): path
                for path in target.rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
                and path.relative_to(target).parts[0] != "bin"
            }
        names = set.intersection(*(set(files) for files in targets.values()))
        common = {
            name for name in names
            if len({files[name].read_bytes() for files in targets.values()}) == 1
        }
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in files:
                bundle_file(bundle, path, path.relative_to(ROOT).as_posix())
            first = targets[PYTHON_VERSIONS[0]]
            for name in sorted(common):
                bundle_file(bundle, first[name], "_deps/common/" + name)
            for version, installed in targets.items():
                for name, path in sorted(installed.items()):
                    if name not in common:
                        bundle_file(bundle, path, f"_deps/{version}/{name}")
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
# Intra 企業知識助理｜Colab DEMO

上傳這份筆記本，選 **執行階段 → 全部執行**。套件和網站都已包含在檔案裡，啟動使用 CPU。

第 3 格提供客服前台和管理後台。如果 Colab 的網頁預覽開不起來，可在 **第 4 格**選客服 A、客服 B 或主管，操作同一個後端 API 並直接查看結果。

1. 先以 **客服 A** 查「客戶 C-017 的確認信問題處理到哪了？」並核對「待重寄」。
2. 切到 **客服 B** 查同一題，查看越權查詢的結果。
3. 到後台以 **客服主管**預覽和發布 T-104 的 12/09 草稿，回客服 A 重問即可看到新版。第 4 格也可完成這一輪，請在發布時勾選 `confirm_publish`。

Colab 版採用本機 BM25 文字檢索。Linux 離線版同時包含語意向量模型。兩版使用相同的工單、權限與發布流程。資料是自編示範資料。重新啟動執行階段可恢復初始狀態。
"""


SETUP = r'''
# @title 1. 解開內附程式與套件
from base64 import b64decode
from io import BytesIO
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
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
version = f"{sys.version_info.major}.{sys.version_info.minor}"
if platform.system() != "Linux" or platform.machine() != "x86_64" or version not in __INTRA_PYTHON_VERSIONS__:
    raise RuntimeError(f"這份 Colab DEMO 支援 Linux x86_64 的 Python 3.10～3.14。目前是 {platform.system()} {platform.machine()} Python {version}。")

payload = """__INTRA_ARCHIVE__"""
INTRA_VENDOR = INTRA_APP / "vendor"
with ZipFile(BytesIO(b64decode(payload))) as bundle:
    for name in bundle.namelist():
        if not name.startswith("_deps/"):
            bundle.extract(name, INTRA_APP)
            continue
        _, target, relative = name.split("/", 2)
        if target in {"common", version}:
            path = INTRA_VENDOR / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(name) as source, path.open("wb") as destination:
                shutil.copyfileobj(source, destination)
print(f"內附套件已準備好（Python {version}），可以啟動網站。")
'''


START = r'''
# @title 2. 啟動 Intra DEMO
import json
import os
import re
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


stop_intra_server()
log_file = INTRA_RUNTIME / "server.log"
env = {key: value for key, value in os.environ.items() if not key.startswith("INTRA_")}
env.update({
    "INTRA_DEMO": "1",
    "INTRA_DATA": str(INTRA_RUNTIME / "data"),
    "INTRA_COLAB_EMBED": "1",
})
launch = """import sys
from pathlib import Path
from runpy import run_module
sys.path[:0] = [str(Path.cwd()), sys.argv.pop(1)]
run_module('uvicorn', run_name='__main__', alter_sys=True)
"""
with log_file.open("w", encoding="utf-8") as log:
    INTRA_SERVER = subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", launch, str(INTRA_VENDOR),
         "intra.api:app", "--host", "127.0.0.1", "--port", "0"],
        cwd=INTRA_APP, env=env, stdout=log, stderr=subprocess.STDOUT,
    )

print("正在啟動客服網站…", flush=True)
INTRA_HTTP = build_opener(ProxyHandler({}))
for _ in range(160):
    server_log = log_file.read_text(encoding="utf-8", errors="replace")
    if INTRA_SERVER.poll() is not None:
        raise RuntimeError(server_log[-4000:])
    match = re.search(r"Uvicorn running on http://127\.0\.0\.1:(\d+)", server_log)
    if match:
        INTRA_PORT = int(match.group(1))
        INTRA_BASE = f"http://127.0.0.1:{INTRA_PORT}"
        try:
            with INTRA_HTTP.open(INTRA_BASE + "/api/info", timeout=1) as response:
                INTRA_INFO = json.load(response)
            break
        except (URLError, TimeoutError):
            pass
    time.sleep(0.5)
else:
    stop_intra_server()
    raise RuntimeError("網站啟動逾時。\n" + server_log[-4000:])

for path in ("/", "/admin"):
    with INTRA_HTTP.open(INTRA_BASE + path, timeout=3) as response:
        print(f"{path} 已就緒（HTTP {response.status}）")
'''


OPEN = r'''
# @title 3. 顯示客服前台與管理後台
from html import escape
from urllib.parse import urljoin, urlsplit
from IPython.display import HTML, display


try:
    from google.colab import output
except ImportError:
    print("在這個執行環境可開啟 " + INTRA_BASE)
else:
    try:
        output.serve_kernel_port_as_iframe(INTRA_PORT, path="/", height=820)
    except Exception as error:
        print("Colab 網頁預覽暫時無法開啟。請使用下方第 4 格。", type(error).__name__)
    try:
        proxy_url = output.eval_js(f"google.colab.kernel.proxyPort({INTRA_PORT})", timeout_sec=5)
    except Exception:
        proxy_url = None
    if isinstance(proxy_url, str) and urlsplit(proxy_url).scheme == "https":
        links = []
        for title, path in [("客服前台", "/"), ("管理後台", "/admin")]:
            url = escape(urljoin(proxy_url, path), quote=True)
            links.append(f'<a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>')
        display(HTML("新分頁預覽　" + "　／　".join(links)))
print("可從網站頁首切換前後台。網頁顯示有問題時，請操作第 4 格。")
'''


BACKUP = r'''
# @title 4. 備援｜在筆記本直接操作
action = "客服 A 查詢" # @param ["客服 A 查詢", "客服 B 查詢", "主管預覽", "主管確認發布"]
question = "客戶 C-017 的確認信問題處理到哪了？" # @param {type:"string"}
confirm_publish = False # @param {type:"boolean"}


def call_api(path, payload=None, cookie=None):
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    if cookie:
        headers["Cookie"] = cookie
    data = json.dumps(payload).encode() if payload is not None else None
    with INTRA_HTTP.open(Request(INTRA_BASE + path, data=data, headers=headers), timeout=10) as response:
        return json.load(response), response.headers


role = {"客服 A 查詢": "agent_a", "客服 B 查詢": "agent_b"}.get(action, "supervisor")
_, headers = call_api("/api/session", {"role": role})
cookie = headers["Set-Cookie"].split(";", 1)[0]
print(action)
if role != "supervisor":
    result, _ = call_api("/api/ask", {"question": question}, cookie)
    for part in result["parts"]:
        print(part["answer"])
        if part["source"]:
            print("來源", part["source"]["reference"], f"v{part['source']['version']}")
else:
    workbench, _ = call_api("/api/admin/workbench", cookie=cookie)
    draft = next((row for row in workbench["sources"]
                  if row["ticket_id"] == "T-104" and row["state"] == "draft"), None)
    if not draft:
        print("這筆草稿已發布，可改選客服 A 查詢新版。")
    elif action == "主管預覽":
        preview, _ = call_api(f"/api/admin/drafts/{draft['id']}/preview", {"question": question}, cookie)
        for label, parts in [("目前生效", preview["current"]), ("草稿", preview["proposed"])]:
            for part in parts:
                print(label, part["answer"])
    elif confirm_publish:
        updated, _ = call_api(f"/api/admin/drafts/{draft['id']}/publish",
                              {"revision": draft["revision"]}, cookie)
        print("發布完成", updated["reference"], f"v{updated['version']}")
    else:
        print("請勾選 confirm_publish 再執行這一格。")
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    output = parser.parse_args().output
    encoded = package_app()
    payload = "\n".join(encoded[i:i + 120] for i in range(0, len(encoded), 120))
    setup = SETUP.replace("__INTRA_ARCHIVE__", payload).replace(
        "__INTRA_PYTHON_VERSIONS__", repr(PYTHON_VERSIONS)
    )
    notebook = {
        "cells": [
            markdown("intra-intro", INTRO), code("intra-setup", setup),
            code("intra-server", START), code("intra-open", OPEN), code("intra-backup", BACKUP),
        ],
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
