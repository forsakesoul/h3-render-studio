"""Check the encoded video's narration and subtitles against the repository inputs."""

from array import array
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
import sys
import wave

from PIL import Image

from build import FPS, HERE, OPENING, stamp


def output(*args):
    return subprocess.check_output(args)


def envelope(raw, rate):
    samples = array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    window = rate // 100
    return [
        math.sqrt(sum(v * v for v in samples[i : i + window]) / window)
        for i in range(0, len(samples) - window + 1, window)
    ]


def verify(movie):
    info = json.loads(
        output("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(movie))
    )
    video, audio = info["streams"]
    assert (
        video["codec_name"],
        video["width"],
        video["height"],
        video["avg_frame_rate"],
        audio["codec_name"],
        audio["tags"]["language"],
    ) == ("h264", 1920, 1080, "24/1", "aac", "eng")
    output("ffmpeg", "-v", "error", "-xerror", "-i", str(movie), "-f", "null", "-")
    rate = 24000
    track = envelope(output("ffmpeg", "-v", "error", "-i", str(movie), "-vn", "-ar",
                            str(rate), "-ac", "1", "-f", "s16le", "-"), rate)
    start = OPENING
    cues = []
    for i, scene in enumerate(json.loads((HERE / "scenes.json").read_text()), 1):
        with wave.open(str(HERE / "voice" / (scene["id"] + ".wav"))) as src:
            assert (src.getnchannels(), src.getsampwidth()) == (1, 2)
            assert src.getframerate() == rate
            duration = src.getnframes() / rate
            reference = envelope(src.readframes(src.getnframes()), rate)
        cue = start + 0.25
        # Find the acoustic onset independently of AAC encoder priming and frame rounding.
        first = round(cue * 100)
        matches = []
        for offset in range(-10, 11):
            pos = first + offset
            actual = track[pos:pos + len(reference)]
            norm = math.sqrt(sum(a*a for a in reference) * sum(b*b for b in actual))
            matches.append((sum(a*b for a,b in zip(reference,actual)) / norm if norm else 0, offset))
        score, offset = max(matches)
        assert score > .95 and abs(offset)/100 <= 1/FPS, (scene["id"], "voice alignment", score, offset)
        png = output(
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(cue + duration / 2),
            "-i",
            str(movie),
            "-frames:v",
            "1",
            "-vf",
            "scale=480:270",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-",
        )
        band = Image.open(BytesIO(png)).convert("L").crop((15, 210, 465, 257))
        assert sum(band.histogram()[:65]) > 550, (scene["id"], "missing caption band")
        line = scene["line"].replace("H three", "H3")
        cues.append(f"{i}\n{stamp(cue)} --> {stamp(cue + duration)}\n{line}\n\n")
        start += max(scene["seconds"], math.ceil((duration + 0.5) * FPS) / FPS)
        print(f"{scene['id']}: narration similarity {score:.3f}, offset {10 * offset} ms")
    assert abs(float(video["duration"]) - (start + 1)) <= 2 / FPS
    assert movie.with_suffix(".srt").read_text() == "".join(cues).rstrip() + "\n"


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
