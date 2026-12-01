import base64
import contextlib
import hashlib
import html
import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import agent
import promo

REAL_REQUIRE_TOOLS = promo._require_tools
REAL_RUN = promo._run
REAL_POPEN = subprocess.Popen
TOOLS = {'npx': 'npx', 'node': 'node', 'ffmpeg': 'ffmpeg', 'ffprobe': 'ffprobe'}


def probe(audio=False, duration='2.000000', rotate=None, sar=None, width=672, height=448):
    video = {'codec_type': 'video', 'width': width, 'height': height, 'duration': duration}
    if rotate is not None: video['tags'] = {'rotate': rotate}
    if sar is not None: video['sample_aspect_ratio'] = sar
    streams = [video] + ([{'codec_type': 'audio'}] if audio else [])
    return {'streams': streams, 'format': {'duration': duration}}


def route(render=None, prepare=None):
    """Fake _run: the browser-ensure call and the render call get separate outcomes.
    A tuple is returned as-is, an exception instance is raised, None means success."""
    def run(cmd, cwd, timeout):
        outcome = prepare if 'browser' in cmd else render
        if isinstance(outcome, BaseException): raise outcome
        if outcome is not None: return outcome
        if 'browser' not in cmd: (Path(cwd)/'product-promo.mp4').write_bytes(b'MP4')
        return 0, b'', b''
    return run


