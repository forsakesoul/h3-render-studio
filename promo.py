"""Materialize the local Product Promo project and render the browser preview."""
import contextlib
import html
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from string import Template


class Refused(ValueError):
    """A rejection whose message is fixed and safe to show; any other ValueError is an internal failure."""

TEMPLATE = Path(__file__).resolve().parent/'templates'/'product-promo'
HYPERFRAMES = 'hyperframes@0.8.123'
RENDER_TIMEOUT = 600
PREPARE_TIMEOUT = 1800  # first run downloads the headless browser; render() itself then only reuses it
# The pinned HyperFrames reads these switches to turn off telemetry and the update check.
HYPERFRAMES_ENV = {'HYPERFRAMES_NO_TELEMETRY': '1', 'DO_NOT_TRACK': '1', 'HYPERFRAMES_NO_UPDATE_CHECK': '1'}
GRACE_SECONDS = 10  # SIGTERM window before SIGKILL, for npx's process group and the marked Chromium
CHROME_SECONDS = 2.5  # 1.5s title card + 1s end card, added around the shot
MISSING = {'npx': '未找到 npx，请安装 Node.js 22 或更新版本（含 npm）后重新打开工作台。',
           'node': '未找到 node，请安装 Node.js 22 或更新版本后重新打开工作台。',
           'ffmpeg': '未找到 ffmpeg，请安装 FFmpeg 后重新打开工作台。',
           'ffprobe': '未找到 ffprobe，请安装 FFmpeg 后重新打开工作台。'}
PREPARE_TIMEOUT_MSG = '首次准备渲染浏览器超时（HyperFrames 准备阶段）。可在终端运行 npx --yes hyperframes@0.8.123 browser ensure 完成下载后重试'
PREPARE_FAILED_MSG = '准备渲染浏览器失败（HyperFrames 准备阶段），请查看连接器终端输出后重试。若反复失败，可在终端运行 npx --yes hyperframes@0.8.123 browser ensure --force 后重试'
RENDER_TIMEOUT_MSG = '短片渲染超时（HyperFrames 渲染阶段），请查看连接器终端输出后重试'
RENDER_FAILED_MSG = '短片渲染失败（HyperFrames 渲染阶段），请查看连接器终端输出后重试。若反复失败，可在终端运行 npx --yes hyperframes@0.8.123 browser ensure --force 后重试'
OUTPUT_FAILED_MSG = '短片输出校验失败（HyperFrames 渲染阶段），请查看连接器终端输出后重试'
WRITE_FAILED_MSG = '短片工程写入失败，请检查本机磁盘空间后重试'


def _require_tools():
    found = {name: shutil.which(name) for name in MISSING}
    for name in MISSING:
        if not found[name]: raise Refused(MISSING[name])
    try:
        major = int(subprocess.run([found['node'], '-p', 'process.versions.node'], capture_output=True,
                                   text=True, timeout=10).stdout.split('.')[0])
    except (subprocess.SubprocessError, OSError, ValueError):
        major = 0
    if major < 22: raise Refused('HyperFrames 需要 Node.js 22 或更新版本，请升级后重新打开工作台。')
    return found


def _probe(path, ffprobe):
    try:
        result = subprocess.run([ffprobe, '-v', 'error', '-show_streams', '-show_format',
                                 '-of', 'json', str(path)], capture_output=True, timeout=30)
        if result.returncode: raise Refused
        return json.loads(result.stdout)
    except (subprocess.SubprocessError, OSError, ValueError):
        raise Refused('镜头文件无法读取，请重新同步成品后再试')


def _seconds(*values):
    for value in values:
        try:
            seconds = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(seconds) and seconds > 0: return seconds
    raise Refused('镜头时长无效')


def _rotated(stream):
    values = [(stream.get('tags') or {}).get('rotate')]
    values += [side.get('rotation') for side in stream.get('side_data_list') or []]
    try:
        return any(v not in (None, '') and float(v) % 360 for v in values)
    except (TypeError, ValueError):
        return True


def _source_info(probe):
    streams = probe.get('streams') or []
    video = next((s for s in streams if s.get('codec_type') == 'video'), None)
    if video is None: raise Refused('成品缺少视频轨')
    if _rotated(video) or video.get('sample_aspect_ratio') not in (None, '', 'N/A', '1:1'):
        raise Refused('暂不支持旋转或非方形像素的镜头')
    return {'width': int(video['width']), 'height': int(video['height']),
            'duration': _seconds(video.get('duration'), probe.get('format', {}).get('duration')),
            'audio': any(s.get('codec_type') == 'audio' for s in streams)}


