"""重制《红楼梦》原创配乐。运行 python scripts/score_honglou.py，需本机 FFmpeg。"""

import os
import subprocess
from pathlib import Path

import numpy as np

RATE = 32000
THEATER = Path(__file__).resolve().parents[1] / "webapp" / "static" / "theater"

# 声部依次为琴低弦、拨弦旋律、箫、磬。每格八分音符，点为延音，短横换气，大写高八度。
SCORES = {
    "garden": ("芙蓉过雨", 0.44, """
        c..g..D.|a..e..A.   e..G.A.G|e.d.c..d   ........|........
        g..d..G.|c..g..C.   a.c.....|....d.c.   G..A.C..|A.G.e..-
        e..a..E.|a..e..A.   d..e..G.|A.C..AG.   ........|........
        d..a..D.|g..d..G.   a.d.....|...a.g..   e.G.AG..|d....-..
        c...g...|d...a...   c..e.G..|dG.A.G..   ........|....e.G.
        a...e...|e...b...   ...a..e.|G.e.d...   A..C.DC.|A.G...-.
        a..e..A.|d..a..D.   e.A..CA.|G.d.deG.   ........|........
        g....D..|c..g....   g.....d.|e....a..   D..C.A..|G...e..-
        c..g..D.|a..e..A.   e..G.A.G|e.d.c..d   ........|........
        g..d..G.|c...G...   g.a.d...|c.......   G..e.d..|c....-..
    """),
    "parting": ("寒渡辞灯", 0.52, """
        e..b..|d..a..   b..d.e|a.....   ......|......
        g..d..|e....b   g.b...|e.....   ..G.e.|d.b..-
        a..e..|g...d.   a..b..|d...b.   e..d.b|a....-
        b..d..|e.....   g.a.b.|e.....   ......|......
        e..b..|g..d..   ......|b...d.   B..Ae.|G..A..
        d..a..|b....d   a...b.|g.....   D..B.A|G....-
        a..e..|g..d..   A..Ge.|d.b.a.   ......|......
        b..d..|e....b   g..b..|e.....   d..e..|b...-.
        g..d..|d..a..   b.d.e.|A..G..   ......|......
        a..e..|b..d..   e.....|b...d.   A..B.A|G..e.-
        e..b..|d..a..   b..d.e|a...d.   ......|......
        g..d..|e.....   g.b...|e.....   G..d.b|e..-..
    """),
    "finale": ("青埂余音", 0.48, """
        d...a...|g...d...   a.de..d.|b..a.g..   ........|........   d.......|........
        a...e...|d..a....   a...b...|d.......   e...G.A.|d....-..   ........|.....a..
        g..d..G.|a..e..A.   b..d.G..|A..B.A.G   ........|........   ........|........
        e...b...|d...a...   e....a..|d...a...   B..A.G.e|d.....-.   ........|d.......
        b..d....|g..d....   b.....b.|g...d...   G..B..A.|B.D..BA.   ........|........
        a..e..A.|d..a..D.   e.a.....|d.e...g.   G.e..d.e|d....-..   ........|....a...
        g...d...|d...a...   g.b.d..G|e.d.a...   ........|........   g.......|........
        e..b..E.|a...e...   b..d.e..|A.B.D...   ........|........   ........|........
        g..d....|a..e....   b...d...|...a..e.   D..B.A.G|A.G.e..-   ........|........
        d...a...|d.......   a.de..d.|a.......   ..G.e...|d...-...   d.......|a.......
    """),
}


# 分岔前收住乐句，落子后再回到本章配乐。
SIGNALS = {
    "fork": ("未落子", 0.28, "a.....-.....  ..e.d...-...  ............  ............"),
    "turn": ("挑灯", 0.23, "d..-......  .a.d..-...  ..........  ...g......"),
    "end": ("掩卷", 0.39, "g...d...-...  ..b....g.-..  ............  e.....g....."),
}


