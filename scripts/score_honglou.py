"""重制《红楼梦》真实古琴原声配乐与信号音。

采用 Wikimedia Commons 开源/公版真实古琴演奏录音，经 FFmpeg 降噪、温暖木厅混响、
无缝循环交叉淡入淡出与电影级响度母带处理（每首控制于 1.15 MB 以内，确保单文件离线 HTML 完整内嵌）。

音源署名：
- 芙蓉过雨（garden）：古琴《醉渔唱晚》 — Charlie Huang, CC BY-SA 3.0
- 寒渡辞灯（parting）：古琴《阳关三叠》 — Charlie Huang, CC BY-SA 3.0
- 青埂余音（finale）：古琴《平沙落雁》 — Wikimedia Commons, CC BY 2.5
- 分岔/转折/终局信号音（fork / turn / end）：古琴《泛音》《凄凉调》 — Charlie Huang, Public Domain

运行：python scripts/score_honglou.py
"""

from __future__ import annotations

import os
import subprocess
import urllib.request
from pathlib import Path

THEATER = Path(__file__).resolve().parents[1] / "webapp" / "static" / "theater"
CACHE_DIR = Path(os.environ.get("TEMP", ".")) / "taijianicu_guqin_raw"

SOURCES = {
    "zuiyu": "https://upload.wikimedia.org/wikipedia/commons/5/52/Guqin-Zuiyu_Changwan.ogg",
    "yangguan": "https://upload.wikimedia.org/wikipedia/commons/6/60/Guqin-Yangguan_Sandie.ogg",
    "pingsha": "https://upload.wikimedia.org/wikipedia/commons/5/5a/Pingsha_Luoyan.ogg",
    "fanyin": "https://upload.wikimedia.org/wikipedia/commons/6/66/Fanyin.ogg",
    "qiliang": "https://upload.wikimedia.org/wikipedia/commons/1/1e/Qiliang_diao.ogg",
}

BGM_SPECS = [
    ("garden", "芙蓉过雨（古琴·醉渔唱晚）", "zuiyu", 2.0, 76.0),
    ("parting", "寒渡辞灯（古琴·阳关三叠）", "yangguan", 1.5, 76.0),
    ("finale", "青埂余音（古琴·平沙落雁）", "pingsha", 2.0, 76.0),
]

SIGNAL_SPECS = [
    ("fork", "未落子", "fanyin", 0.3, 3.2),
    ("turn", "挑灯", "fanyin", 4.2, 2.6),
    ("end", "掩卷", "qiliang", 0.5, 4.4),
]


def find_ffmpeg() -> str:
    env_bin = os.environ.get("FFMPEG_BINARY")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def fetch_raw(name: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{name}.ogg"
    if not path.is_file() or path.stat().st_size < 10_000:
        req = urllib.request.Request(
            SOURCES[name],
            headers={"User-Agent": "TaiJianICU/0.4 (https://github.com/lusipad/TaiJianICU)"},
        )
        path.write_bytes(urllib.request.urlopen(req, timeout=30).read())
    return path


def master_all() -> None:
    ffmpeg = find_ffmpeg()
    xfade = 4.0
    for key, title, src_key, start, dur in BGM_SPECS:
        src = fetch_raw(src_key)
        out_mp3 = THEATER / f"hl-music-{key}.mp3"
        total = dur + xfade
        fc = (
            f"[0:a]atrim=start={start}:duration={total},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates=44100:channel_layouts=stereo,"
            f"highpass=f=55,lowpass=f=11500,"
            f"equalizer=f=240:t=q:w=1.2:g=1.5,equalizer=f=3200:t=q:w=1.4:g=-1.5,"
            f"acompressor=threshold=-24dB:ratio=2.5:attack=25:release=350:makeup=3,"
            f"aecho=0.82:0.75:48|82:0.18|0.12,"
            f"loudnorm=I=-18:TP=-1.5:LRA=9,"
            f"asplit=2[main][tail];"
            f"[main]atrim=start=0:duration={dur},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={xfade}:curve=qsin,afade=t=out:st={dur - xfade}:d={xfade}:curve=qsin[m];"
            f"[tail]atrim=start={dur}:duration={xfade},asetpts=PTS-STARTPTS,"
            f"afade=t=out:st=0:d={xfade}:curve=qsin[t0];"
            f"[m][t0]amix=inputs=2:duration=first:normalize=0[out]"
        )
        subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error", "-i", str(src),
                "-filter_complex", fc, "-map", "[out]",
                "-c:a", "libmp3lame", "-b:a", "112k",
                "-metadata", f"title={title}",
                str(out_mp3),
            ],
            check=True,
        )
        print(f"{title}  {dur:.1f}s  {out_mp3.stat().st_size:,} bytes")

    for key, title, src_key, start, dur in SIGNAL_SPECS:
        src = fetch_raw(src_key)
        out_mp3 = THEATER / f"hl-signal-{key}.mp3"
        fc = (
            f"[0:a]atrim=start={start}:duration={dur},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates=44100:channel_layouts=stereo,"
            f"highpass=f=65,lowpass=f=12000,"
            f"aecho=0.85:0.8:42|76:0.22|0.14,"
            f"afade=t=in:st=0:d=0.12,afade=t=out:st={dur - 0.9:.2f}:d=0.9,"
            f"loudnorm=I=-18:TP=-1.5:LRA=8[out]"
        )
        subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error", "-i", str(src),
                "-filter_complex", fc, "-map", "[out]",
                "-c:a", "libmp3lame", "-b:a", "112k",
                "-metadata", f"title={title}",
                str(out_mp3),
            ],
            check=True,
        )
        print(f"{title}  {dur:.1f}s  {out_mp3.stat().st_size:,} bytes")


if __name__ == "__main__":
    master_all()
