"""Optional paid step: synthesize the public English script using Azure Speech."""

import argparse
from http.client import IncompleteRead
from html import escape
import json
import os
from pathlib import Path
import re
import time
import subprocess
from urllib.request import Request, urlopen
import wave

HERE = Path(__file__).resolve().parent
VOICE = "en-US-JennyNeural"


def synthesize(destination):
    region = os.environ["AZURE_SPEECH_REGION"]
    if not re.fullmatch("[a-z0-9]+", region):
        raise ValueError("Invalid Speech resource region")
    key = os.environ["AZURE_SPEECH_KEY"]
    destination.mkdir(parents=True, exist_ok=False)
    for scene in json.loads((HERE / "scenes.json").read_text()):
        ssml = (
            f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
            f'<voice name="{VOICE}">{escape(scene["line"])}</voice></speak>'
        )
        request = Request(
            f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
            data=ssml.encode(),
            headers={
                "Ocp-Apim-Subscription-Key": key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            },
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=40) as response:
                    data = response.read()
                break
            except (IncompleteRead, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        target = destination / (scene["id"] + ".wav")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-f",
                "mp3",
                "-i",
                "pipe:0",
                "-map_metadata",
                "-1",
                "-c:a",
                "pcm_s16le",
                str(target),
            ],
            input=data,
            check=True,
        )
        with wave.open(str(target)) as audio:
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (
                1,
                2,
                24000,
            ) or not audio.getnframes():
                raise ValueError("Unexpected Speech audio format")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", type=Path, help="New directory for eight WAV files"
    )
    synthesize(parser.parse_args().destination)