def note(rng, voice, hz, seconds):
    t = np.arange(round(seconds * RATE)) / RATE
    if voice == 3:
        # 磬的两道相近振型慢慢拍合，高次泛音先散。
        phase = 2 * np.pi * hz * t
        ring = np.sin(phase) + 0.51 * np.sin(1.002 * phase)
        ring += 0.32 * np.sin(2.76 * phase) * np.exp(-2 * t)
        ring += 0.16 * np.sin(5.37 * phase) * np.exp(-5 * t)
        return ring * np.exp(-1.5 * t) * (1 - np.exp(-120 * t))
    # 微小的起音滑动，长音后半拍才揉弦。
    bend = rng.uniform(-0.042, 0.012) * np.exp(-t * 13)
    vibrato = np.sin(2 * np.pi * rng.uniform(4.4, 5.4) * t) * np.minimum(t, 1)
    pitch = hz * (1 + bend + (0.005 if voice == 2 else 0.002) * vibrato)
    phase = np.cumsum(pitch) * (2 * np.pi / RATE)
    noise = rng.standard_normal(len(t))
    if voice == 2:
        breath = np.convolve(noise, np.ones(6) / 6, mode="same")
        tone = np.sin(phase) + 0.17 * np.sin(2 * phase) + 0.047 * np.sin(3 * phase)
        sound = (tone * (1 + 0.07 * vibrato) + 0.08 * breath) * (1 - np.exp(-t * 14))
        release = 0.16
    else:
        # 弦长、拨弦位置和丝弦高频衰减共同决定音色。
        position = rng.uniform(0.14, 0.24)
        sound = noise * 0.08 * np.exp(-t * 92)
        for k in range(1, 16):
            weight = np.sin(np.pi * k * position) / k**1.22
            decay = np.exp(-t * (0.64 + k * 0.29 + hz * 0.001))
            sound += weight * decay * np.sin(k * phase * (1 + k * k * 0.000014))
        sound *= 1 - np.exp(-t * 370)
        release = 0.24
    return sound * np.sin(np.clip((seconds - t) / release, 0, 1) * np.pi / 2) ** 2


def render(pulse, score):
    rng = np.random.default_rng(8120)
    rows = [line.split() for line in score.strip().splitlines()]
    parts = ["".join(part).replace("|", "") for part in zip(*rows, strict=True)]
    assert len(set(map(len, parts))) == 1
    mix = np.zeros((round(len(parts[0]) * pulse * RATE), 2))
    for voice, part in enumerate(parts):
        events = [(i, char) for i, char in enumerate(part + "-") if char != "."]
        for (i, char), (j, _) in zip(events, events[1:]):
            if char == "-":
                continue
            semitone = "g a bc d ef".index(char.lower()) + 12 * char.isupper()
            hz = 440 * 2 ** (((43, 55, 55, 67)[voice] + semitone - 69) / 12)
            length = (j - i) * pulse
            duration = length + (0.055 if voice == 2 else 0.56)
            sample = note(rng, voice, hz, 5 if voice == 3 else duration)
            start = round((i * pulse + rng.uniform(0.03, 0.07)) * RATE)
            velocity = (0.86, 1.0, 0.30, 0.13)[voice] * rng.uniform(0.8, 1.0)
            pan = (-0.27, 0.24, -0.08, 0.38)[voice]
            segment = mix[start : start + len(sample)]
            segment += sample[: len(segment), None] * velocity * np.sqrt([1 - pan, 1 + pan])

    # 短时木厅反射与渐弱的混响尾音。
    dry = np.fft.rfft(mix.mean(axis=1))
    for channel in mix.T:
        t = np.arange(RATE * 2) / RATE
        room = rng.standard_normal(len(t)) * np.exp(-3.0 * t) * (t > 0.033)
        room = np.convolve(room, np.ones(5), mode="same")
        wet = np.fft.irfft(dry * np.fft.rfft(room, n=len(channel)))
        channel += wet * (0.26 * channel.std() / wet.std())
    mix[: RATE // 50] *= np.linspace(0, 1, RATE // 50)[:, None]
    mix[-RATE:] *= np.linspace(1, 0, RATE)[:, None]
    return 0.69 * np.tanh(mix * (0.155 / mix.std()))


def write_tracks(prefix, tracks):
    for name, (title, pulse, score) in tracks.items():
        audio = render(pulse, score)
        path = THEATER / f"hl-{prefix}-{name}.mp3"
        subprocess.run(
            [
                os.environ.get("FFMPEG_BINARY", "ffmpeg"), "-loglevel", "error", "-y",
                "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0",
                "-codec:a", "libmp3lame", "-b:a", "112k", "-metadata", f"title={title}", str(path),
            ],
            input=audio.astype("<f4").tobytes(),
            check=True,
        )
        print(f"{title}  {len(audio) / RATE:.2f}s  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    write_tracks("music", SCORES)
    write_tracks("signal", SIGNALS)
