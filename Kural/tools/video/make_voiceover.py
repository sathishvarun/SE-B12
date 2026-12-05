"""Build the voiced 'How to use Kural' tour videos (English, Tamil, Hindi) with OpenAI text-to-speech.

Runs on your computer (needs internet + OPENAI_API_KEY in .env). start.sh runs it automatically once.
    python tools/video/make_voiceover.py            # all languages that are missing
    python tools/video/make_voiceover.py ta --force # rebuild Tamil

Want a human voice instead? Record each line yourself and save it as
web/assets/tour/<lang>/voice_override/NN.mp3 (NN = scene number, 00..16). Your recording is used instead of TTS.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from narration import LANGS, SCENES  # noqa: E402

TOUR = ROOT / "web" / "assets" / "tour"
STATE = TOUR / "voiced.json"


def env(key: str, default: str = "") -> str:
    if os.getenv(key):
        return os.environ[key]
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return default


def ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return "ffmpeg"


FF = ffmpeg()


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([FF, "-hide_banner", "-y", *args], capture_output=True, text=True)


def duration(path: Path) -> float:
    out = subprocess.run([FF, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", out)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def tts(client, text: str, lang: str, out: Path) -> None:
    model = env("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
    cfg = LANGS[lang]
    try:
        resp = client.audio.speech.create(model=model, voice=cfg["voice"], input=text, instructions=cfg["style"],
                                          response_format="mp3")
    except Exception:  # noqa: BLE001  (older accounts: fall back to tts-1, which has no style instructions)
        resp = client.audio.speech.create(model="tts-1-hd", voice="nova", input=text, response_format="mp3")
    out.write_bytes(resp.content)


def fake_tts(text: str, out: Path) -> None:  # used by tests only (no internet, no key)
    secs = max(2.0, len(text) / 15)
    run(["-f", "lavfi", "-i", f"sine=frequency=330:duration={secs}", "-q:a", "6", str(out)])


def build(lang: str, client, force: bool, fake: bool) -> Path:
    still_dir = TOUR / lang
    meta = json.loads((still_dir / "scenes.json").read_text())
    voice_dir, over_dir, parts_dir = still_dir / "voice", still_dir / "voice_override", still_dir / "parts"
    for d in (voice_dir, parts_dir):
        d.mkdir(exist_ok=True)
    lines = {k: v[lang] for k, v in SCENES}
    parts = []
    for i, sc in enumerate(meta):
        title, line = lines[sc["name"]]
        tag = hashlib.sha1(f"{lang}|{line}|{LANGS[lang]['voice']}".encode()).hexdigest()[:10]
        audio = over_dir / f"{i:02d}.mp3"
        if not audio.exists():
            audio = voice_dir / f"{i:02d}-{tag}.mp3"
            if force or not audio.exists():
                print(f"  [{lang}] voice {i + 1}/{len(meta)}: {title}", flush=True)
                fake_tts(line, audio) if fake else tts(client, line, lang, audio)
        a = duration(audio)
        d = round(max(3.0, a + 1.1), 2)
        part = parts_dir / f"{i:02d}.mp4"
        tmp = parts_dir / f"{i:02d}.tmp.mp4"
        r = run(["-loop", "1", "-framerate", "30", "-i", str(still_dir / sc["file"]), "-i", str(audio),
                 "-filter_complex",
                 f"[0:v]scale=1920:1080,format=yuv420p,fade=t=in:st=0:d=0.3,fade=t=out:st={d - 0.3}:d=0.3[v];"
                 f"[1:a]aresample=44100,adelay=450|450,apad,atrim=0:{d},afade=t=out:st={d - 0.25}:d=0.25[a]",
                 "-map", "[v]", "-map", "[a]", "-t", str(d), "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ac", "2", str(tmp)])
        if r.returncode != 0:
            raise SystemExit(f"ffmpeg failed on scene {i}: {r.stderr[-400:]}")
        tmp.replace(part)
        parts.append(part)
    lst = parts_dir / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    final = ROOT / "web" / "assets" / f"kural-tour-{lang}.mp4"
    tmp = final.with_name(final.stem + ".tmp.mp4")
    r = run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(tmp)])
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg concat failed: {r.stderr[-400:]}")
    tmp.replace(final)
    return final


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force, fake = "--force" in sys.argv, "--fake" in sys.argv
    rebuild = "--rebuild" in sys.argv  # new screenshots, same recorded voice (no API calls for cached lines)
    langs = args or list(LANGS)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    todo = [l for l in langs if force or rebuild or not state.get(l)]
    if not todo:
        print("Voice-over videos are already built:", ", ".join(langs))
        return
    client = None
    if not fake:
        key = env("OPENAI_API_KEY")
        if not key:
            raise SystemExit("OPENAI_API_KEY is empty in .env — add it to build the voice-over.")
        from openai import OpenAI
        client = OpenAI(api_key=key)
    for lang in todo:
        print(f"Building the {LANGS[lang]['name']} voice-over video...", flush=True)
        out = build(lang, client, force, fake)
        state[lang] = not fake
        STATE.write_text(json.dumps(state, indent=1))
        print(f"  done: {out.relative_to(ROOT)} ({duration(out):.0f} s)", flush=True)


if __name__ == "__main__":
    main()
