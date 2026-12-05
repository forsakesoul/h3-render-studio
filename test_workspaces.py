import base64
import hashlib
import http.client
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import agent
from demo import create_demo


class Studio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = patch.object(Path,'home',return_value=Path(self.tmp.name))
        home.start();self.addCleanup(home.stop)
        b=io.BytesIO();Image.new('RGB',(3,2)).save(b,'PNG')
        self.image=base64.b64encode(b.getvalue()).decode()
        self.data=dict(first=self.image,last=self.image,prompt='固定镜头',size='672x448',seed=1)

    def test_files_are_scoped_and_last_frame_is_wired(self):
        for scope in agent.SCOPES:
            m=agent.dispatch(dict(scope=scope,action='save',**self.data))
            jobs=agent.dispatch(dict(scope=scope,action='list'))['jobs']
            self.assertEqual([m['id']],[j['id'] for j in jobs])
            folder=agent.local_root(scope)/m['id']
            with zipfile.ZipFile(folder/'input.zip') as z:
                self.assertEqual(set(z.namelist()),{'job.json','first.png','last.png','01-shot.json'})
                graph=json.loads(z.read('01-shot.json'))
                shot=next(n for n in graph['nodes'] if n['type']=='MiniMaxH3ImageToVideo')
                self.assertTrue(next(i for i in shot['inputs'] if i['name']=='last_frame')['link'])

    def test_company_workspace_rejects_drive_actions(self):
        for action in ('submit','sync','connect','colab_status','colab_start','colab_stop','colab_url'):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError,'公司 Drive'):
                agent.dispatch({'scope':'work','action':action})

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs ffmpeg')
    def test_demo_is_a_finished_local_shot(self):
        folder = create_demo()
        work = agent.dispatch({'scope': 'work', 'action': 'list'})['jobs']
        self.assertEqual([(job['id'], job['state']) for job in work], [(folder.name, 'done')])
        self.assertFalse(agent.local_root('github').exists())
        with Image.open(folder / '01-shot.png') as cover:
            self.assertEqual(cover.size, (672, 448))
        info = agent.dispatch({'scope': 'work', 'action': 'probe', 'id': folder.name})
        self.assertEqual(info, {'width': 672, 'height': 448, 'duration': 2.0, 'audio': False})

    def test_export_presets_keep_supported_sampler_dimensions(self):
        from workflow import RENDER_SIZE
        sizes = set(json.loads((agent.HERE/'web'/'sizes.json').read_text()))
        self.assertEqual(sizes, set(RENDER_SIZE))
        self.assertIn('1920x1080', sizes)
        for size, native in RENDER_SIZE.items():
            m = agent.create('github', dict(self.data, size=size))
            folder = agent.local_root('github')/m['id']
            graph = json.loads((folder/'01-shot.json').read_text())
            shot = next(n for n in graph['nodes'] if n['type']=='MiniMaxH3ImageToVideo')
            self.assertEqual(shot['widgets_values'][1:3], list(map(int,native.split('x'))))
            self.assertEqual(m['size'], size)

    def test_invalid_inputs_do_not_create_entries(self):
        for edit in [{'size':'624x416'},{'prompt':' '},{'seed':-2},{'first':'!!!'}]:
            with self.assertRaises(ValueError):agent.create('github',dict(self.data,**edit))
        with self.assertRaises(ValueError):agent.local_root('../github')
        self.assertFalse(agent.local_root('github').exists())

    def test_explainer_packs_project_and_queues_with_kind(self):
        project=Path(self.tmp.name)/'film'
        (project/'composition').mkdir(parents=True);(project/'out').mkdir();(project/'.motion-use-asr').mkdir()
        (project/'film.json').write_text(json.dumps({'name':'讲解','formats':['3840x2160'],'shots':[{'id':'a'}]}))
        (project/'composition'/'draw.js').write_text('x');(project/'out'/'big.mp4').write_text('x');(project/'.motion-use-asr'/'c').write_text('x')
        m=agent.create_explainer('github',project)
        self.assertEqual((m['kind'],m['prompt'],m['size'],m['state']),('explainer','讲解','3840x2160','draft'))
        folder=agent.local_root('github')/m['id']
        with zipfile.ZipFile(folder/'input.zip') as z:
            self.assertEqual(set(z.namelist()),{'job.json','project/film.json','project/composition/draw.js'})
        self.assertEqual([m['id']],[j['id'] for j in agent.dispatch(dict(scope='github',action='list'))['jobs']])
        calls=[]
        def request(path,method='GET',body=None,*a,**kw):
            calls.append(body)
            return {'ids':['r','c']} if 'generateIds' in path else {'files':[{'id':'q'}]} if 'files?' in path else {}
        with patch.object(agent.drive,'request',side_effect=request),patch.object(agent.drive,'queue',return_value='q'):
            self.assertEqual(agent.submit(folder,m)['state'],'queued')
        self.assertIn(b'"kind": "explainer"',calls[-1])
        with self.assertRaises(ValueError):agent.dispatch(dict(scope='github',action='connect',kind='gpu'))

    def test_sync_requires_matching_checksums(self):
        m=agent.create('github',self.data);folder=agent.local_root('github')/m['id']
        m.update(remote='id',state='running');agent.save(m,folder)
        prop=dict(state='done',png='image',mp4='video',pngMD5=hashlib.md5(b'image').hexdigest(),mp4MD5='wrong')
        def get(path,**kw):
            if kw.get('binary'):return b'image' if 'image' in path else b'video'
            return {'appProperties':prop}
        with patch.object(agent.drive,'request',side_effect=get):
            with self.assertRaises(ValueError):agent.sync(folder,m)
            self.assertEqual(json.loads((folder/'job.json').read_text())['state'],'running')
            prop['mp4MD5']=hashlib.md5(b'video').hexdigest()
            self.assertEqual(agent.sync(folder,m)['state'],'done')
            self.assertEqual((folder/'01-shot.mp4').read_bytes(),b'video')


