"""Download upstream model assets and verify their pinned archive digests."""

import argparse
import hashlib
import shutil
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from listenlab import config

RELEASES = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
ARCHIVES = {
    "sherpa-onnx-whisper-small": (
        "asr-models",
        "486a46afbb7ba798507190ffe02fea2dd726049af212e774537efac6afb210a6",
        ("small-encoder.int8.onnx", "small-decoder.int8.onnx", "small-tokens.txt"),
    ),
    "sherpa-onnx-whisper-tiny": (
        "asr-models",
        "c46116994e539aa165266d96b325252728429c12535eb9d8b6a2b10f129e66b1",
        ("tiny-encoder.int8.onnx", "tiny-decoder.int8.onnx", "tiny-tokens.txt"),
    ),
    "vits-melo-tts-zh_en": (
        "tts-models",
        "e58351ed7149f290a54534538badd4077cdbe6fddc964b24d0bee870415d1514",
        ("model.onnx", "tokens.txt", "lexicon.txt", "dict/jieba.dict.utf8"),
    ),
}


def install(name, existing=None):
    release, expected, required = ARCHIVES[name]
    destination = config.MODELS / name
    if all((destination / file).is_file() for file in required):
        print(f"Already installed: {destination}")
        return
    config.MODELS.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=config.MODELS) as scratch:
        stage = Path(scratch)
        archive = stage / (name + ".tar.bz2")
        if existing:
            shutil.copyfile(existing / archive.name, archive)
        else:
            with urlopen(f"{RELEASES}/{release}/{archive.name}", timeout=45) as response:
                with archive.open("wb") as output:
                    shutil.copyfileobj(response, output)
        with archive.open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != expected:
            raise SystemExit(f"SHA-256 mismatch for {archive.name}: {actual}")
        with tarfile.open(archive) as bundle:
            members = [
                item for item in bundle.getmembers()
                if item.name.startswith(name + "/")
                and (item.name[len(name) + 1:] in required or release == "tts-models")
            ]
            bundle.extractall(stage, members=members, filter="data")
        if not all((stage / name / file).is_file() for file in required):
            raise SystemExit(f"Incomplete model archive: {archive.name}")
        if destination.exists():
            raise SystemExit(f"Model folder already exists but is incomplete: {destination}")
        (stage / name).replace(destination)
        print(f"Installed and verified: {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asr", choices=("small", "tiny"), default=config.WHISPER_MODEL)
    parser.add_argument("--with-demo-voice", action="store_true")
    parser.add_argument("--archives", type=Path, help="Optional directory containing predownloaded archives")
    args = parser.parse_args()
    install(f"sherpa-onnx-whisper-{args.asr}", args.archives)
    if args.with_demo_voice:
        install("vits-melo-tts-zh_en", args.archives)