class PromoUnit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)/('a'*32)
        self.folder.mkdir()
        (self.folder/'01-shot.mp4').write_bytes(b'SHOT')
        (self.folder/'job.json').write_text('{"state":"done"}')
        self.job = {'state': 'done'}
        self.source = probe()
        self.output = probe(duration='4.500000')
        for name, patched in [
            ('_require_tools', patch.object(promo, '_require_tools', return_value=TOOLS)),
            ('_probe', patch.object(promo, '_probe', side_effect=self.probe_by_name)),
            ('_run', patch.object(promo, '_run', side_effect=route())),
        ]:
            patched.start()
            self.addCleanup(patched.stop)

    def probe_by_name(self, path, *_):
        return self.output if Path(path).name == 'product-promo.mp4' else self.source

    def render(self, title='标题', subtitle=''):
        return promo.render_promo(self.folder, self.job, title, subtitle)[0]

    def leftovers(self):
        return sorted(p.name for p in self.folder.iterdir() if p.name.startswith(('.promo-', 'product-promo-')))

    def test_silent_source_is_muted_and_audible_source_keeps_its_sound_on_the_video(self):
        silent = self.render()
        index = (silent.parent/'index.html').read_text(encoding='utf-8')
        self.assertIn('muted playsinline', index)
        self.assertNotIn('data-has-audio', index)
        self.source = probe(audio=True)
        audible = self.render()
        index = (audible.parent/'index.html').read_text(encoding='utf-8')
        self.assertIn('data-has-audio="true" playsinline', index)
        self.assertNotIn('muted', index)

    def test_promo_json_describes_the_published_output_and_is_written_before_publish(self):
        result, meta = promo.render_promo(self.folder, self.job, ' 标题 ', ' 字幕 ')
        self.assertEqual(json.loads((result.parent/'promo.json').read_text(encoding='utf-8')), meta)
        self.assertEqual(meta['id'], result.parent.name[len('product-promo-'):])
        self.assertEqual((meta['title'], meta['subtitle']), ('标题', '字幕'))
        self.assertEqual((meta['width'], meta['height'], meta['audio']), (672, 448, False))
        self.assertAlmostEqual(meta['duration'], 4.5, places=3)
        self.assertIsInstance(meta['created'], int)

    def test_failed_promo_json_write_publishes_nothing(self):
        with patch.object(promo, '_write_meta', side_effect=OSError('disk full')):
            with self.assertRaisesRegex(ValueError, '短片工程写入失败'):
                self.render()
        self.assertEqual([p.name for p in self.folder.iterdir() if p.name.startswith(('.promo-', 'product-promo-'))], [])

    def test_bundle_has_no_vendor_and_declares_no_timeline_registration(self):
        result = self.render()
        self.assertEqual(sorted(p.name for p in result.parent.iterdir()),
                         ['LICENSE', 'NOTICE.md', 'index.html', 'product-promo.mp4', 'promo.json', 'shot.mp4'])
        index = (result.parent/'index.html').read_text(encoding='utf-8')
        self.assertIn('data-no-timeline', index)
        self.assertNotIn('gsap', index.lower())

    def test_user_text_is_escaped_and_not_reinterpreted_as_template(self):
        title = '<b>&"\'$x ${width} 标题'
        result = self.render(title=title, subtitle='字幕 <i>$total</i>')
        index = (result.parent/'index.html').read_text(encoding='utf-8')
        self.assertIn(html.escape(title.strip()), index)
        self.assertIn(html.escape('字幕 <i>$total</i>'), index)
        self.assertNotIn('<b>', index)
        self.assertNotIn('<i>', index)

    def test_empty_subtitle_renders_empty_caption(self):
        index = (self.render(subtitle='').parent/'index.html').read_text(encoding='utf-8')
        self.assertIn('<span></span>', index)

    def test_source_bytes_and_job_are_untouched_and_each_success_is_a_new_directory(self):
        before = {n: hashlib.sha256((self.folder/n).read_bytes()).hexdigest() for n in ('01-shot.mp4', 'job.json')}
        first, second = self.render(), self.render()
        self.assertNotEqual(first.parent, second.parent)
        self.assertRegex(first.parent.name, r'^product-promo-[a-f0-9]{32}$')
        self.assertEqual(before, {n: hashlib.sha256((self.folder/n).read_bytes()).hexdigest() for n in before})

    def test_failed_render_leaves_no_partial_output_and_retry_succeeds(self):
        with patch.object(promo, '_run', side_effect=route(render=(1, b'', b'boom'))):
            with self.assertRaises(ValueError) as caught:
                self.render()
        self.assertIn('渲染阶段', str(caught.exception))
        self.assertIn('browser ensure --force', str(caught.exception))
        self.assertNotIn(str(self.folder), str(caught.exception))
        self.assertNotIn('boom', str(caught.exception))
        self.assertEqual(self.leftovers(), [])
        self.assertTrue(self.render().is_file())

    def test_timeout_and_invalid_output_are_failures_without_rename(self):
        with patch.object(promo, '_run', side_effect=route(render=(None, b'', b''))):
            with self.assertRaisesRegex(ValueError, '短片渲染超时'):
                self.render()
        self.assertEqual(self.leftovers(), [])
        self.output = probe(duration='4.500000', width=640)
        with self.assertRaisesRegex(ValueError, '输出校验失败'):
            self.render()
        self.assertEqual(self.leftovers(), [])

    def test_real_timeout_kills_render_group_and_leaves_no_staging(self):
        script = Path(self.tmp.name)/'slow-npx'
        script.write_text('#!/bin/sh\ncase "$*" in *browser*) exit 0;; esac\nsleep 30 &\nsleep 30\n')
        script.chmod(0o755)
        started = time.time()
        with patch.object(promo, '_require_tools', return_value=dict(TOOLS, npx=str(script))), \
                patch.object(promo, '_run', REAL_RUN):
            with self.assertRaisesRegex(ValueError, '超时'):
                promo.render_promo(self.folder, self.job, '标题', '', timeout=1)
        self.assertLess(time.time()-started, 20)
        self.assertEqual(self.leftovers(), [])

    def test_timeout_stderr_reaches_the_terminal_and_the_browser_gets_only_the_fixed_message(self):
        script = Path(self.tmp.name)/'stderr-npx'
        script.write_text('#!/bin/sh\ncase "$*" in *browser*) exit 0;; esac\necho RENDER-STDERR-MARK >&2\nsleep 60\n')
        script.chmod(0o755)
        captured = io.StringIO()
        with patch.object(promo, '_require_tools', return_value=dict(TOOLS, npx=str(script))), \
                patch.object(promo, '_run', REAL_RUN), contextlib.redirect_stderr(captured):
            with self.assertRaisesRegex(ValueError, '^短片渲染超时') as caught:
                promo.render_promo(self.folder, self.job, '标题', '', timeout=2)
        self.assertIn('RENDER-STDERR-MARK', captured.getvalue())
        self.assertNotIn('RENDER-STDERR-MARK', str(caught.exception))
        self.assertEqual(self.leftovers(), [])

    def test_unexpected_exception_still_cleans_staging(self):
        with patch.object(promo, '_run', side_effect=route(render=RuntimeError('x'))):
            with self.assertRaises(RuntimeError):
                self.render()
        self.assertEqual(self.leftovers(), [])

    def test_prepare_stage_runs_before_render_and_failure_leaves_nothing(self):
        calls = []
        def run(cmd, cwd, timeout):
            calls.append((tuple(cmd[-2:]), timeout))
            return route()(cmd, cwd, timeout)
        with patch.object(promo, '_run', side_effect=run):
            self.render()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], (('browser', 'ensure'), promo.PREPARE_TIMEOUT))
        self.assertEqual(calls[1], (('--output', 'product-promo.mp4'), promo.RENDER_TIMEOUT))

    def test_prepare_timeout_and_failure_are_staged_and_retryable(self):
        with patch.object(promo, '_run', side_effect=route(prepare=(None, b'', b''))):
            with self.assertRaisesRegex(ValueError, '首次准备渲染浏览器超时（HyperFrames 准备阶段）') as caught:
                self.render()
        self.assertIn('browser ensure', str(caught.exception))
        self.assertEqual(self.leftovers(), [])
        with patch.object(promo, '_run', side_effect=route(prepare=(2, b'', b'network'))):
            with self.assertRaisesRegex(ValueError, '准备渲染浏览器失败（HyperFrames 准备阶段）') as caught:
                self.render()
        self.assertIn('browser ensure --force', str(caught.exception))
        self.assertNotIn('network', str(caught.exception))
        self.assertEqual(self.leftovers(), [])
        self.assertTrue(self.render().is_file())

    def test_rotation_and_non_square_pixels_are_rejected(self):
        for kwargs in [{'rotate': '90'}, {'rotate': '-90'}, {'sar': '4:3'}]:
            with self.subTest(**kwargs), self.assertRaisesRegex(ValueError, '暂不支持旋转或非方形像素'):
                promo._source_info(probe(**kwargs))
        self.assertEqual(promo._source_info(probe(rotate='0', sar='1:1'))['width'], 672)

    def test_duration_falls_back_to_format_then_rejects_invalid(self):
        info = promo._source_info({'streams': [{'codec_type': 'video', 'width': 672, 'height': 448}],
                                   'format': {'duration': '2.5'}})
        self.assertEqual(info['duration'], 2.5)
        with self.assertRaisesRegex(ValueError, '时长无效'):
            promo._source_info({'streams': [{'codec_type': 'video', 'width': 672, 'height': 448,
                                             'duration': 'nan'}], 'format': {}})

    def test_missing_tools_and_old_node_have_actionable_chinese_errors(self):
        with patch.object(promo, '_require_tools', REAL_REQUIRE_TOOLS):
            with patch.object(promo.shutil, 'which', side_effect=lambda n: None if n == 'ffmpeg' else f'/x/{n}'):
                with self.assertRaisesRegex(ValueError, '未找到 ffmpeg，请安装 FFmpeg 后重新打开工作台'):
                    REAL_REQUIRE_TOOLS()
            with patch.object(promo.shutil, 'which', side_effect=lambda n: f'/x/{n}'), \
                    patch.object(promo.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '20.1.0\n', '')):
                with self.assertRaisesRegex(ValueError, 'Node.js 22'):
                    REAL_REQUIRE_TOOLS()


