"""Build the English introduction in a fresh output directory."""

import argparse
from html import escape
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import wave

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from promo import HYPERFRAMES, render_promo

FPS = 24
OPENING = 1.5


def run(*args):
    subprocess.run(args, check=True)


def stamp(seconds):
    ms = round(seconds * 1000)
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    )


def visual(scene, project, length):
    name = scene["image"]
    if name == "gradient":
        run(
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "gradients=s=960x600:r=24:c0=0xeead54:c1=0x103960:seed=42:speed=0.015",
            "-t",
            str(length),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(project / "gradient.mp4"),
        )
        return ""
    filename = name + ".webp"
    shutil.copyfile(HERE / filename, project / filename)
    return f'<img class="visual" src="{filename}">'


def build(out):
    out.mkdir(parents=True, exist_ok=False)
    project = out / "scenes"
    project.mkdir()
    clips, cues = [], []
    at = 0
    for index, scene in enumerate(json.loads((HERE / "scenes.json").read_text()), 1):
        sid = scene["id"]
        name = sid + ".wav"
        shutil.copyfile(HERE / "voice" / name, project / name)
        with wave.open(str(project / name)) as audio:
            duration = audio.getnframes() / audio.getframerate()
        start = at + 0.25
        length = max(scene["seconds"], math.ceil((duration + 0.5) * FPS) / FPS)
        title = escape(scene["title"])
        line = scene["line"].replace("H three", "H3")
        frame = visual(scene, project, length)
        clips.append(f"""<section id="{sid}" class="clip scene" data-track-index="0" data-start="{at}" data-duration="{length}">
<header>H3 Studio</header><h1>{title}</h1><figure>{frame}</figure></section>
<audio id="voice-{sid}" class="clip" data-track-index="1" src="{name}" data-start="{start}" data-duration="{duration}"></audio>
<div id="caption-{sid}" class="clip caption" data-track-index="2" data-start="{start}" data-duration="{duration}"><span>{escape(line)}</span></div>""")
        if scene["image"] == "gradient":
            clips.append(
                f'<video id="gradient" class="clip" src="gradient.mp4" muted data-track-index="3" data-start="{at}" data-duration="{length}"></video>'
            )
        cues.append(
            f"{index}\n{stamp(OPENING + start)} --> {stamp(OPENING + start + duration)}\n{line}\n\n"
        )
        at += length
    html = (
        (HERE / "layout.html")
        .read_text()
        .replace("{{duration}}", str(at))
        .replace("{{clips}}", "\n".join(clips))
    )
    (project / "index.html").write_text(html)
    run("npx", "--yes", HYPERFRAMES, "browser", "ensure")
    run("npx", "--yes", HYPERFRAMES, "check", str(project))
    run(
        "npx",
        "--yes",
        HYPERFRAMES,
        "render",
        str(project),
        "--fps",
        str(FPS),
        "--workers",
        "2",
        "--output",
        str(out / "01-shot.mp4"),
    )
    movie, meta = render_promo(out, {"state": "done"}, "H3 Studio", "")
    if not meta["audio"]:
        raise RuntimeError("Product Promo output is missing narration")
    final = out / "h3-studio-intro-en.mp4"
    run(
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(movie),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-map_metadata",
        "-1",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-metadata:s:a:0",
        "language=eng",
        "-movflags",
        "+faststart",
        str(final),
    )
    (out / "h3-studio-intro-en.srt").write_text("".join(cues).rstrip() + "\n")
    run(
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        "3",
        "-i",
        str(final),
        "-frames:v",
        "1",
        str(out / "h3-studio-intro-en.png"),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, help="New directory for the render and editable project"
    )
    build(parser.parse_args().output.resolve())