def probe_source(path):
    """Shot facts for the editor, read with the same checks a render applies."""
    ffprobe = shutil.which('ffprobe')
    if not ffprobe: raise Refused(MISSING['ffprobe'])
    return _source_info(_probe(path, ffprobe))


def _output_meta(path, info, ffprobe):
    """Facts of a finished render, or None when it does not match what the render was asked to make."""
    try:
        probe = _probe(path, ffprobe)
        streams = probe.get('streams') or []
        video = next(s for s in streams if s.get('codec_type') == 'video')
        duration = _seconds(video.get('duration'), probe.get('format', {}).get('duration'))
    except (StopIteration, ValueError):
        return None
    if not (video.get('width') == info['width'] and video.get('height') == info['height']
            and abs(duration - (CHROME_SECONDS + info['duration'])) <= 2/24):
        return None
    return {'width': info['width'], 'height': info['height'], 'duration': round(duration, 3),
            'audio': any(s.get('codec_type') == 'audio' for s in streams)}


def _write_meta(project, meta):
    (project/'promo.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')


def _ps(fields):
    """Non-empty `ps` rows. A failed or timed-out scan raises OSError: it must never read as 'nothing left'."""
    try:
        done = subprocess.run(['ps', '-A', '-ww', '-o', fields], capture_output=True, text=True, timeout=10)
    except subprocess.SubprocessError as error:
        raise OSError('ps scan timed out') from error
    if done.returncode: raise OSError(f'ps scan failed with exit {done.returncode}')
    return [line.strip() for line in done.stdout.splitlines() if line.strip()]


def _marked(marker):
    """Live pids whose current command line carries this run's marker."""
    return [int(line.split(None, 1)[0]) for line in _ps('pid=,command=') if marker in line]


def _group_members(leader):
    """Live processes in npx's group other than the leader."""
    members = []
    for line in _ps('pid=,pgid=,stat='):
        pid, pgid, stat = line.split()
        if int(pgid) == leader and int(pid) != leader and not stat.startswith('Z'): members.append(int(pid))
    return members


def _leader_exited(leader):
    """True once npx has exited. An exited but unreaped leader shows as a zombie (stat Z); the run keeps it unreaped
    until cleanup ends, so its pid still names the process group."""
    for line in _ps('pid=,stat='):
        pid, stat = line.split()
        if int(pid) == leader: return stat.startswith('Z')
    return True


def _settled(leader, marker):
    return _leader_exited(leader) and not _group_members(leader) and not _marked(marker)


def _signal(leader, marker, sig):
    with contextlib.suppress(ProcessLookupError, PermissionError): os.killpg(leader, sig)
    for pid in _marked(marker):
        with contextlib.suppress(ProcessLookupError, PermissionError): os.kill(pid, sig)