class StudioV2(unittest.TestCase):
    """Connector contract for the V2 web: handshake, promo listing, media, compose, probe and reveal."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = patch.object(Path,'home',return_value=Path(self.tmp.name))
        home.start();self.addCleanup(home.stop)
        b=io.BytesIO();Image.new('RGB',(3,2)).save(b,'PNG')
        self.data=dict(first=base64.b64encode(b.getvalue()).decode(),last=None,prompt='p',size='672x448',seed=1)
        self.origin='http://localhost:5173'
        self.server=agent.ConnectorServer(('127.0.0.1',0),agent.Handler)
        self.server.origin=self.origin;self.server.pair='p'*43
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)

    def call(self,body,origin=None,auth=None,timeout=10):
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_address[1],timeout=timeout)
        conn.request('POST','/api',body=json.dumps(body),headers={
            'Origin':origin or self.origin,'Content-Type':'application/json',
            'Authorization':auth or 'Bearer '+self.server.pair})
        resp=conn.getresponse();raw=resp.read();conn.close()
        return resp.status,resp.getheader('Content-Type'),raw

    def test_hosted_launch_requires_native_grant_and_separate_origin_token(self):
        self.server.origin = agent.LOCAL_ORIGIN
        self.server.hosted_pair = 'h'*43
        nonce = uuid.uuid4().hex

        def exchange(origin=agent.HOSTED_ORIGIN, host='127.0.0.1:18766'):
            conn = http.client.HTTPConnection(*self.server.server_address)
            conn.request('POST', '/pair', headers={'Host':host, 'Origin':origin, 'X-H3-Launch':nonce})
            response = conn.getresponse()
            result = response.status, json.loads(response.read())
            conn.close()
            return result

        self.assertEqual(exchange()[0], 403)
        agent.approve_launch(nonce)
        self.assertEqual(exchange(origin='https://example.org')[0], 403)
        self.assertEqual(exchange(host='localhost')[0], 403)
        self.assertEqual(exchange(), (200, {'pair':self.server.hosted_pair}))
        self.assertEqual(exchange()[0], 403)
        for origin, token, expected in (
            (agent.HOSTED_ORIGIN, self.server.hosted_pair, 200),
            (agent.HOSTED_ORIGIN, self.server.pair, 403),
            (agent.LOCAL_ORIGIN, self.server.hosted_pair, 403),
        ):
            self.assertEqual(self.call({'scope':'github','action':'list'}, origin=origin,
                                       auth='Bearer '+token)[0], expected)
        agent.approve_launch(nonce)
        with patch('agent.time.time',return_value=time.time()+agent.LAUNCH_TTL+5):
            self.assertEqual(exchange()[0], 403)

    def test_shutdown_requires_pairing_and_waits_for_idle(self):
        stop = {'action':'shutdown'}
        self.assertEqual(self.call(stop, auth='Bearer invalid')[0], 403)
        self.assertEqual(self.call(stop, origin='https://example.org')[0], 403)
        payload = json.dumps({'scope':'github','action':'list'}).encode()
        partial = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(partial.close)
        partial.putrequest('POST','/api')
        partial.putheader('Content-Length',str(len(payload)))
        partial.putheader('Origin',self.origin)
        partial.putheader('Authorization','Bearer '+self.server.pair)
        partial.endheaders(payload[:1])
        deadline = time.monotonic()+5
        while not self.server.active_requests and time.monotonic()<deadline:
            time.sleep(.01)
        self.assertEqual(self.call(stop)[0], 409)
        partial.send(payload[1:])
        response = partial.getresponse()
        self.assertEqual(response.status, 200)
        response.read()
        partial.close()
        entered, resume = threading.Event(), threading.Event()
        def busy(data):
            entered.set()
            resume.wait(5)
            return {}
        with patch.object(agent,'dispatch',side_effect=busy):
            worker = threading.Thread(target=self.call, args=({'action':'save'},))
            worker.start()
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.call(stop)[0], 409)
            finally:
                resume.set()
                worker.join(5)
        self.assertEqual(self.call(stop)[0], 200)
        with self.assertRaises(ConnectionRefusedError):
            self.call({'action':'list'})
        with agent.ConnectorServer(self.server.server_address, agent.Handler):
            pass

    def done_job(self,scope='github'):
        m=agent.create(scope,self.data);folder=agent.local_root(scope)/m['id']
        meta=json.loads((folder/'job.json').read_text());meta['state']='done';agent.save(meta,folder)
        (folder/'01-shot.mp4').write_bytes(b'SHOT')
        return m['id'],folder

    def publish(self,folder,body=b'MP4'):
        pid=uuid.uuid4().hex;d=folder/('product-promo-'+pid);d.mkdir()
        (d/'product-promo.mp4').write_bytes(body)
        return pid,d

    def meta(self,pid,created,**over):
        m=dict(id=pid,title='标题',subtitle='字幕',created=created,duration=4.5,width=672,height=448,audio=False)
        m.update(over);return m

    def test_list_reports_features_and_only_clean_promos(self):
        jid,folder=self.done_job()
        good,d=self.publish(folder);(d/'promo.json').write_text(json.dumps(self.meta(good,1)))
        legacy,_=self.publish(folder)
        bad,d=self.publish(folder);(d/'promo.json').write_text('{not json')
        mism,d=self.publish(folder);(d/'promo.json').write_text(json.dumps(self.meta('f'*32,5)))
        link,d=self.publish(folder);other=Path(self.tmp.name)/'outside.json';other.write_text(json.dumps(self.meta(link,6)))
        os.symlink(other,d/'promo.json')
        linked=folder/('product-promo-'+'c'*32);linked.mkdir();outside=Path(self.tmp.name)/'outside.mp4';outside.write_bytes(b'X')
        os.symlink(outside,linked/'product-promo.mp4');(linked/'promo.json').write_text(json.dumps(self.meta('c'*32,7)))
        (folder/('product-promo-'+'d'*32)).write_bytes(b'file, not a folder')
        (folder/('product-promo-'+'e'*32)).mkdir()
        row=agent.dispatch(dict(scope='github',action='list'))
        self.assertEqual(row['features'],['compose','media','probe','shutdown'])
        promos=row['jobs'][0]['promos']
        self.assertEqual([p['id'] for p in promos],[legacy,good])
        self.assertTrue(promos[0]['legacy'])
        self.assertEqual(promos[1]['title'],'标题')

    def test_job_directory_behind_a_link_is_not_listed(self):
        jid,folder=self.done_job()
        os.symlink(folder,agent.local_root('github')/('a'*32))
        rows=agent.dispatch(dict(scope='github',action='list'))['jobs']
        self.assertEqual([r['id'] for r in rows],[jid])

    def test_list_skips_rows_that_fail_ownership_and_keeps_good_rows(self):
        good,_=self.done_job('work')
        fid=uuid.uuid4().hex;fold=agent.local_root('work')/fid;fold.mkdir(parents=True)
        meta=dict(id=fid,scope='github',prompt='p',size='672x448',seed=1,ending=False,created=1,state='done')
        (fold/'job.json').write_text(json.dumps(meta));(fold/'01-shot.mp4').write_bytes(b'X')
        self.publish(fold)
        s,_,raw=self.call(dict(scope='work',action='list'))
        self.assertEqual(s,200)
        ids=[r['id'] for r in json.loads(raw)['jobs']]
        self.assertIn(good,ids);self.assertNotIn(fid,ids)

    def test_job_json_fifo_does_not_block_list_or_owned_job(self):
        jid,folder=self.done_job();good,_=self.done_job()
        os.remove(folder/'job.json');os.mkfifo(folder/'job.json')
        s,_,raw=self.call(dict(scope='github',action='list'),timeout=5)
        self.assertEqual(s,200)
        self.assertEqual([r['id'] for r in json.loads(raw)['jobs']],[good])
        errors=[]
        def probe():
            try: agent.owned_job('github',jid)
            except ValueError as e: errors.append(e)
        t=threading.Thread(target=probe,daemon=True);t.start();t.join(5)
        self.assertFalse(t.is_alive(),'owned_job blocked on a FIFO job.json')
        self.assertEqual(len(errors),1)

    def test_row_without_created_is_skipped_and_neighbours_still_listed(self):
        bad,folder=self.done_job();good,_=self.done_job()
        meta=json.loads((folder/'job.json').read_text());del meta['created'];(folder/'job.json').write_text(json.dumps(meta))
        s,_,raw=self.call(dict(scope='github',action='list'),timeout=5)
        self.assertEqual(s,200)
        self.assertEqual([r['id'] for r in json.loads(raw)['jobs']],[good])

    def test_promo_with_integer_beyond_float_range_is_skipped_not_fatal(self):
        jid,folder=self.done_job();pid,d=self.publish(folder)
        (d/'promo.json').write_text(json.dumps(self.meta(pid,1,duration=10**400)))
        s,_,raw=self.call(dict(scope='github',action='list'),timeout=5)
        self.assertEqual(s,200)
        row=[r for r in json.loads(raw)['jobs'] if r['id']==jid][0]
        self.assertEqual(row['promos'],[])

    def test_row_with_non_text_reason_is_skipped_and_neighbours_still_listed(self):
        bad,folder=self.done_job();good,_=self.done_job()
        meta=json.loads((folder/'job.json').read_text());meta['reason']={'x':1};(folder/'job.json').write_text(json.dumps(meta))
        s,_,raw=self.call(dict(scope='github',action='list'),timeout=5)
        self.assertEqual(s,200)
        self.assertEqual([r['id'] for r in json.loads(raw)['jobs']],[good])

    def test_input_rejection_keeps_its_business_message(self):
        s,_,raw=self.call(dict(self.data,scope='github',action='save',size='999x999'),timeout=10)
        self.assertEqual((s,json.loads(raw)['error']),(400,'不支持的画布'))

    def test_unreadable_png_is_an_input_rejection(self):
        s,_,raw=self.call(dict(self.data,scope='github',action='save',first='!!!not-base64'),timeout=10)
        self.assertEqual((s,json.loads(raw)['error']),(400,agent.PNG_UNREADABLE))

    def test_corrupt_image_bytes_are_an_input_rejection(self):
        bad=base64.b64encode(b'definitely not a png').decode()
        s,_,raw=self.call(dict(self.data,scope='github',action='save',first=bad),timeout=10)
        self.assertEqual((s,json.loads(raw)['error']),(400,agent.PNG_UNREADABLE))

    def test_unexpected_image_library_failure_is_internal(self):
        with patch.object(agent.Image,'open',side_effect=RuntimeError('解码器内部故障')):
            s,_,raw=self.call(dict(self.data,scope='github',action='save'),timeout=10)
        self.assertEqual((s,json.loads(raw)['error']),(400,agent.OPERATION_FAILED))

    def test_unexpected_internal_error_gets_the_fixed_operation_message(self):
        with patch.object(agent,'build_graph',side_effect=ValueError('内部细节不应出现')):
            s,_,raw=self.call(dict(self.data,scope='github',action='save'),timeout=10)
        self.assertEqual((s,json.loads(raw)['error']),(400,agent.OPERATION_FAILED))
        self.assertNotIn('内部细节'.encode(),raw)

    def test_reveal_with_fifo_job_json_returns_bounded(self):
        jid,folder=self.done_job()
        os.remove(folder/'job.json');os.mkfifo(folder/'job.json')
        for body in (dict(action='reveal',id=jid),dict(action='reveal',id=jid,promo='a'*32)):
            with self.subTest(body=body):
                s,_,raw=self.call(dict(body,scope='github'),timeout=5)
                self.assertEqual(s,400)

    def test_promo_json_with_non_finite_numbers_is_not_listed(self):
        jid,folder=self.done_job();pid,d=self.publish(folder)
        (d/'promo.json').write_text(json.dumps(self.meta(pid,1)).replace('4.5','NaN'))
        s,_,raw=self.call(dict(scope='github',action='list'))
        row=[r for r in json.loads(raw)['jobs'] if r['id']==jid][0]
        self.assertEqual(row['promos'],[])

    def test_non_string_ids_and_malformed_bodies_get_fixed_messages(self):
        jid,_=self.done_job()
        s,_,raw=self.call(dict(scope='github',action='media',id=['x'],kind='shot'))
        self.assertEqual((s,json.loads(raw)['error']),(400,'任务 ID 无效'))
        s,_,raw=self.call(dict(scope='github',action='media',id=jid,kind=['shot']))
        self.assertEqual((s,json.loads(raw)['error']),(400,'媒体类型无效'))
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_address[1],timeout=10)
        conn.request('POST','/api',body=b'[1]',headers={'Origin':self.origin,'Content-Type':'application/json',
                     'Authorization':'Bearer '+self.server.pair})
        resp=conn.getresponse();raw=resp.read();conn.close()
        self.assertEqual((resp.status,json.loads(raw)['error']),(400,'请求格式无效'))

    def test_media_fifo_leaf_returns_fixed_message_without_blocking(self):
        jid,folder=self.done_job();os.remove(folder/'01-shot.mp4');os.mkfifo(folder/'01-shot.mp4')
        s,_,raw=self.call(dict(scope='github',action='media',id=jid,kind='shot'),timeout=5)
        self.assertEqual(s,400)
        self.assertIn('媒体文件不存在或不可读'.encode(),raw)

    def test_media_serves_fixed_files_and_refuses_links_and_non_files(self):
        jid,folder=self.done_job();pid,d=self.publish(folder,b'PROMO')
        s,t,raw=self.call(dict(scope='github',action='media',id=jid,kind='shot'))
        self.assertEqual((s,t,raw),(200,'video/mp4',b'SHOT'))
        s,t,raw=self.call(dict(scope='github',action='media',id=jid,kind='first'))
        self.assertEqual((s,t,raw),(200,'image/png',(folder/'first.png').read_bytes()))
        s,t,raw=self.call(dict(scope='github',action='media',id=jid,kind='promo',promo=pid))
        self.assertEqual((s,t,raw),(200,'video/mp4',b'PROMO'))
        refused=[dict(scope='github',action='media',id=jid,kind='nope'),
                 dict(scope='github',action='media',id=jid,kind='promo',promo='../x'),
                 dict(scope='github',action='media',id=jid,kind='promo',promo='b'*32),
                 dict(scope='github',action='media',id=jid,kind='cover'),
                 dict(scope='work',action='media',id=jid,kind='shot')]
        for body in refused:
            with self.subTest(body=body):
                s,_,raw=self.call(body)
                self.assertEqual(s,400)
                self.assertNotIn(self.tmp.name.encode(),raw)
        os.remove(folder/'01-shot.mp4');os.symlink(Path(self.tmp.name)/'outside.mp4',folder/'01-shot.mp4')
        (Path(self.tmp.name)/'outside.mp4').write_bytes(b'X')
        self.assertEqual(self.call(dict(scope='github',action='media',id=jid,kind='shot'))[0],400)
        os.remove(folder/'01-shot.mp4');(folder/'01-shot.mp4').mkdir()
        s,_,raw=self.call(dict(scope='github',action='media',id=jid,kind='shot'))
        self.assertEqual(s,400)
        self.assertNotIn(self.tmp.name.encode(),raw)

    def test_media_requires_pairing_and_the_local_origin(self):
        jid,_=self.done_job();body=dict(scope='github',action='media',id=jid,kind='shot')
        self.assertEqual(self.call(body,auth='Bearer wrong')[0],403)
        self.assertEqual(self.call(body,origin='https://evil.example')[0],403)

    def test_compose_returns_metadata_and_does_not_wait_for_the_global_lock(self):
        jid,folder=self.done_job();meta=self.meta('a'*32,9)
        with patch.object(agent,'render_promo',return_value=(folder/'x.mp4',meta)):
            agent.lock.acquire()
            try: s,t,raw=self.call(dict(scope='github',action='compose',id=jid,title='标题',subtitle=''))
            finally: agent.lock.release()
        self.assertEqual(s,200)
        self.assertIn('application/json',t)
        self.assertEqual(json.loads(raw),meta)

    def test_promo_action_still_streams_the_mp4(self):
        jid,folder=self.done_job();out=folder/'out.mp4';out.write_bytes(b'MP4DATA')
        with patch.object(agent,'render_promo',return_value=(out,{})):
            s,t,raw=self.call(dict(scope='github',action='promo',id=jid,title='标题',subtitle=''))
        self.assertEqual((s,t,raw),(200,'video/mp4',b'MP4DATA'))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'needs ffmpeg')
    def test_probe_reads_a_done_shot_and_refuses_unfinished_ones(self):
        m=agent.create('github',self.data);draft=agent.local_root('github')/m['id']
        (draft/'01-shot.mp4').write_bytes(b'X')
        with self.assertRaisesRegex(ValueError,'镜头尚未完成'):
            agent.dispatch(dict(scope='github',action='probe',id=m['id']))
        jid,folder=self.done_job()
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc=size=672x448:rate=24','-t','1',
                        '-pix_fmt','yuv420p',str(folder/'01-shot.mp4')],check=True)
        info=agent.dispatch(dict(scope='github',action='probe',id=jid))
        self.assertEqual((info['width'],info['height'],info['audio']),(672,448,False))
        self.assertAlmostEqual(info['duration'],1.0,delta=0.1)

    def test_reveal_promo_opens_only_a_real_promo_folder(self):
        jid,folder=self.done_job();pid,d=self.publish(folder)
        with patch.object(agent.subprocess,'run') as run:
            agent.dispatch(dict(scope='github',action='reveal',id=jid,promo=pid))
            run.assert_called_once_with(['open',str(d.resolve())],check=True)
            for bad in ['../x','b'*32]:
                with self.subTest(promo=bad),self.assertRaises(ValueError):
                    agent.dispatch(dict(scope='github',action='reveal',id=jid,promo=bad))
            os.symlink(d,folder/('product-promo-'+'c'*32))
            with self.assertRaisesRegex(ValueError,'短片目录不存在'):
                agent.dispatch(dict(scope='github',action='reveal',id=jid,promo='c'*32))
        self.assertEqual(run.call_count,1)

    def test_local_and_hosted_csp_allow_blob_images(self):
        self.assertIn("img-src 'self' data: blob:",(agent.HERE/'agent.py').read_text(encoding='utf-8'))
        self.assertIn("img-src 'self' data: blob:",(agent.HERE/'web'/'vercel.json').read_text(encoding='utf-8'))

    def test_colab_cli_actions_validate_inputs_and_dispatch(self):
        import drive_cache
        sec = Path(self.tmp.name) / 'tok'
        sec.write_text('short-lived-token', encoding='utf-8')
        self.assertEqual(drive_cache.consume_secret_file(sec), 'short-lived-token')
        self.assertFalse(sec.exists())

        with self.assertRaisesRegex(ValueError, '未知的渲染类型'):
            agent.dispatch({'scope': 'github', 'action': 'colab_start', 'kind': 'bad'})
        with self.assertRaisesRegex(ValueError, '空闲超时无效'):
            agent.dispatch({'scope': 'github', 'action': 'colab_start', 'kind': 'h3', 'idle_timeout': -1})
        with patch.object(agent.drive, 'queue', return_value='q1'), \
             patch.object(agent.drive, 'cache_id', return_value='c1'), \
             patch.object(agent.colab_runner, 'start', return_value={'available': True, 'runs': {'h3': {'state': 'starting'}}}) as start, \
             patch.object(agent.colab_runner, 'stop', return_value={'available': True, 'runs': {}}) as stop, \
             patch.object(agent.colab_runner, 'url', return_value={'session': 'h3-studio-gpu', 'url': 'https://colab.research.google.com/#'}):
            started = agent.dispatch({'scope': 'github', 'action': 'colab_start', 'kind': 'h3', 'gpu': 'L4', 'auto_stop': True})
            self.assertEqual(started['runs']['h3']['state'], 'starting')
            self.assertEqual(start.call_args.kwargs['gpu'], 'L4')
            self.assertEqual(start.call_args.kwargs['queue_id'], 'q1')
            self.assertEqual(start.call_args.kwargs['cache_id'], 'c1')
            self.assertEqual(agent.dispatch({'scope': 'github', 'action': 'colab_stop', 'kind': 'h3'})['runs'], {})
            stop.assert_called_once_with('h3')
            self.assertEqual(agent.dispatch({'scope': 'github', 'action': 'colab_url', 'kind': 'h3'})['session'], 'h3-studio-gpu')

    def test_explainer_cli_direct_run_marks_done_or_failed(self):
        import explainer
        project = Path(self.tmp.name) / 'film'
        (project / 'composition').mkdir(parents=True)
        (project / 'film.json').write_text(json.dumps({'name': '演示', 'formats': ['1920x1080'], 'shots': [{'id': 's1'}]}))
        (project / 'composition' / 'draw.js').write_text('window.drawFrame = () => {};')

        def fake_run(input_zip, dest_folder, **kw):
            self.assertTrue(Path(input_zip).is_file())
            (Path(dest_folder) / '01-shot.mp4').write_bytes(b'MP4')
            (Path(dest_folder) / '01-shot.png').write_bytes(b'PNG')

        with patch.object(explainer.runner, 'run_explainer_direct', side_effect=fake_run):
            with patch('sys.argv', ['explainer.py', str(project), '--run']):
                explainer.main()
        jobs = agent.dispatch({'scope': 'github', 'action': 'list'})['jobs']
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['state'], 'done')
        self.assertEqual(jobs[0]['kind'], 'explainer')


class Worker(unittest.TestCase):
    def test_failure_reason_keeps_first_line_within_drive_property_limit(self):
        import sys, types
        from unittest import mock
        errors=types.ModuleType('googleapiclient.errors');errors.HttpError=Exception
        with mock.patch.dict(sys.modules,{'googleapiclient':types.ModuleType('googleapiclient'),'googleapiclient.errors':errors}):
            sys.modules.pop('worker',None)
            import worker
        self.assertEqual(worker.failure_reason(ValueError('输入包过大')),'输入包过大')
        reason=worker.failure_reason(RuntimeError('voiceover failed: error '+'超窗'*60+'\n逐段配音进度'))
        self.assertTrue(reason.startswith('voiceover failed: error'))
        self.assertLessEqual(len(reason.encode()),110);self.assertNotIn('逐段',reason)
        self.assertEqual(worker.failure_reason(KeyboardInterrupt()),'KeyboardInterrupt')


if __name__=='__main__':unittest.main()
