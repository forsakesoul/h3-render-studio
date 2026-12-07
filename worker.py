# Executed in the prepared Colab notebook, after the Drive support cells.
import hashlib
import io
import json
import runpy
import time
import urllib.request
import zipfile
from pathlib import Path
from googleapiclient.errors import HttpError
from PIL import Image


EXPLAINER_REF = 'be90aa6f3ed5a77f33fb04a5e505f76bb9b8b9cc'
EXPLAINER_SCRIPTS = {
    'render_explainer.py': '4393c4b1158b5a9847f4a19c5047f856c7136192bba8c64959185a2297531724',
    'tts_kokoro.py': 'b51b925eb3c4580ce2baa29b811e9683e67be10992b2452438715d4284c7e86d',
    'finish_video.py': '6e1e3aeb9417b146d820dc0a9c698081fc925994803d04ba7bb2cb0d11edcfac',
    'storyboard.py': 'fc1c2b6fefbc3946ef7b94444f07daca33f6ac8d39c6e6c9fb68143eea7bf5e1',
}


def failure_reason(exc):
    """First line of the error, capped to fit one Drive appProperty (124 bytes incl. key)."""
    text = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
    return text.encode()[:110].decode(errors='ignore')


def fetch_pinned(ref, name, digest):
    url = f'https://raw.githubusercontent.com/forsakesoul/awesome-skills/{ref}/colab-h3/scripts/{name}'
    data = urllib.request.urlopen(url, timeout=45).read()
    if hashlib.sha256(data).hexdigest() != digest: raise ValueError('运行器校验失败: ' + name)
    return data


def _ensure_drive_support(cache_id=None, token_file=None):
    """Initialize Drive helpers from drive_cache.py when running headless via google-colab-cli."""
    g = globals()
    if all(name in g for name in ('open_drive', 'DriveModelCache', 'drive_folder', 'drive_find', 'MODELS')):
        return
    import sys
    for candidate in ('/content/h3-studio-runner', str(Path(__file__).resolve().parent) if '__file__' in g else ''):
        if candidate and candidate not in sys.path and Path(candidate).is_dir():
            sys.path.insert(0, candidate)
    import drive_cache
    api = drive_cache.open_drive_from_token(token_file=token_file)

    class _BoundCache(drive_cache.DriveModelCache):
        def __init__(self, api_arg, name=drive_cache.DEFAULT_CACHE_NAME, create=False):
            super().__init__(api_arg, name=name, create=create, root_id=cache_id)

    g['open_drive'] = lambda: api
    g['DriveModelCache'] = _BoundCache
    g['drive_folder'] = drive_cache.drive_folder
    g['drive_find'] = drive_cache.drive_find
    g['MODELS'] = drive_cache.MODELS
    g['drive_cache_name'] = drive_cache.DEFAULT_CACHE_NAME


def render_explainer_job(api, cache, z, folder, output_name, azure_key=None):
    """CPU path: unpack the motion-use project, render it with the pinned scripts, archive MP4 + cover."""
    import subprocess, sys
    from googleapiclient.http import MediaFileUpload
    project, scripts = folder/'project', folder/'scripts'
    for info in z.infolist():
        parts = Path(info.filename).parts
        if info.is_dir() or not parts or parts[0] != 'project' or '..' in parts or info.filename.startswith('/'):
            continue
        target = folder.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(info))
    scripts.mkdir()
    for name, digest in EXPLAINER_SCRIPTS.items():
        (scripts/name).write_bytes(fetch_pinned(EXPLAINER_REF, name, digest))
    orig_ud_get = None
    if azure_key:
        try:
            import google.colab.userdata as _ud
            orig_ud_get = _ud.get
            _ud.get = lambda k, _k=azure_key, _o=orig_ud_get: _k if k == 'AZURE_SPEECH_KEY' else _o(k)
        except Exception:
            import types
            fake_ud = types.SimpleNamespace(get=lambda k, _k=azure_key: _k if k == 'AZURE_SPEECH_KEY' else None)
            sys.modules.setdefault('google', types.ModuleType('google'))
            gc = sys.modules.setdefault('google.colab', types.ModuleType('google.colab'))
            gc.userdata = fake_ud
    argv = sys.argv
    # In-process so the script can read the Azure key from Colab Secrets or headless override.
    sys.argv = [str(scripts/'render_explainer.py'), str(project), str(folder/'out')]
    try: runpy.run_path(str(scripts/'render_explainer.py'), run_name='__main__')
    finally:
        sys.argv = argv
        if orig_ud_get is not None:
            import google.colab.userdata as _ud
            _ud.get = orig_ud_get
    video, poster = folder/'01-shot.mp4', folder/'01-shot.png'
    (folder/'out'/'project.mp4').rename(video)
    duration = float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)],text=True))
    subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{duration*0.75:.2f}','-i',str(video),'-frames:v','1',str(poster)],check=True)
    out = drive_folder(api, cache.root, output_name, create=True)
    found = {}
    for path, mime in ((video,'video/mp4'),(poster,'image/png'),(folder/'out'/'project-分镜.jpg','image/jpeg'),(folder/'out'/'project-验收记录.json','application/json')):
        item = api.create(body={'name':path.name,'parents':[out]}, media_body=MediaFileUpload(str(path),mimetype=mime,resumable=True),
                          fields='id,md5Checksum').execute(num_retries=3)
        if item['md5Checksum'] != hashlib.md5(path.read_bytes()).hexdigest(): raise ValueError('Drive 回执校验失败')
        found[path.name] = item
    return found[video.name], found[poster.name]


