"""Create a synthetic shot for trying the local Product Promo template."""
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from agent import local_root, save


def create_demo():
    scope = 'work'
    root = local_root(scope)
    root.mkdir(parents=True, exist_ok=True)
    job_id = uuid.uuid4().hex
    destination = root / job_id
    with tempfile.TemporaryDirectory(dir=root, prefix='.demo-') as staging:
        folder = Path(staging) / job_id
        folder.mkdir(mode=0o700)
        video = folder / '01-shot.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=672x448:rate=24',
                        '-t', '2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(video)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-frames:v', '1',
                        str(folder / '01-shot.png')], check=True)
        save({'id': job_id, 'scope': scope, 'prompt': '本地样例 · Local demo', 'size': '672x448',
              'state': 'done', 'created': int(time.time())}, folder)
        folder.rename(destination)
    return destination


if __name__ == '__main__':
    try:
        print(create_demo())
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'无法创建本地样例 / Could not create the local demo: {error}')
