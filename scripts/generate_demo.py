"""Rebuild the synthetic audio fixture from its original Traditional Chinese text."""

import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import sherpa_onnx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from listenlab import config
from listenlab.search import TO_SIMPLIFIED

DEMO = config.ROOT / "demo"


def load_voice():
    folder = config.MODELS / "vits-melo-tts-zh_en"
    if not (folder / "model.onnx").is_file():
        raise SystemExit("Run python scripts/download_models.py --with-demo-voice first.")
    voice = sherpa_onnx.OfflineTtsVitsModelConfig(
        model=str(folder / "model.onnx"),
        lexicon=str(folder / "lexicon.txt"),
        tokens=str(folder / "tokens.txt"),
        dict_dir=str(folder / "dict"),
    )
    return sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(vits=voice, num_threads=2),
        rule_fsts=",".join(str(folder / name) for name in ("date.fst", "number.fst", "phone.fst")),
    ))


def generate_recording(tts, lecture, directory):
    rate = tts.sample_rate
    samples = [np.zeros(round(rate * 0.65), dtype=np.float32)]
    cursor = len(samples[0])
    for segment in lecture["segments"]:
        generated = tts.generate(TO_SIMPLIFIED.convert(segment["text"]), sid=0, speed=1.0)
        voice = np.asarray(generated.samples, dtype=np.float32)
        if not len(voice):
            raise RuntimeError(f"TTS produced no samples for {segment['key']}")
        segment["start_ms"] = round(cursor * 1000 / rate)
        samples.append(voice)
        cursor += len(voice)
        segment["end_ms"] = round(cursor * 1000 / rate)
        silence = np.zeros(round(rate * 0.8), dtype=np.float32)
        samples.append(silence)
        cursor += len(silence)
    lecture["duration_ms"] = round(cursor * 1000 / rate)
    wav = directory / "voice.wav"
    with wave.open(str(wav), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        values = np.concatenate(samples)
        file.writeframes((np.clip(values, -1, 1) * 32767).astype("<i2").tobytes())
    subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i",
         str(wav), "-c:a", "libmp3lame", "-b:a", "48k", str(directory / lecture["file"])],
        check=True,
    )


def main():
    manifest = json.loads((DEMO / "lectures.json").read_text(encoding="utf-8"))
    tts = load_voice()
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        for lecture in manifest["lectures"]:
            generate_recording(tts, lecture, directory)
        for lecture in manifest["lectures"]:
            shutil.copyfile(directory / lecture["file"], DEMO / lecture["file"])
    (DEMO / "lectures.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