def render_waiting(queue_id, scope, kind='h3', idle_timeout=120, cache_id=None, token_file=None, azure_key_file=None):
    _ensure_drive_support(cache_id=cache_id, token_file=token_file)
    azure_key = None
    if azure_key_file and Path(azure_key_file).is_file():
        azure_key = Path(azure_key_file).read_text(encoding='utf-8').strip()
        Path(azure_key_file).unlink(missing_ok=True)
    if kind == 'explainer' and azure_key is None:
        # Secrets only resolve while the notebook UI is attached; a long listener outlives that.
        try:
            from google.colab import userdata
            azure_key = userdata.get('AZURE_SPEECH_KEY')
        except Exception:
            pass  # projects that ship narration clips need no key
    api = open_drive()
    cache = DriveModelCache(api, drive_cache_name, create=False)
    if kind == 'h3':
        url = 'https://raw.githubusercontent.com/forsakesoul/awesome-skills/1d144ced6b90e0b16e02d6bca6a6412d8ceb9d3e/colab-h3/scripts/render_colab.py'
        runner = urllib.request.urlopen(url, timeout=45).read()
        if hashlib.sha256(runner).hexdigest() != '97a0fe05133f31b6417ff61418b891f29f65b2bffd9ea6d6c30408ca7a3bc440':
            raise ValueError('运行器校验失败')
    deadline = time.monotonic() + max(0, int(idle_timeout))
    while True:
        query = f"'{queue_id}' in parents and trashed = false and appProperties has {{key='state' and value='queued'}}"
        jobs = api.list(q=query, orderBy='createdTime', fields='files(id,appProperties)', pageSize=50).execute()['files']
        for entry in jobs:
            fid, prop = entry['id'], entry['appProperties']
            # A GPU runtime takes H3 shots, a CPU runtime takes explainers; neither claims the other's jobs.
            if prop.get('scope') != scope or prop.get('kind', 'h3') != kind:
                continue
            # A preallocated Drive ID gives exactly one worker the claim.
            try:
                api.create(body={'id':prop['claim'], 'name':'claim-'+fid, 'parents':[queue_id]}, fields='id').execute()
            except HttpError as exc:
                if exc.resp.status == 409: continue
                raise
            def status(value, **extra):
                api.update(fileId=fid, body={'appProperties':dict(prop, state=value, **extra)},fields='id').execute(num_retries=3)
            try:
                status('running')
                meta = api.get(fileId=fid,fields='size').execute()
                if int(meta['size']) > 20*1024**2: raise ValueError('输入包过大')
                payload = api.get_media(fileId=fid).execute(num_retries=3)
                if hashlib.sha256(payload).hexdigest() != prop['digest']: raise ValueError('输入包校验失败')
                with zipfile.ZipFile(io.BytesIO(payload)) as z:
                    if sum(i.file_size for i in z.infolist()) > 20*1024**2: raise ValueError('素材过大')
                    job = json.loads(z.read('job.json'))
                    if job['id'] != prop['job'] or job['scope'] != scope: raise ValueError('任务归属不匹配')
                    if kind == 'explainer':
                        folder = Path('/content/h3-studio') / scope / job['id']
                        folder.mkdir(parents=True, exist_ok=False)
                        mp4, png = render_explainer_job(api, cache, z, folder, 'H3 '+scope+' '+job['id'], azure_key=azure_key)
                        status('done', png=png['id'], mp4=mp4['id'], pngMD5=png['md5Checksum'], mp4MD5=mp4['md5Checksum'])
                        deadline = time.monotonic() + max(0, int(idle_timeout))
                        continue
                    graph = build_graph(json.loads(VIDEO_TEMPLATE),job)
                    folder = Path('/content/h3-studio') / scope / job['id']
                    folder.mkdir(parents=True, exist_ok=False)
                    for name in ['first.png'] + (['last.png'] if job['ending'] else []):
                        data = z.read(name)
                        with Image.open(io.BytesIO(data)) as im:
                            if im.format != 'PNG' or im.width*im.height > 24000000: raise ValueError('图片格式或尺寸不支持')
                            im.verify()
                        (folder/name).write_bytes(data)
                (folder/'01-shot.json').write_text(json.dumps(graph,ensure_ascii=False))
                (folder/'render_colab.py').write_bytes(runner)
                output_name = 'H3 '+scope+' '+job['id']
                runtime = runpy.run_path(str(folder/'render_colab.py'),init_globals=dict(globals(),h3_scene_directory=folder,h3_drive_folder=output_name))
                out = drive_folder(api, cache.root, output_name, create=False)
                video, poster = export_shot(folder, job['size'])
                if RENDER_SIZE[job['size']] != job['size']:
                    runtime['archive'](video, 'video/mp4')
                    runtime['archive'](poster, 'image/png')
                png = drive_find(api, out, poster.name)
                mp4 = drive_find(api, out, video.name)
                status('done', png=png['id'], mp4=mp4['id'], pngMD5=png['md5Checksum'], mp4MD5=mp4['md5Checksum'])
            except (Exception,KeyboardInterrupt) as exc:
                status('failed',reason=failure_reason(exc))
                raise
            deadline = time.monotonic() + max(0, int(idle_timeout))
        if time.monotonic() >= deadline:
            break
        time.sleep(8)
    print('队列空闲，已停止监听。若这是专用 GPU，请在 Colab 中释放运行时。 / Queue idle. Listener stopped. Release dedicated GPU runtimes in Colab.')
