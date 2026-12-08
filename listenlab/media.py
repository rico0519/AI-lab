import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

from . import config
from .search import TO_TRADITIONAL

SAMPLE_RATE = 16_000


def model_files():
    folder = config.MODELS / f"sherpa-onnx-whisper-{config.WHISPER_MODEL}"
    stem = config.WHISPER_MODEL
    quantized = [
        folder / f"{stem}-encoder.int8.onnx",
        folder / f"{stem}-decoder.int8.onnx",
    ]
    original = [folder / f"{stem}-encoder.onnx", folder / f"{stem}-decoder.onnx"]
    weights = quantized if all(path.is_file() for path in quantized) else original
    return (*weights, folder / f"{stem}-tokens.txt")


def asr_ready():
    return all(path.is_file() for path in model_files()) and shutil.which("ffmpeg") is not None


def ffmpeg(*args, error):
    if not shutil.which("ffmpeg"):
        raise ValueError("找不到 FFmpeg。請依 README 安裝 FFmpeg。")
    process = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
        capture_output=True,
        timeout=300,
        check=False,
    )
    if process.returncode:
        raise ValueError(error)


def prepare_audio(source: Path, folder: Path):
    wav = folder / "working.wav"
    ffmpeg(
        "-protocol_whitelist", "file", "-format_whitelist", "wav,mp3,mov,ogg,flac,matroska,webm",
        "-i", source, "-map", "0:a:0", "-t", config.MAX_SECONDS + 1,
        "-vn", "-ac", 1, "-ar", SAMPLE_RATE, "-c:a", "pcm_s16le", wav,
        error="音檔無法解碼。請確認檔案含有效的音軌。",
    )
    with wave.open(str(wav), "rb") as media:
        frames = media.getnframes()
        if frames > config.MAX_SECONDS * SAMPLE_RATE:
            raise ValueError("錄音長度超過 120 分鐘。")
        if frames < SAMPLE_RATE:
            raise ValueError("音軌不足一秒。")
        samples = np.frombuffer(media.readframes(frames), dtype="<i2").astype(np.float32) / 32768
    temporary_mp3 = folder / "working.mp3"
    ffmpeg(
        "-i", wav, "-c:a", "libmp3lame", "-b:a", "48k", temporary_mp3,
        error="無法建立瀏覽器播放用音訊。",
    )
    temporary_mp3.replace(folder / "audio.mp3")
    return samples, round(frames * 1000 / SAMPLE_RATE)


def windows(samples):
    # Seek a low-energy break close to 15 seconds. Every window stays within Whisper's limit.
    cursor = 0
    unit = SAMPLE_RATE // 10
    while len(samples) - cursor > 18 * SAMPLE_RATE:
        first = cursor + 11 * SAMPLE_RATE
        last = cursor + 17 * SAMPLE_RATE
        candidates = range(first, last, unit)
        cutoff = min(candidates, key=lambda point: np.mean(samples[point:point + unit] ** 2))
        yield cursor, cutoff
        cursor = cutoff
    if cursor < len(samples):
        yield cursor, len(samples)


def transcribe(samples, language, progress):
    if not asr_ready():
        raise ValueError("Whisper 模型或 FFmpeg 尚未就緒。請依 README 完成模型設定。")
    import sherpa_onnx

    encoder, decoder, tokens = model_files()
    recognizer = sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=str(encoder),
        decoder=str(decoder),
        tokens=str(tokens),
        num_threads=config.ASR_THREADS,
        language="" if language == "auto" else language,
        task="transcribe",
    )
    entries = []
    intervals = list(windows(samples))
    for index, (start, end) in enumerate(intervals, start=1):
        clip = samples[start:end]
        if float(np.max(np.abs(clip))) > 0.015:
            stream = recognizer.create_stream()
            stream.accept_waveform(SAMPLE_RATE, clip)
            recognizer.decode_stream(stream)
            text = TO_TRADITIONAL.convert(stream.result.text.strip())
            if text:
                entries.append((round(start * 1000 / SAMPLE_RATE), round(end * 1000 / SAMPLE_RATE), text))
        progress(15 + round(index / len(intervals) * 75))
    if not entries:
        raise ValueError("沒有辨識到可供搜尋的語音。請檢查音量和錄音內容。")
    return entries
