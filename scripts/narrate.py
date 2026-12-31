"""Local, incremental proof narration using Yomi's existing MLX environment."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import tomllib
import traceback

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "narration"
CACHE = OUT / ".clips"
AUDIO = Path(os.environ["YOMI_ROOT"]) / "audio"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def spoken(text):
    text = re.sub(r"\bAlanyi\b", "ah LAN yee", text)
    return re.sub(r"\b([Bb])oathook(s?)\b", r"\1oat hook\2", text)


def passages(source):
    for block in re.split(r"\n\s*\n", source.strip()):
        text = " ".join(block.split())
        if text in ("***", "---", "* * *"):
            yield "", 1200
            continue
        heading = text.startswith("#")
        text = text.lstrip("# ").replace("*", "").translate(
            str.maketrans({"“": '"', "”": '"', "’": "'", "—": " — "}))
        text = " ".join(text.split())
        if not text:
            continue
        while len(text) > 230:
            ends = [m.start() for m in re.finditer(r'(?<=[.!?])["\']?\s+', text[:231])]
            cut = ends[-1] if ends and ends[-1] >= 40 else text.rfind(" ", 0, 231)
            if cut < 1:
                raise ValueError(f"Unbroken token near {text[:40]}")
            while text[cut] in "\"'":
                cut += 1
            yield text[:cut], 0
            text = text[cut:].strip()
        if text:
            yield text, 900 if heading else 80


class Reader:
    def __init__(self):
        from yomi_audio.config import load_config
        from yomi_audio.tts.chatterbox_turbo import Engine
        self.config = load_config(AUDIO)
        self.voice = tomllib.loads((AUDIO / "voices.toml").read_text())["narrator"]
        self.ref = AUDIO / self.voice["clips"]["neutral"]
        self.engine = Engine()
        pin = self.engine.fingerprint()
        if any(pin[k] != self.voice[k] for k in ("engine", "model", "revision")):
            raise ValueError("Yomi's narrator has changed. Check the engine and model pin.")
        self.key = digest([1, pin, self.voice["params"], self.config.voice,
                           self.config.sample_rate, hashlib.sha256(self.ref.read_bytes()).hexdigest()])

    def clip(self, text, key):
        from yomi_audio.tts.base import RenderJob
        from yomi_audio.voice import postprocess
        import soundfile as sf
        path = CACHE / (key + ".flac")
        if not path.exists():
            rate = self.config.sample_rate
            for attempt in range(3):
                job = RenderJob(text, "neutral", 0.5, int(key[:8], 16) + attempt,
                                self.voice, self.ref, None)
                pcm, sr = self.engine.render(job)
                audio = postprocess(pcm, sr, self.config)
                duration = len(audio) / rate
                if len(text.split()) / 6 < duration < 4 + len(text.split()) * 1.25:
                    break
            else:
                raise ValueError(f"Implausible duration for {text[:60]}")
            tmp = CACHE / "working.flac"
            sf.write(tmp, audio, rate)
            tmp.replace(path)
        return path


def build(reader, path, status=False, first_pass=False):
    mp3 = OUT / (path.stem + ".mp3")
    if first_pass and mp3.exists() and not status:
        print(path.stem, "existing recording retained")
        return
    source = path.read_text(encoding="utf-8-sig")
    chunks = [(text, digest([reader.key, spoken(text)]), pause) for text, pause in passages(source)]
    if not chunks or not chunks[0][0].startswith("Chapter "):
        raise ValueError(f"Missing heading in {path}")
    stamp = digest([1, chunks])
    record = mp3.with_suffix(".json")
    if mp3.exists() and mp3.stat().st_size and record.exists() and json.loads(record.read_text())["stamp"] == stamp:
        if status:
            print(path.stem, "current")
        return
    missing = {k for t, k, _ in chunks if t and not (CACHE / (k + ".flac")).exists()}
    print(path.stem, len(missing), "new passages")
    if status:
        return
    import soundfile as sf
    import numpy as np
    rate = reader.config.sample_rate
    cues = []
    with sf.SoundFile(OUT / ".working.wav", "w", rate, 1) as track:
        for i, (text, key, pause) in enumerate(chunks, 1):
            if text:
                clip = reader.clip(spoken(text), key)
                cues.append({"seconds": round(track.tell() / rate, 3), "text": text})
                track.write(sf.read(clip)[0])
            if pause:
                track.write(np.zeros(rate * pause // 1000))
            if i % 10 == 0 or i == 1:
                print(path.stem, i, "/", len(chunks))
    tmp = OUT / ".working.mp3"
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i",
                           OUT / ".working.wav", "-b:a", "96k", "-metadata",
                           "album=Paladin's Rise", "-metadata", "title=" + chunks[0][0],
                           "-metadata", "track=" + path.name[:2], tmp])
    print("ffmpeg exit", proc.returncode)
    proc.check_returncode()
    (OUT / ".working.wav").unlink()
    if not first_pass and path.read_text(encoding="utf-8-sig") != source:
        print("Edited during recording. Rechecking", path)
        return False
    work = OUT / ".working.json"
    work.write_text(json.dumps(dict(stamp=stamp, cues=cues), ensure_ascii=False, indent=2))
    tmp.replace(mp3)
    work.replace(record)
    print("Ready", mp3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapters", nargs="*", type=int, help="chapter numbers (default all)")
    parser.add_argument("--first-pass", action="store_true", help="Keep existing tracks and finish each new track from its starting text")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true")
    mode.add_argument("--status", action="store_true")
    args = parser.parse_args()
    paths = [ROOT / s for s in (ROOT / "filelist.txt").read_text().splitlines()
             if s and not Path(s).name.startswith("part")]
    by_number = {int(p.name[:2]): p for p in paths}
    if set(args.chapters) - by_number.keys():
        parser.error("Unknown chapter number")
    if args.chapters:
        paths = [by_number[n] for n in args.chapters]
    CACHE.mkdir(parents=True, exist_ok=True)
    lock = (OUT / ".lock").open("a")
    if not args.status:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Narrator already running. Use --status to check progress.")
    reader = Reader()
    seen = {}
    retry = {}
    while True:
        pending = []
        for p in paths:
            try:
                modified = p.stat().st_mtime_ns
            except FileNotFoundError:
                if not args.watch:
                    raise
                continue
            failed, until = retry.get(p, (None, 0))
            if modified != seen.get(p) and (modified != failed or time.monotonic() >= until):
                pending.append(p)
        if not pending:
            if not args.watch:
                break
            time.sleep(5)
            continue
        path = next((p for p in pending if p in seen), pending[0])
        before = path.stat().st_mtime_ns
        if args.watch and time.time() - path.stat().st_mtime < 5:
            time.sleep(5)
            continue
        try:
            if build(reader, path, args.status, args.first_pass) is not False:
                seen[path] = before
                retry.pop(path, None)
        except Exception:
            if not args.watch:
                raise
            traceback.print_exc()
            print("Failed", path.name, "Will retry after an edit or in 15 minutes.")
            retry[path] = before, time.monotonic() + 900


if __name__ == "__main__":
    main()