def _wait_until(done, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not done():
        time.sleep(0.1)
    return done()


def _wait_exit(leader, seconds):
    """True once npx has exited, False on timeout. kqueue's NOTE_EXIT reports the exit without reaping the leader,
    so cleanup still finds the group by its pid; no ps scan is involved. A leader that exited before registration
    fails with ESRCH and counts as exited."""
    kq = select.kqueue()
    try:
        try:
            kq.control([select.kevent(leader, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                                      select.KQ_NOTE_EXIT)], 0)
        except ProcessLookupError:
            return True
        return bool(kq.control(None, 1, seconds))
    finally:
        kq.close()


def _reap(proc, marker):
    """The single cleanup entry, run once from _run's finally. It finds npx's group by the unreaped leader pid and
    Chromium by the TMPDIR marker. A pid can be recycled between a scan and a signal, so this narrows the risk
    rather than promising never to signal a wrong process; no pid is kept across scans.
    If a scan fails, the group is still forced down by the leader pid, Chromium is swept once more, and the
    failure is raised. Reaping the leader is always attempted with a bound, so a stuck leader cannot hang the run."""
    try:
        _signal(proc.pid, marker, signal.SIGTERM)
        if not _wait_until(lambda: _settled(proc.pid, marker), GRACE_SECONDS):
            _signal(proc.pid, marker, signal.SIGKILL)
            if not _wait_until(lambda: _settled(proc.pid, marker), 5):
                raise OSError('render process survived SIGKILL')
    except OSError:
        with contextlib.suppress(ProcessLookupError, PermissionError): os.killpg(proc.pid, signal.SIGKILL)
        for _ in range(2):  # the marker scan gets one retry
            try:
                for pid in _marked(marker):
                    with contextlib.suppress(ProcessLookupError, PermissionError): os.kill(pid, signal.SIGKILL)
                break
            except OSError:
                continue
        raise
    finally:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired as error:
            raise OSError('render leader did not exit after SIGKILL') from error


def _run(cmd, cwd, timeout):
    """Run a HyperFrames command; returns (returncode, stdout, stderr), returncode None on timeout (stderr is kept).
    Each run gets a private TMPDIR, under which Puppeteer creates Chromium's profile, so the marker finds Chromium
    even after it leaves npx's process group."""
    scratch = tempfile.mkdtemp(prefix='h3-promo-run-')
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(cmd, cwd=cwd, env={**os.environ, **HYPERFRAMES_ENV, 'TMPDIR': scratch},
                                    stdout=out, stderr=err, start_new_session=True)
            try:
                timed_out = not _wait_exit(proc.pid, timeout)
            finally:
                _reap(proc, scratch)
            out.seek(0)
            err.seek(0)
            if timed_out: return None, out.read(), err.read()
            return proc.returncode, out.read(), err.read()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _report(stage, err):
    print(f'[promo] {stage} 失败，stderr 末尾：\n{err[-2000:].decode("utf-8", "replace")}', file=sys.stderr, flush=True)


def render_promo(folder, job, title, subtitle, timeout=RENDER_TIMEOUT, prepare_timeout=PREPARE_TIMEOUT):
    if job['state'] != 'done' or not (folder/'01-shot.mp4').is_file():
        raise Refused('请先同步镜头成品')
    if not isinstance(title, str) or not title.strip() or len(title) > 48:
        raise Refused('标题须为 1 到 48 字')
    if not isinstance(subtitle, str) or len(subtitle) > 100:
        raise Refused('字幕最多 100 字')
    source = folder/'01-shot.mp4'
    tools = _require_tools()
    info = _source_info(_probe(source, tools['ffprobe']))
    try:
        code, _, err = _run([tools['npx'], '--yes', HYPERFRAMES, 'browser', 'ensure'], folder, prepare_timeout)
    except OSError as error:
        _report('准备渲染浏览器启动', repr(error).encode())
        raise Refused(PREPARE_FAILED_MSG) from error
    if code is None:
        _report('首次准备渲染浏览器超时', err)
        raise Refused(PREPARE_TIMEOUT_MSG)
    if code:
        _report('准备渲染浏览器', err)
        raise Refused(PREPARE_FAILED_MSG)
    try:
        with tempfile.TemporaryDirectory(dir=folder, prefix='.promo-') as staging:
            project = Path(staging)/'product-promo'
            shutil.copytree(TEMPLATE, project)
            shutil.copyfile(source, project/'shot.mp4')
            index = project/'index.html'
            index.write_text(Template(index.read_text(encoding='utf-8')).substitute(
                width=info['width'], height=info['height'], font=round(info['height']*.085),
                duration=info['duration'], ending=1.5+info['duration'], total=CHROME_SECONDS+info['duration'],
                title=html.escape(title.strip()), subtitle=html.escape(subtitle.strip()),
                shot_audio='data-has-audio="true"' if info['audio'] else 'muted'), encoding='utf-8')
            try:
                code, _, err = _run([tools['npx'], '--yes', HYPERFRAMES, 'render', '.', '--fps', '24',
                                     '--output', 'product-promo.mp4'], project, timeout)
            except OSError as error:
                _report('HyperFrames 渲染启动', repr(error).encode())
                raise Refused(RENDER_FAILED_MSG) from error
            if code is None:
                _report('HyperFrames 渲染超时', err)
                raise Refused(RENDER_TIMEOUT_MSG)
            if code:
                _report('HyperFrames 渲染', err)
                raise Refused(RENDER_FAILED_MSG)
            output = project/'product-promo.mp4'
            meta = None
            if output.is_file() and output.stat().st_size: meta = _output_meta(output, info, tools['ffprobe'])
            if meta is None: raise Refused(OUTPUT_FAILED_MSG)
            promo_id = uuid.uuid4().hex
            meta.update(id=promo_id, title=title.strip(), subtitle=subtitle.strip(), created=int(time.time()))
            _write_meta(project, meta)
            dest = folder/('product-promo-'+promo_id)
            project.rename(dest)
    except OSError as error:
        _report('短片工程写入', repr(error).encode())
        raise Refused(WRITE_FAILED_MSG) from error
    return dest/'product-promo.mp4', meta
