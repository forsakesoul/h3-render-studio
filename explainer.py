"""Queue or directly render a local motion-use project as an explainer job.

Usage:
  python3 explainer.py PROJECT [--title T] [--submit]
  python3 explainer.py PROJECT [--title T] --run [--no-high-mem] [--target-mb 5] [--region japanwest] [--keep]

The job appears in the Personal workspace. Use --run to render directly on Colab CPU
via google-colab-cli and download deliverables straight into the job folder, or --submit
to upload to the Drive queue for the Studio's "Connect explainer Colab" worker.
"""
import argparse
import json
import os
from pathlib import Path

import agent
from colab_runner import runner


def _narration_missing(project_dir):
    project = Path(project_dir)
    film = json.loads((project / 'film.json').read_text(encoding='utf-8'))
    vo = film.get('voiceover', {}).get('dir', 'voiceover')
    langs = film.get('languages', ['zh'])
    return any(
        not (project / vo / lang / f"{shot['id']}.mp3").exists()
        for shot in film.get('shots', [])
        if shot.get('narration')
        for lang in langs
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project')
    ap.add_argument('--title', default='')
    ap.add_argument('--submit', action='store_true', help='upload to the Drive queue right away')
    ap.add_argument('--run', action='store_true', help='render directly on Colab CPU via google-colab-cli')
    ap.add_argument('--no-high-mem', action='store_true', help='use standard CPU instead of high-RAM CPU with --run')
    ap.add_argument('--target-mb', type=float, default=5.0, help='target MP4 size in MB with --run')
    ap.add_argument('--region', default='japanwest', help='Azure Speech region if voiceover is synthesized in Colab')
    ap.add_argument('--tts', choices=('auto', 'kokoro', 'azure'), default='auto', help='TTS backend when voiceover is missing (default: auto -> Azure if key set, else Kokoro-82M)')
    ap.add_argument('--tts-voice', default='zm_yunxi', help='Kokoro voice id when --tts uses kokoro (default: zm_yunxi)')
    ap.add_argument('--keep', action='store_true', help='keep Colab session alive after --run')
    a = ap.parse_args()
    if a.submit and a.run:
        ap.error('--submit 和 --run 不能同时指定')

    meta = agent.create_explainer('github', a.project, a.title)
    folder = agent.local_root('github') / meta['id']
    if a.submit:
        meta = agent.submit(folder, meta)
    elif a.run:
        meta['state'] = 'running'
        agent.save(meta, folder)
        try:
            az_key = os.environ.get('AZURE_SPEECH_KEY', '').strip() if (_narration_missing(a.project) and a.tts in ('auto', 'azure')) else ''
            runner.run_explainer_direct(
                folder / 'input.zip',
                folder,
                target_mb=a.target_mb,
                region=a.region,
                high_mem=not a.no_high_mem,
                azure_key=az_key,
                tts=a.tts,
                tts_voice=a.tts_voice,
                keep=a.keep,
            )
            meta['state'] = 'done'
            meta.pop('reason', None)
        except Exception as exc:
            meta['state'] = 'failed'
            meta['reason'] = type(exc).__name__
            agent.save(meta, folder)
            raise
        agent.save(meta, folder)
    print(meta['id'], meta['state'], meta['prompt'], meta['size'])


if __name__ == '__main__':
    main()
