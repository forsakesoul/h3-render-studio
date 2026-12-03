# Rebuilding the English H3 Studio intro

The English edition follows the eight operations in the Mandarin film: start with a shot, select it, find and apply Product Promo, edit its title and caption, render, open Export and download. The screenshots show the English workbench. The headings, narration, burned-in captions and downloadable SRT are also in English.

## Render from the checked-in inputs

Use Python 3 with Pillow, Node.js 22 or newer (including npx), FFmpeg and ffprobe. The release was made on macOS. The first render needs network access to install the pinned HyperFrames CLI and its browser. Use a new output directory on each run. Run these commands from the repository root:

```sh
work=$(mktemp -d)
python3 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install Pillow==11.3.0
"$work/venv/bin/python" examples/intro-en/build.py "$work/film"
"$work/venv/bin/python" examples/intro-en/verify.py "$work/film/h3-studio-intro-en.mp4"
```

The output directory contains the English MP4, cover PNG and SRT, the editable HTML scene project, the unwrapped explainer (`01-shot.mp4`), and the Product Promo project. The checked-in WAVs are sufficient for this build. No Azure, Drive, Colab, GPU or workbench login is needed.

## What goes into the film

| Stage | Input and implementation | Output |
| --- | --- | --- |
| Story and visuals | `scenes.json` translates the eight beats and carries each title, spoken line, minimum hold, screenshot. `build.py` creates the opening gradient locally with FFmpeg. Seven metadata-stripped WebP images capture the English studio with a synthetic gradient shot, a sample title and caption. The selection, apply and download controls are outlined for the film. | Scene visuals and one public English script |
| Voice | Eight 24 kHz mono PCM files under `voice/`, recorded with Azure Speech's stock `en-US-JennyNeural` voice. “H three” in the spoken script is displayed as “H3”. | One WAV per scene |
| Timing and layout | `build.py` reads the actual WAV lengths and places each voice a quarter of a second after the scene starts. If a line needs more time, the scene extends to the next 24 fps frame with a quarter-second tail. `layout.html` supplies the artwork and caption band. | HTML composition, burned-in English captions and matching SRT cues |
| Composition | The pinned HyperFrames CLI renders the scenes into `01-shot.mp4`. The workbench's own `promo.render_promo()` then applies the repository's Product Promo template, including 1.5 seconds of opening and 1 second of closing. The SRT includes the opening offset. | Wrapped film with its original English mix |
| Delivery | FFmpeg compresses the video for the README, copies the rendered AAC track, strips inherited metadata, marks the audio as English, and extracts the cover. `verify.py` fully decodes the delivered MP4 and checks frame rate, dimensions, duration, the caption band, cue times and per-scene audio alignment against the source WAVs. | `docs/h3-studio-intro-en.{mp4,png,srt}` in the repository release |

## Recapture the English workbench

Open Studio in English, select a finished synthetic shot in the render history, and open Product Promo in the template library. Capture the shot row, template card and apply button. Apply the template, select the source segment to show both text fields, and enter a sample title and caption. Generate the MP4, then capture the finished preview, export menu and Download MP4 item. Use an isolated demo workspace, crop out local paths and account information, and export the seven WebP files without metadata. The included images can be reused as-is.

## Optional: change the narration

Edit the lines in `scenes.json`. Inject **your own** `AZURE_SPEECH_REGION` and `AZURE_SPEECH_KEY` into the synthesis process through your credential manager. The script sends only the English line and voice settings to the Speech service; synthesis may incur charges. Keep credential values out of source, command history and render logs.

```sh
python3 examples/intro-en/synthesize.py "$work/new-voice"
```

After a successful recording, replace the eight WAVs in a working copy of `examples/intro-en/voice/`, rebuild in a fresh directory, and check the film. Review the cover, the longest caption and the export menu at playback size before replacing the three files in `docs/`. Keep local paths, account names, resource IDs, credentials and raw provider responses out of the published record.

## Published render

This edition used HyperFrames 0.8.123 and the Product Promo renderer from [H3 Studio revision 0d72219](https://github.com/forsakesoul/h3-render-studio/tree/0d722195ff7fe20a5f54900bac0e697ca14a97e4). The delivered H.264/AAC film contains 1,072 frames at 1920 × 1080 and 24 fps (44.67 seconds). All eight narration segments matched their source WAVs within one video frame. The eight subtitle cues include the opening card offset.
