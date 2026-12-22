"""用 Microsoft Neural TTS（edge-tts）重制《红楼梦》互动电影人物配音。

用法：
    python scripts/voice_honglou.py --only focus
    python scripts/voice_honglou.py --only full
    python scripts/voice_honglou.py --only all
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

import edge_tts
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "webapp" / "static"
THEATER_DIR = STATIC_DIR / "theater"

SAMPLE_RATE = 48000
MIN_SEGMENT_MS = 560
SAME_SPEAKER_PAUSE_MS = 220
SWITCH_SPEAKER_PAUSE_MS = 340
TRAILING_PAD_MS = 180

# (voice, rate, pitch)
EXACT_CAST: dict[str, tuple[str, str, str]] = {
    "旁白": ("zh-CN-YunjianNeural", "-8%", "-4Hz"),
    "贾宝玉": ("zh-CN-YunxiNeural", "-7%", "+1Hz"),
    "林黛玉": ("zh-CN-XiaoxiaoNeural", "-11%", "+3Hz"),
    "薛宝钗": ("zh-CN-XiaoxiaoNeural", "-8%", "-5Hz"),
    "王熙凤": ("zh-CN-XiaoyiNeural", "+3%", "-4Hz"),
    "晴雯": ("zh-CN-XiaoyiNeural", "-4%", "+3Hz"),
    "紫鹃": ("zh-CN-XiaoyiNeural", "-7%", "-1Hz"),
    "花袭人": ("zh-CN-XiaoxiaoNeural", "-9%", "-1Hz"),
    "麝月": ("zh-CN-XiaoyiNeural", "-6%", "-1Hz"),
    "平儿": ("zh-CN-XiaoxiaoNeural", "-5%", "-2Hz"),
    "贾探春": ("zh-CN-XiaoyiNeural", "-2%", "-2Hz"),
    "贾迎春": ("zh-CN-XiaoxiaoNeural", "-13%", "-1Hz"),
    "贾惜春": ("zh-CN-XiaoxiaoNeural", "-10%", "+1Hz"),
    "史湘云": ("zh-CN-XiaoyiNeural", "+4%", "+2Hz"),
    "贾巧姐": ("zh-CN-XiaoyiNeural", "-2%", "+5Hz"),
    "妙玉": ("zh-CN-XiaoxiaoNeural", "-12%", "+2Hz"),
    "李纨": ("zh-CN-XiaoxiaoNeural", "-11%", "-4Hz"),
    "香菱": ("zh-CN-XiaoxiaoNeural", "-9%", "+2Hz"),
    "贾元春": ("zh-CN-XiaoxiaoNeural", "-12%", "-3Hz"),
    "秦可卿": ("zh-CN-XiaoxiaoNeural", "-11%", "+1Hz"),
    "警幻仙姑": ("zh-CN-XiaoxiaoNeural", "-12%", "+2Hz"),
    "贾母": ("zh-CN-XiaoxiaoNeural", "-14%", "-9Hz"),
    "王夫人": ("zh-CN-XiaoxiaoNeural", "-11%", "-6Hz"),
    "邢夫人": ("zh-CN-XiaoxiaoNeural", "-9%", "-6Hz"),
    "薛姨妈": ("zh-CN-XiaoxiaoNeural", "-10%", "-5Hz"),
    "尤氏": ("zh-CN-XiaoxiaoNeural", "-8%", "-4Hz"),
    "李婶娘": ("zh-CN-XiaoxiaoNeural", "-9%", "-5Hz"),
    "赵姨娘": ("zh-CN-XiaoyiNeural", "+2%", "-5Hz"),
    "夏金桂": ("zh-CN-XiaoyiNeural", "+3%", "-2Hz"),
    "刘姥姥": ("zh-CN-liaoning-XiaobeiNeural", "-6%", "-4Hz"),
    "王嬷嬷": ("zh-CN-XiaoxiaoNeural", "-11%", "-8Hz"),
    "金鸳鸯": ("zh-CN-XiaoxiaoNeural", "-6%", "-2Hz"),
    "莺儿": ("zh-CN-XiaoyiNeural", "-3%", "+3Hz"),
    "雪雁": ("zh-CN-XiaoyiNeural", "-4%", "+4Hz"),
    "小红": ("zh-CN-XiaoyiNeural", "-2%", "+1Hz"),
    "林红玉": ("zh-CN-XiaoyiNeural", "-2%", "+1Hz"),
    "芳官": ("zh-CN-XiaoyiNeural", "+0%", "+4Hz"),
    "茜雪": ("zh-CN-XiaoxiaoNeural", "-8%", "+1Hz"),
    "侍书": ("zh-CN-XiaoyiNeural", "-4%", "+0Hz"),
    "入画": ("zh-CN-XiaoxiaoNeural", "-9%", "+1Hz"),
    "绣橘": ("zh-CN-XiaoyiNeural", "-3%", "+2Hz"),
    "丰儿": ("zh-CN-XiaoyiNeural", "+0%", "+3Hz"),
    "彩屏": ("zh-CN-XiaoyiNeural", "-5%", "+1Hz"),
    "翠缕": ("zh-CN-XiaoyiNeural", "-1%", "+3Hz"),
    "琥珀": ("zh-CN-XiaoxiaoNeural", "-6%", "-1Hz"),
    "玉钏": ("zh-CN-XiaoyiNeural", "-5%", "+1Hz"),
    "秋纹": ("zh-CN-XiaoyiNeural", "-2%", "+2Hz"),
    "碧月": ("zh-CN-XiaoxiaoNeural", "-7%", "+1Hz"),
    "素云": ("zh-CN-XiaoxiaoNeural", "-8%", "+0Hz"),
    "宝蟾": ("zh-CN-XiaoyiNeural", "+1%", "+1Hz"),
    "文杏": ("zh-CN-XiaoyiNeural", "-5%", "+2Hz"),
    "贾政": ("zh-CN-YunyangNeural", "-9%", "-4Hz"),
    "贾赦": ("zh-CN-YunjianNeural", "-5%", "-5Hz"),
    "贾珍": ("zh-CN-YunjianNeural", "-4%", "-3Hz"),
    "贾琏": ("zh-CN-YunxiNeural", "-2%", "-3Hz"),
    "贾环": ("zh-CN-YunxiNeural", "+2%", "+4Hz"),
    "贾兰": ("zh-CN-YunxiaNeural", "-4%", "+1Hz"),
    "贾芸": ("zh-CN-YunxiNeural", "-4%", "-1Hz"),
    "贾芹": ("zh-CN-YunxiNeural", "+0%", "-2Hz"),
    "贾璜": ("zh-CN-YunyangNeural", "-6%", "-3Hz"),
    "贾敦": ("zh-CN-YunyangNeural", "-7%", "-3Hz"),
    "薛蟠": ("zh-CN-YunjianNeural", "+3%", "-2Hz"),
    "孙绍祖": ("zh-CN-YunjianNeural", "+1%", "-6Hz"),
    "北静王": ("zh-CN-YunxiNeural", "-8%", "-3Hz"),
    "蒋玉菡": ("zh-CN-YunxiNeural", "-6%", "+1Hz"),
    "神瑛侍者": ("zh-CN-YunxiNeural", "-9%", "+0Hz"),
    "空空道人": ("zh-CN-YunyangNeural", "-13%", "-5Hz"),
    "癞头和尚": ("zh-CN-YunjianNeural", "-12%", "-7Hz"),
    "跛足道人": ("zh-CN-YunjianNeural", "-13%", "-5Hz"),
    "慧忍": ("zh-CN-XiaoxiaoNeural", "-12%", "-3Hz"),
    "王太医": ("zh-CN-YunyangNeural", "-10%", "-5Hz"),
    "林之孝": ("zh-CN-YunyangNeural", "-7%", "-4Hz"),
    "赖大": ("zh-CN-YunjianNeural", "-6%", "-4Hz"),
    "茗烟": ("zh-CN-YunxiaNeural", "+2%", "+1Hz"),
    "兴儿": ("zh-CN-YunxiaNeural", "+3%", "+0Hz"),
    "板儿": ("zh-CN-YunxiaNeural", "+0%", "+3Hz"),
    "王仁": ("zh-CN-YunjianNeural", "+0%", "-3Hz"),
    "王善保": ("zh-CN-YunjianNeural", "-5%", "-5Hz"),
    "傅试": ("zh-CN-YunyangNeural", "-5%", "-3Hz"),
    "金彩": ("zh-CN-YunjianNeural", "-7%", "-4Hz"),
    "金文翔": ("zh-CN-YunyangNeural", "-5%", "-2Hz"),
    "戴良": ("zh-CN-YunjianNeural", "-7%", "-3Hz"),
    "钱华年": ("zh-CN-YunyangNeural", "-7%", "-4Hz"),
    "余贵": ("zh-CN-YunxiNeural", "-3%", "-2Hz"),
    "王短腿": ("zh-CN-YunjianNeural", "+0%", "-4Hz"),
}

_ELDER_FEMALE_KEYS = ("婆", "嬷", "妈妈", "老妇", "母亲", "大娘", "太太", "姥姥", "媒婆", "娘")
_ADULT_FEMALE_KEYS = ("媳妇", "嫂子", "娘子", "妇人", "家的", "厨娘", "船娘", "绣娘", "母女")
_YOUNG_FEMALE_KEYS = (
    "姑娘", "丫头", "小姐", "女孩", "女学生", "宫女", "小尼", "仙鬟", "小鬟",
    "女子", "孙女", "女儿", "芦花", "杏儿", "桃枝", "青儿", "麦穗", "臻儿", "小蝉", "小蒲", "满儿", "董四娘",
)
_BOY_KEYS = ("孩子", "牧童", "小厮", "小徒弟", "小师弟", "小棚匠", "拴住儿", "小幺", "吉祥儿", "同喜", "阿寿", "学生")
_ELDER_MALE_KEYS = ("老", "道人", "和尚", "太监", "内监", "苍头", "艄公", "掌柜", "朝奉", "先生")
_OFFICIAL_MALE_KEYS = ("主簿", "书办", "书吏", "主事", "司员", "同知", "胥吏", "经承", "账房", "管家", "管事", "庄头", "赞礼", "盐商")


def resolve_voice(speaker: str) -> tuple[str, str, str]:
    if speaker in EXACT_CAST:
        return EXACT_CAST[speaker]
    h = int(hashlib.md5(speaker.encode("utf-8")).hexdigest()[:6], 16)
    if any(k in speaker for k in _YOUNG_FEMALE_KEYS):
        voice = "zh-CN-XiaoyiNeural" if h % 2 == 0 else "zh-CN-XiaoxiaoNeural"
        return (voice, f"{(-4 + (h % 5)):+d}%", f"{(1 + (h % 4)):+d}Hz")
    if any(k in speaker for k in _ADULT_FEMALE_KEYS):
        voice = "zh-CN-XiaoxiaoNeural" if h % 2 == 0 else "zh-CN-XiaoyiNeural"
        return (voice, f"{(-7 + (h % 5)):+d}%", f"{(-6 + (h % 3)):+d}Hz")
    if any(k in speaker for k in _ELDER_FEMALE_KEYS):
        return ("zh-CN-XiaoxiaoNeural", f"{(-12 + (h % 4)):+d}%", f"{(-9 + (h % 3)):+d}Hz")
    if any(k in speaker for k in _BOY_KEYS):
        return ("zh-CN-YunxiaNeural", f"{(-3 + (h % 5)):+d}%", f"{(h % 3):+d}Hz")
    if any(k in speaker for k in _ELDER_MALE_KEYS):
        return ("zh-CN-YunjianNeural", f"{(-11 + (h % 4)):+d}%", f"{(-7 + (h % 3)):+d}Hz")
    if any(k in speaker for k in _OFFICIAL_MALE_KEYS):
        return ("zh-CN-YunyangNeural", f"{(-8 + (h % 4)):+d}%", f"{(-5 + (h % 3)):+d}Hz")
    # Default adult male / minor townsfolk
    voices = ("zh-CN-YunjianNeural", "zh-CN-YunxiNeural", "zh-CN-YunyangNeural")
    return (voices[h % len(voices)], f"{(-7 + (h % 6)):+d}%", f"{(-4 + (h % 4)):+d}Hz")


def find_ffmpeg() -> str:
    env_bin = os.environ.get("FFMPEG_BINARY")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def opus_duration_ms(ogg_path: Path) -> float:
    data = ogg_path.read_bytes()
    assert data[:4] == b"OggS", f"Invalid Ogg file: {ogg_path}"
    last_page = data.rfind(b"OggS")
    granule = struct.unpack_from("<Q", data, last_page + 6)[0]
    head_idx = data.index(b"OpusHead")
    pre_skip = struct.unpack_from("<H", data, head_idx + 10)[0]
    return (granule - pre_skip) / 48.0


def trim_pcm(samples: np.ndarray, threshold: float = 0.008) -> np.ndarray:
    if samples.size == 0:
        return samples
    # Frame-based energy trim with 25ms head / 45ms tail safety margin
    abs_s = np.abs(samples)
    idx = np.flatnonzero(abs_s > threshold)
    if idx.size == 0:
        return samples
    head = max(0, int(idx[0]) - int(0.025 * SAMPLE_RATE))
    tail = min(samples.size, int(idx[-1]) + int(0.045 * SAMPLE_RATE))
    return samples[head:tail]


def decode_mp3_to_pcm(ffmpeg: str, mp3_bytes: bytes) -> np.ndarray:
    proc = subprocess.run(
        [
            ffmpeg, "-loglevel", "error", "-f", "mp3", "-i", "pipe:0",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1",
        ],
        input=mp3_bytes,
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype="<i2").astype(np.float32) / 32768.0


def write_pcm_to_ogg(ffmpeg: str, samples: np.ndarray, out_ogg: Path) -> None:
    # Subtle warm room polish + peak-safe soft limiting without altering duration!
    rms = float(np.sqrt(np.mean(samples**2)) + 1e-8)
    target_rms = 0.145
    gain = min(3.2, target_rms / rms)
    scaled = np.tanh(samples * gain * 0.92) * 0.94
    pcm16 = np.clip(scaled * 32767.0, -32768, 32767).astype("<i2").tobytes()
    subprocess.run(
        [
            ffmpeg, "-y", "-loglevel", "error",
            "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0",
            "-af", "highpass=f=80,equalizer=f=220:t=q:w=1.2:g=1.2,equalizer=f=3200:t=q:w=1.5:g=1.0",
            "-c:a", "libopus", "-b:a", "40k", "-vbr", "on", "-ar", str(SAMPLE_RATE), "-ac", "1",
            str(out_ogg),
        ],
        input=pcm16,
        check=True,
    )


async def synth_line_cached(
    sem: asyncio.Semaphore,
    cache_dir: Path,
    voice: str,
    rate: str,
    pitch: str,
    text: str,
) -> Path:
    digest = hashlib.sha1(f"{voice}|{rate}|{pitch}|{text}".encode("utf-8")).hexdigest()
    mp3_path = cache_dir / f"{digest[:2]}" / f"{digest}.mp3"
    if mp3_path.is_file() and mp3_path.stat().st_size > 200:
        return mp3_path
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = mp3_path.with_suffix(".tmp")
    last_err: Exception | None = None
    for attempt in range(6):
        try:
            async with sem:
                comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch)
                await comm.save(str(tmp_path))
            if tmp_path.is_file() and tmp_path.stat().st_size > 200:
                tmp_path.replace(mp3_path)
                return mp3_path
            raise RuntimeError(f"Empty audio returned for: {text!r}")
        except Exception as exc:
            last_err = exc
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            await asyncio.sleep(min(8.0, 0.7 * (2**attempt)))
    raise RuntimeError(f"Failed TTS after retries for ({voice}, {text!r}): {last_err}")


def load_scripts(mode: str) -> list[tuple[str, str, dict[str, list[str]], Path]]:
    jobs: list[tuple[str, str, dict[str, list[str]], Path]] = []
    if mode in ("focus", "all"):
        lines = json.loads((STATIC_DIR / "honglou-focus.json").read_text(encoding="utf-8"))
        jobs.append(("focus", "spot-", lines, STATIC_DIR / "honglou-focus-audio.json"))
    if mode in ("full", "all"):
        lines: dict[str, list[str]] = {}
        for p in sorted(STATIC_DIR.glob("honglou-film-*.json")):
            if p.name != "honglou-film-audio.json":
                lines.update(json.loads(p.read_text(encoding="utf-8")))
        jobs.append(("full", "", lines, STATIC_DIR / "honglou-film-audio.json"))
    return jobs


async def run_generation(mode: str, cache_dir: Path, concurrency: int) -> None:
    ffmpeg = find_ffmpeg()
    jobs = load_scripts(mode)
    unique_items: dict[tuple[str, str, str, str], None] = {}
    for _, _, script, _ in jobs:
        for rows in script.values():
            for row in rows:
                speaker, text = row.split("|", 1)
                v, r, p = resolve_voice(speaker)
                unique_items[(v, r, p, text)] = None

    total_unique = len(unique_items)
    print(f"Synthesizing {total_unique} unique lines (concurrency={concurrency}, cache={cache_dir})...", flush=True)
    sem = asyncio.Semaphore(concurrency)
    t0 = time.monotonic()
    done = 0
    results: dict[tuple[str, str, str, str], Path] = {}

    async def worker(item: tuple[str, str, str, str]) -> None:
        nonlocal done
        path = await synth_line_cached(sem, cache_dir, *item)
        results[item] = path
        done += 1
        if done % 100 == 0 or done == total_unique:
            elapsed = time.monotonic() - t0
            rate_s = done / max(elapsed, 0.1)
            eta = (total_unique - done) / max(rate_s, 0.1)
            print(f"  TTS {done}/{total_unique} ({rate_s:.1f}/s, ETA {eta:.0f}s)", flush=True)

    await asyncio.gather(*(worker(item) for item in unique_items))

    # Assemble scene Ogg Opus tracks & exact timestamp maps
    for job_name, prefix, script, audio_json_path in jobs:
        t_job = time.monotonic()
        audio_map: dict[str, list[int]] = {}
        keys = list(script.keys())
        for idx, key in enumerate(keys, 1):
            rows = script[key]
            chunks: list[np.ndarray] = []
            marks: list[int] = [0]
            cursor_samples = 0
            for i, row in enumerate(rows):
                speaker, text = row.split("|", 1)
                v, r, p = resolve_voice(speaker)
                mp3_path = results[(v, r, p, text)]
                pcm = trim_pcm(decode_mp3_to_pcm(ffmpeg, mp3_path.read_bytes()))
                # Determine pause after this line
                if i < len(rows) - 1:
                    next_speaker = rows[i + 1].split("|", 1)[0]
                    pause_ms = SAME_SPEAKER_PAUSE_MS if next_speaker == speaker else SWITCH_SPEAKER_PAUSE_MS
                else:
                    pause_ms = TRAILING_PAD_MS
                seg_samples = pcm.size + int(pause_ms * SAMPLE_RATE / 1000)
                min_samples = int(MIN_SEGMENT_MS * SAMPLE_RATE / 1000)
                if seg_samples < min_samples:
                    pause_samples = min_samples - pcm.size
                else:
                    pause_samples = seg_samples - pcm.size
                chunks.append(pcm)
                if pause_samples > 0:
                    chunks.append(np.zeros(pause_samples, dtype=np.float32))
                cursor_samples += pcm.size + max(0, pause_samples)
                marks.append(round(cursor_samples * 1000 / SAMPLE_RATE))

            full_pcm = np.concatenate(chunks)
            out_ogg = THEATER_DIR / f"hl-voice-{prefix}{key.replace('@', '-')}.ogg"
            write_pcm_to_ogg(ffmpeg, full_pcm, out_ogg)

            # Calibrate final timestamp to exact Opus sample length (< 1ms error)
            actual_ms = round(opus_duration_ms(out_ogg))
            marks[-1] = actual_ms
            # Safety guard: enforce strictly > 500ms per row
            for i in range(len(marks) - 1):
                if marks[i + 1] <= marks[i] + 500:
                    marks[i + 1] = marks[i] + 510
            if marks[-1] != actual_ms:
                # Re-pad if clamping pushed last mark past actual_ms
                extra = int((marks[-1] - actual_ms + 40) * SAMPLE_RATE / 1000)
                full_pcm = np.concatenate([full_pcm, np.zeros(extra, dtype=np.float32)])
                write_pcm_to_ogg(ffmpeg, full_pcm, out_ogg)
                marks[-1] = round(opus_duration_ms(out_ogg))

            audio_map[key] = marks
            if idx % 100 == 0 or idx == len(keys):
                print(f"  [{job_name}] encoded {idx}/{len(keys)} scenes ({time.monotonic() - t_job:.1f}s)", flush=True)

        # Preserve original key order / clean compact formatting
        lines_out = ["{"]
        items = list(audio_map.items())
        for i, (k, v) in enumerate(items):
            comma = "," if i < len(items) - 1 else ""
            lines_out.append(f'  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v)}{comma}')
        lines_out.append("}")
        audio_json_path.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
        print(f"Wrote {audio_json_path} ({len(audio_map)} tracks)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("focus", "full", "all"), default="all")
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument(
        "--cache-dir",
        default=str(Path(os.environ.get("TEMP", ".")) / "taijianicu_edge_tts_cache"),
    )
    args = parser.parse_args()
    asyncio.run(run_generation(args.only, Path(args.cache_dir), args.concurrency))


if __name__ == "__main__":
    main()
