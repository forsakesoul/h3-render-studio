import json, subprocess as sp, wave, io, audioop
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parent
src = root / "assets/azure-zh"
p = root / "renders/Nakama-0.0.16-4K-Azure.mp4"
track = json.loads((src / "timeline.json").read_text())
frame_count = sum(round(sc["duration"] * 30) for sc in track["scenes"])


def cmd(*args):
    return sp.check_output(args)


info = json.loads(
    cmd(
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)
    )
)
v, a = info["streams"]
assert (
    v["codec_name"],
    v["width"],
    v["height"],
    v["avg_frame_rate"],
    int(v["nb_frames"]),
    a["codec_name"],
) == ("h264", 3840, 2160, "30/1", frame_count, "aac")
print(frame_count, info["format"]["duration"], flush=True)
cmd("ffmpeg", "-xerror", "-v", "error", "-i", str(p), "-f", "null", "-")


def raw(path):
    return cmd(
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-vn",
        "-ar",
        "24000",
        "-ac",
        "1",
        "-f",
        "s16le",
        "-",
    )


audio = raw(p)
reference = b""
for sc in track["scenes"]:
    with wave.open(str(src / (sc["id"] + ".wav"))) as w:
        reference += w.readframes(w.getnframes())


def envelope(buf):
    return [audioop.rms(buf[i : i + 480], 2) for i in range(0, len(buf) - 479, 480)]


rr = envelope(reference)
aa = envelope(audio)


def corr(x, y):
    return (
        sum(a * b for a, b in zip(x, y))
        / (sum(a * a for a in x) * sum(b * b for b in y)) ** 0.5
    )


def frame(t):
    png = cmd(
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        str(t),
        "-i",
        str(p),
        "-frames:v",
        "1",
        "-vf",
        "scale=960:540:flags=lanczos",
        "-c:v",
        "png",
        "-f",
        "image2pipe",
        "-",
    )
    return Image.open(io.BytesIO(png)).convert("RGB")


def darkspan(im):
    pix = im.load()
    return sum(all(c < 88 for c in pix[x, 483]) for x in range(960))


cues = track["cues"]
sheet = Image.new("RGB", (960, 5 * 270), "white")
for index, c in enumerate(cues):
    first, last = round(c["start"] * 100 / 30), round(c["end"] * 100 / 30)
    score, lag = max(
        (corr(rr[first:last], aa[first + d : last + d]), d) for d in range(-6, 7)
    )
    assert score > 0.93 and abs(lag) <= 4, (index, score, lag)
    im = frame((c["start"] + c["end"]) / 60)
    assert darkspan(im) > 200, (index, "no caption")
    assert darkspan(frame((c["start"] - 2) / 30)) < 20, (
        index,
        "previous caption overlaps",
    )
    if index in (1, 4, 7, 10, 13):
        k = (1, 4, 7, 10, 13).index(index)
        sheet.paste(im.resize((480, 270), Image.Resampling.LANCZOS), (0, k * 270))
        sheet.paste(
            im.crop((0, 469, 960, 535)).resize((480, 33), Image.Resampling.LANCZOS),
            (480, k * 270 + 120),
        )
    print(index, c["text"], round(score, 3), "offset ms", lag * 10, flush=True)
sheet.save(root / "renders/azure-proof.jpg", quality=93)
print("Complete video, independent audio alignment and subtitle presence passed.")