def detached_npx(tmp, tail):
    """Fake npx: starts a child in its own session whose argv carries this run's TMPDIR (the marker), then runs `tail`."""
    script = Path(tmp)/'npx'
    script.write_text('#!/bin/sh\n'
                      f'{sys.executable} -c "import os,time; os.setsid(); time.sleep(60)" "$TMPDIR" &\n'
                      'echo $! > child.pid\n' + tail + '\n')
    script.chmod(0o755)
    return script


def alive(pid):
    """Live (non-zombie) per ps, checked at once with no waiting."""
    for line in subprocess.run(['ps', '-A', '-o', 'pid=,stat='], capture_output=True, text=True).stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == str(pid): return not parts[1].startswith('Z')
    return False


def listed(pid):
    """Whether ps still lists the pid at all; a reaped process is not listed."""
    return str(pid) in subprocess.run(['ps', '-A', '-o', 'pid='], capture_output=True, text=True).stdout.split()


def gone(pid, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


class ProcessGroup(unittest.TestCase):
    def test_detached_child_is_reaped_when_the_render_times_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = promo._run([str(detached_npx(tmp, 'sleep 60'))], tmp, 3)
            self.assertIsNone(code)
            child = int((Path(tmp)/'child.pid').read_text())
        self.assertTrue(gone(child))

    def test_detached_child_left_by_npx_exiting_before_any_sample_is_reaped(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = promo._run([str(detached_npx(tmp, 'exit 0'))], tmp, 30)
            self.assertEqual(code, 0)
            child = int((Path(tmp)/'child.pid').read_text())
        self.assertTrue(gone(child))

    def test_unrelated_process_without_the_marker_is_never_signalled(self):
        unrelated = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)
        self.addCleanup(lambda: unrelated.kill() if unrelated.poll() is None else None)
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = promo._run([str(detached_npx(tmp, 'exit 0'))], tmp, 30)
            self.assertEqual(code, 0)
            child = int((Path(tmp)/'child.pid').read_text())
        self.assertTrue(gone(child))
        time.sleep(0.5)
        self.assertIsNone(unrelated.poll())

    def test_unmarked_member_of_npx_group_is_gone_when_run_returns_after_normal_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/'npx'
            script.write_text('#!/bin/sh\n'
                              f'{sys.executable} -c "import time; time.sleep(60)" &\n'
                              'echo $! > child.pid\nexit 0\n')
            script.chmod(0o755)
            code, _, _ = promo._run([str(script)], tmp, 30)
            self.assertEqual(code, 0)
            child = int((Path(tmp)/'child.pid').read_text())
        self.assertFalse(alive(child))

    def test_unmarked_member_of_npx_group_that_ignores_term_is_killed_on_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/'npx'
            script.write_text('#!/bin/sh\n'
                              f'{sys.executable} -c "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)" &\n'
                              'echo $! > child.pid\nsleep 60\n')
            script.chmod(0o755)
            started = time.time()
            code, _, _ = promo._run([str(script)], tmp, 2)
            self.assertIsNone(code)
            self.assertLess(time.time() - started, 30)
            child = int((Path(tmp)/'child.pid').read_text())
        self.assertFalse(alive(child))

    def test_scan_failure_during_cleanup_still_kills_the_group_and_reaps_the_leader(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/'npx'
            script.write_text('#!/bin/sh\ntrap "" TERM\n'
                              f'{sys.executable} -c "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)" &\n'
                              'echo $! > child.pid\necho $$ > leader.pid\nsleep 60\n')
            script.chmod(0o755)
            started = time.time()
            with patch.object(promo, '_marked', side_effect=OSError('ps scan failed with exit 1')):
                with self.assertRaises(OSError):
                    promo._run([str(script)], tmp, 2)
            self.assertLess(time.time() - started, 30)
            child = int((Path(tmp)/'child.pid').read_text())
            leader = int((Path(tmp)/'leader.pid').read_text())
        self.assertFalse(alive(child))
        self.assertFalse(listed(leader))

    def test_leader_that_exited_before_registration_is_not_an_error(self):
        leader = subprocess.Popen(['sh', '-c', 'exit 3'], start_new_session=True)
        time.sleep(0.3)
        self.assertTrue(promo._wait_exit(leader.pid, 1))
        self.assertEqual(leader.wait(), 3)

    def test_wait_exit_reports_a_timeout_while_the_leader_runs(self):
        leader = subprocess.Popen(['sleep', '5'], start_new_session=True)
        try:
            self.assertFalse(promo._wait_exit(leader.pid, 0.5))
        finally:
            leader.kill()
            leader.wait()

    def test_failed_process_scan_is_a_cleanup_failure_not_an_empty_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/'npx'
            script.write_text('#!/bin/sh\nexit 0\n')
            script.chmod(0o755)
            with patch.object(promo, '_ps', side_effect=OSError('ps scan failed with exit 1')):
                with self.assertRaises(OSError):
                    promo._run([str(script)], tmp, 30)
        failed = subprocess.CompletedProcess(['ps'], 1, '', 'boom')
        with patch.object(promo.subprocess, 'run', return_value=failed):
            with self.assertRaisesRegex(OSError, 'ps scan failed'):
                promo._ps('pid=')

    def test_hyperframes_telemetry_and_update_checks_are_disabled_for_child_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/'npx'
            script.write_text('#!/bin/sh\nenv > "$0.env"\n')
            script.chmod(0o755)
            promo._run([str(script)], tmp, 10)
            env = dict(line.split('=', 1) for line in (Path(tmp)/'npx.env').read_text().splitlines() if '=' in line)
        self.assertEqual(env['HYPERFRAMES_NO_TELEMETRY'], '1')
        self.assertEqual(env['DO_NOT_TRACK'], '1')
        self.assertEqual(env['HYPERFRAMES_NO_UPDATE_CHECK'], '1')

    def test_timeout_kills_the_whole_process_group(self):
        script = ("import subprocess,sys,time\n"
                  "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\n"
                  "open('child.pid','w').write(str(p.pid))\n"
                  "time.sleep(60)\n")
        with tempfile.TemporaryDirectory() as tmp:
            started = time.time()
            code, _, _ = promo._run([sys.executable, '-c', script], tmp, 2)
            self.assertIsNone(code)
            self.assertLess(time.time()-started, 20)
            child = int((Path(tmp)/'child.pid').read_text())
        for _ in range(50):
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        self.fail('grandchild survived the process-group kill')


class PromoHTTP(unittest.TestCase):
    def setUp(self):
        self.origin = 'http://localhost:5173'
        self.pair = 'p'*43
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), agent.Handler)
        self.server.origin = self.origin
        self.server.pair = self.pair
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def post(self, auth=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=10)
        body = json.dumps({'scope': 'github', 'action': 'promo', 'id': 'a'*32, 'title': 't', 'subtitle': ''})
        conn.request('POST', '/api', body=body, headers={
            'Origin': self.origin, 'Content-Type': 'application/json',
            'Authorization': auth or 'Bearer '+self.pair})
        return conn, conn.getresponse()

    def test_render_error_is_json_400_with_cors(self):
        with patch.object(agent, 'dispatch', side_effect=agent.Refused('短片渲染失败（HyperFrames 渲染阶段）')):
            conn, resp = self.post()
            payload = json.loads(resp.read())
        self.assertEqual(resp.status, 400)
        self.assertEqual(resp.getheader('Access-Control-Allow-Origin'), self.origin)
        self.assertIn('渲染阶段', payload['error'])

    def test_success_streams_exact_bytes_with_cors(self):
        video = Path(self.tmp.name)/'product-promo.mp4'
        video.write_bytes(b'VIDEO'*1000)
        with patch.object(agent, 'dispatch', return_value=video):
            conn, resp = self.post()
            body = resp.read()
        self.assertEqual(resp.status, 200)
        self.assertEqual(body, video.read_bytes())
        self.assertEqual(resp.getheader('Content-Type'), 'video/mp4')
        self.assertEqual(resp.getheader('Access-Control-Allow-Origin'), self.origin)

    def test_client_disconnect_mid_body_does_not_append_json(self):
        video = Path(self.tmp.name)/'product-promo.mp4'
        video.write_bytes(b'V'*(1024*1024))

        def broken_copy(src, dst, *args, **kwargs):
            dst.write(b'PARTIAL')
            raise BrokenPipeError()
        with patch.object(agent, 'dispatch', return_value=video), patch.object(agent.shutil, 'copyfileobj', side_effect=broken_copy):
            conn, resp = self.post()
            try:
                body = resp.read()
            except http.client.IncompleteRead as partial:
                body = partial.partial
        self.assertEqual(resp.status, 200)
        self.assertNotIn(b'"error"', body)
        conn, resp = self.post(auth='Bearer wrong')
        self.assertEqual(resp.status, 403)

    def test_job_outside_requested_scope_is_rejected(self):
        with tempfile.TemporaryDirectory() as home, patch.object(Path, 'home', return_value=Path(home)):
            buf = io.BytesIO()
            Image.new('RGB', (3, 2)).save(buf, 'PNG')
            image = base64.b64encode(buf.getvalue()).decode()
            m = agent.create('github', dict(first=image, last=None, prompt='p', size='672x448', seed=1))
            with self.assertRaisesRegex(ValueError, '不在当前工作区'):
                agent.dispatch(dict(scope='work', action='promo', id=m['id'], title='t', subtitle=''))


