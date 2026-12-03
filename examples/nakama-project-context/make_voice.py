from pathlib import Path
import os, json, re, hashlib, wave, io, audioop, time
from html import escape
from urllib.request import Request, urlopen
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError

root = Path(__file__).resolve().parent
dest = root / "assets/azure-zh"
scenes = [
    (
        "intro",
        [
            "一个任务，涉及两个仓库。",
            "新组怎么读到两边的规则？",
            "手上正在跑的组，又会不会受影响？",
        ],
    ),
    (
        "register",
        [
            "先在入口仓登记这两个项目。",
            "命令会打印规则文件的位置。",
            "再次登记时，手写的内容也会保留。",
        ],
    ),
    (
        "scope",
        [
            "建组默认只用入口仓。",
            "这次要跨仓，就选“是”。",
            "核对这两个工作目录，再确认建组。",
        ],
    ),
    (
        "snapshot",
        [
            "现在，给项目加一条集成测试规则。",
            "甲组还在运行，继续用原来的规则。",
            "从空闲窗格新建的乙组，会读到新规则。",
        ],
    ),
    (
        "unlink",
        ["要解除这对关联，在入口仓运行这条命令。", "两个仓库各自的规则文件都会保留。"],
    ),
]
min_duration = [8, 10, 9.5, 12.5, 8.5]
region = os.environ["AZURE_SPEECH_REGION"]
if not re.fullmatch(r"[a-z0-9]+", region):
    raise ValueError("Invalid Azure Speech region")
voice = os.environ.get("AZURE_SPEECH_VOICE", "zh-CN-YunxiNeural")
if not re.fullmatch(r"[A-Za-z0-9-]+", voice):
    raise ValueError("Invalid Azure Speech voice")
cache_dir = root / ".voice-cache"
cache_dir.mkdir(exist_ok=True)
rate = 24000
step = rate // 30


def synth(line):
    xml = f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="zh-CN"><voice name="{voice}">{escape(line)}</voice></speak>'
    req = Request(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        data=xml.encode(),
        headers={
            "Ocp-Apim-Subscription-Key": os.environ["AZURE_SPEECH_KEY"],
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
            "User-Agent": "NakamaSpeech",
        },
    )
    for delay in [1, 3, 9, 20]:
        try:
            with urlopen(req, timeout=35) as r:
                wav = r.read()
            break
        except HTTPError as e:
            if e.code not in (429, 502, 503, 504) or delay == 20:
                raise
            time.sleep(delay)
        except (IncompleteRead, TimeoutError, URLError):
            if delay == 20:
                raise
            time.sleep(delay)
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, rate)
        samples = w.readframes(w.getnframes())
    chunk = rate // 100 * 2
    active = [
        i
        for i in range(0, len(samples), chunk)
        if audioop.rms(samples[i : i + chunk], 2) > 90
    ]
    assert active
    return samples[
        max(0, active[0] - 5 * chunk) : min(len(samples), active[-1] + 9 * chunk)
    ]


timeline = []
cues = []
global_frame = 0
for (key, lines), minimum in zip(scenes, min_duration):
    body = bytearray(b"\0" * (12 * step * 2))
    for j, line in enumerate(lines):
        cache = cache_dir / (
            hashlib.sha256((region + "|" + voice + "|" + line).encode()).hexdigest()
            + ".pcm"
        )
        samples = cache.read_bytes() if cache.exists() else synth(line)
        cache.write_bytes(samples)
        start = len(body) // (2 * step)
        body.extend(samples)
        body.extend(b"\0" * (-len(body) % (2 * step)))
        end = len(body) // (2 * step)
        cues.append(
            {"start": global_frame + start, "end": global_frame + end, "text": line}
        )
        body.extend(b"\0" * (6 * step * 2))
    n = max(round(minimum * 30), len(body) // (2 * step) + 8)
    body.extend(b"\0" * (n * step * 2 - len(body)))
    with wave.open(str(dest / (key + ".wav")), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        w.writeframes(bytes(body))
    timeline.append({"id": key, "duration": n / 30})
    global_frame += n
    print(key, n / 30, flush=True)
assert all(a["end"] <= b["start"] for a, b in zip(cues, cues[1:]))
(dest / "timeline.json").write_text(
    json.dumps(
        {"scenes": timeline, "cues": cues, "voice": voice}, ensure_ascii=False, indent=2
    )
)
