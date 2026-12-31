#!/usr/bin/env python3
"""Measure whisper.cpp on two public-domain spoken-word recordings, sequentially.

Prerequisites: whisper-cli, ffmpeg, ffprobe and macOS. To reproduce the run:
python3 benchmark.py --workdir /tmp/whisper-bench --out results.json --download
Input preparation and model downloads are excluded from the wall-clock timer.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import platform
import re
import statistics
import subprocess
import time

SAMPLES = {
    "tell-tale-heart": {
        "title": "The Tell-Tale Heart", "reader": "TimoleonWash",
        "url": "https://www.archive.org/download/miscellaneouspoe_1501_librivox/miscellaneouspoe_05_poe_128kb.mp3",
        "source": "https://librivox.org/8892", "language": "en",
    },
    "raven": {
        "title": "The Raven", "reader": "Roseanne Hoffman",
        "url": "https://www.archive.org/download/miscellaneouspoe_1501_librivox/miscellaneouspoe_12_poe_128kb.mp3",
        "source": "https://librivox.org/8892", "language": "en",
    },
}
MODELS = {
    name: f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-{name}.bin"
    for name in ("base.en", "small.en")
}


def command(*args):
    return subprocess.check_output(args, stderr=subprocess.STDOUT, text=True).strip()


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def fetch(path, url, download):
    if path.exists():
        return
    if not download:
        raise SystemExit(f"Missing {path}; use --download to retrieve the source file")
    partial = path.with_suffix(path.suffix + ".part")
    subprocess.run(["curl", "-fsSL", "--retry", "2", url, "-o", str(partial)], check=True)
    partial.replace(path)


def duration(path):
    return float(command("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)))


def machine():
    report = json.loads(command("system_profiler", "SPHardwareDataType", "-json"))["SPHardwareDataType"][0]
    return {"model": report.get("machine_name"), "identifier": report.get("machine_model"),
            "chip": report.get("chip_type"), "memory": report.get("physical_memory"),
            "cores": report.get("number_processors"), "os": platform.mac_ver()[0], "arch": platform.machine()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least one")
    work = args.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    result = {"schema": "modelmarket.whisper-benchmark/1", "started_at": stamp, "hardware": machine(),
              "whisper_cli": command("whisper-cli", "--version"), "ffmpeg": command("ffmpeg", "-version").splitlines()[0],
              "settings": {"threads": 4, "processors": 1, "language": "en", "gpu": "default (Metal)",
                           "repeats_per_sample": args.repeats, "audio_format": "mono 16 kHz PCM s16le WAV",
                           "timed_scope": "new whisper-cli process, including model load and transcript JSON output; excludes download and audio conversion"},
              "samples": {}, "models": {}, "runs": [], "summary": {}}
    for key, spec in SAMPLES.items():
        mp3 = work / f"{key}.mp3"
        wav = work / f"{key}.wav"
        fetch(mp3, spec["url"], args.download)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True)
        result["samples"][key] = dict(spec, audio_seconds=duration(wav), mp3_sha256=digest(mp3), wav_sha256=digest(wav))
    for model, url in MODELS.items():
        path = work / f"ggml-{model}.bin"
        fetch(path, url, args.download)
        result["models"][model] = {"url": url, "sha256": digest(path), "bytes": path.stat().st_size}
    for repeat in range(1, args.repeats + 1):
        for model in MODELS:
            for key, sample in result["samples"].items():
                prefix = work / f"{model}-{key}-{repeat}"
                args_run = ["whisper-cli", "-m", str(work / f"ggml-{model}.bin"), "-f", str(work / f"{key}.wav"),
                            "-t", "4", "-p", "1", "-l", "en", "-oj", "-of", str(prefix)]
                print(f"Running {model} / {key} / {repeat}", flush=True)
                start = time.perf_counter()
                # Fixed executable and flags; workdir-derived paths are absolute argv values, without a shell.
                proc = subprocess.run(args_run, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False)  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args
                elapsed = time.perf_counter() - start
                log = proc.stderr
                Path(str(prefix) + ".stderr.txt").write_text(log)
                if proc.returncode:
                    raise RuntimeError(f"whisper-cli failed ({proc.returncode}): {log[-1500:]}")
                transcript = json.loads(Path(str(prefix) + ".json").read_text())
                segments = transcript.get("transcription", [])
                words = sum(len(segment.get("text", "").split()) for segment in segments)
                if not segments or not words:
                    raise RuntimeError(f"Whisper produced no transcript for {key}")
                backend_lines = [line.strip() for line in log.splitlines() if re.search(r"Metal|metal|GPU|gpu|backend", line)]
                rate = sample["audio_seconds"] / elapsed
                row = {"model": model, "sample": key, "repeat": repeat, "audio_seconds": sample["audio_seconds"],
                       "elapsed_seconds": elapsed, "audio_hours_per_wall_hour": rate,
                       "segments": len(segments), "word_count": words,
                       "backend_evidence": backend_lines[:12] + [line for line in backend_lines if "found GPU device" in line or "picking default device" in line], "exit_code": proc.returncode}
                result["runs"].append(row)
                print(f"  {sample['audio_seconds']:.2f} s audio / {elapsed:.2f} s elapsed = {rate:.2f}x", flush=True)
                args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    for model in MODELS:
        rates = [row["audio_hours_per_wall_hour"] for row in result["runs"] if row["model"] == model]
        result["summary"][model] = {"median": statistics.median(rates), "min": min(rates), "max": max(rates), "runs": len(rates)}
    result["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result["summary"], indent=2), flush=True)


if __name__ == "__main__":
    main()