class PromoIsolation(unittest.TestCase):
    """Physical workspace checks: a request may only reach a job that lives under its own scope root."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = patch.object(Path, 'home', return_value=Path(self.tmp.name))
        home.start(); self.addCleanup(home.stop)
        render = patch.object(agent, 'render_promo', return_value=(Path(self.tmp.name)/'out.mp4', {}))
        self.render = render.start(); self.addCleanup(render.stop)
        buf = io.BytesIO(); Image.new('RGB', (3, 2)).save(buf, 'PNG')
        self.data = dict(first=base64.b64encode(buf.getvalue()).decode(), last=None, prompt='p', size='672x448', seed=1)
        self.meta = self.job('github')

    def job(self, scope):
        m = agent.create(scope, self.data)
        folder = agent.local_root(scope)/m['id']
        meta = json.loads((folder/'job.json').read_text()); meta['state'] = 'done'
        (folder/'job.json').write_text(json.dumps(meta))
        (folder/'01-shot.mp4').write_bytes(b'SHOT')
        return m

    def request(self, task, scope='github'):
        return agent.dispatch(dict(scope=scope, action='promo', id=task, title='标题', subtitle=''))

    def assertRejected(self):
        with self.assertRaisesRegex(ValueError, '任务不存在或不在当前工作区'):
            self.request(self.meta['id'])
        self.render.assert_not_called()

    def test_same_scope_job_is_accepted_for_both_workspaces(self):
        self.request(self.meta['id'])
        self.render.assert_called_once()
        work = self.job('work')
        self.request(work['id'], scope='work')
        self.assertEqual(self.render.call_count, 2)

    def test_task_directory_symlinked_into_another_workspace_is_rejected(self):
        work = self.job('work')
        os.symlink(agent.local_root('work')/work['id'], agent.local_root('github')/work['id'])
        with self.assertRaisesRegex(ValueError, '不在当前工作区'):
            self.request(work['id'])
        self.render.assert_not_called()

    def test_shot_symlinked_to_an_outside_file_is_rejected(self):
        folder = agent.local_root('github')/self.meta['id']
        outside = Path(self.tmp.name)/'outside.mp4'; outside.write_bytes(b'X')
        (folder/'01-shot.mp4').unlink(); os.symlink(outside, folder/'01-shot.mp4')
        self.assertRejected()

    def test_job_json_symlink_is_rejected(self):
        folder = agent.local_root('github')/self.meta['id']
        copy = Path(self.tmp.name)/'job-copy.json'; copy.write_text((folder/'job.json').read_text())
        (folder/'job.json').unlink(); os.symlink(copy, folder/'job.json')
        self.assertRejected()

    def test_job_scope_that_disagrees_with_the_folder_is_rejected(self):
        folder = agent.local_root('github')/self.meta['id']
        meta = json.loads((folder/'job.json').read_text()); meta['scope'] = 'work'
        (folder/'job.json').write_text(json.dumps(meta))
        self.assertRejected()

    def test_job_id_that_disagrees_with_the_request_is_rejected(self):
        folder = agent.local_root('github')/self.meta['id']
        meta = json.loads((folder/'job.json').read_text()); meta['id'] = 'b'*32
        (folder/'job.json').write_text(json.dumps(meta))
        self.assertRejected()

    def test_work_root_symlinked_to_the_github_root_rejects_a_github_job(self):
        work_root = agent.local_root('work')
        work_root.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(agent.local_root('github'), work_root)
        with self.assertRaisesRegex(ValueError, '不在当前工作区'):
            agent.owned_job('work', self.meta['id'])
        with self.assertRaisesRegex(ValueError, '不在当前工作区'):
            agent.owned_job('github', self.meta['id'])


class PromoSafety(unittest.TestCase):
    """Only fixed Chinese stage messages may reach the browser for system failures on the promo path."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = patch.object(Path, 'home', return_value=Path(self.tmp.name))
        home.start(); self.addCleanup(home.stop)
        buf = io.BytesIO(); Image.new('RGB', (3, 2)).save(buf, 'PNG')
        m = agent.create('github', dict(first=base64.b64encode(buf.getvalue()).decode(), last=None,
                                        prompt='p', size='672x448', seed=1))
        self.id = m['id']
        folder = agent.local_root('github')/self.id
        meta = json.loads((folder/'job.json').read_text()); meta['state'] = 'done'
        (folder/'job.json').write_text(json.dumps(meta))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=672x448:rate=24',
                        '-t', '1', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(folder/'01-shot.mp4')], check=True)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), agent.Handler)
        self.server.origin = 'http://localhost:5173'; self.server.pair = 'p'*43
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=20)
        body = json.dumps({'scope': 'github', 'action': 'promo', 'id': self.id, 'title': '标题', 'subtitle': ''})
        conn.request('POST', '/api', body=body, headers={'Origin': self.server.origin,
                     'Content-Type': 'application/json', 'Authorization': 'Bearer '+self.server.pair})
        resp = conn.getresponse()
        return resp, resp.read().decode()

    def assertNoLocalPaths(self, text):
        self.assertNotIn(self.tmp.name, text)
        self.assertNotIn('/Users/', text)

    def test_spawn_permission_error_returns_fixed_stage_message(self):
        npx = shutil.which('npx')
        def denied(cmd, *args, **kwargs):
            if cmd[0] == npx: raise PermissionError(13, 'Permission denied', cmd[0])
            return REAL_POPEN(cmd, *args, **kwargs)
        with patch.object(promo.subprocess, 'Popen', side_effect=denied):
            resp, text = self.post()
        self.assertEqual(resp.status, 400)
        self.assertEqual(json.loads(text)['error'], promo.PREPARE_FAILED_MSG)
        self.assertNoLocalPaths(text)

    def test_output_removed_after_publish_returns_fixed_message(self):
        gone = Path(self.tmp.name)/'gone'/'product-promo.mp4'
        with patch.object(agent, 'render_promo', return_value=(gone, {})):
            resp, text = self.post()
        self.assertEqual(resp.status, 400)
        self.assertEqual(json.loads(text)['error'], agent.PROMO_OPEN_FAILED)
        self.assertNoLocalPaths(text)


@unittest.skipUnless(os.environ.get('H3_REAL_RENDER'), 'set H3_REAL_RENDER=1 to run HyperFrames 0.8.123')
class PromoRealRender(unittest.TestCase):
    def render_sample(self, audio):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)/('b'*32)
        folder.mkdir()
        src = folder/'01-shot.mp4'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=672x448:rate=24']
        if audio: cmd += ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000']
        cmd += ['-t', '2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p']
        cmd += ['-c:a', 'aac', '-shortest'] if audio else ['-an']
        subprocess.run(cmd + [str(src)], check=True)
        before = hashlib.sha256(src.read_bytes()).hexdigest()
        result, _ = promo.render_promo(folder, {'state': 'done'}, '真实标题', '真实字幕')
        self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), before)
        return result

    def check(self, result, audio):
        info = promo._probe(result, shutil.which('ffprobe'))
        video = next(s for s in info['streams'] if s['codec_type'] == 'video')
        self.assertEqual((int(video['width']), int(video['height'])), (672, 448))
        self.assertAlmostEqual(float(info['format']['duration']), 4.5, delta=2/24)
        self.assertEqual(any(s['codec_type'] == 'audio' for s in info['streams']), audio)

    def test_silent_clip_renders_video_only(self):
        self.check(self.render_sample(audio=False), audio=False)

    def test_audible_clip_renders_audio_track(self):
        self.check(self.render_sample(audio=True), audio=True)


if __name__ == '__main__':
    unittest.main()
