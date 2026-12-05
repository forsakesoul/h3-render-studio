"""Local filesystem and Drive adapter for H3 Studio. Python 3 + Pillow, macOS."""
import argparse
import base64
import errno
import hashlib
import io
import json
import math
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
import traceback
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from PIL import Image
from workflow import InputError, build_graph
from promo import Refused, render_promo, probe_source
from colab_runner import runner as colab_runner

HERE = Path(__file__).resolve().parent
CONFIG = Path.home()/'.config/colab-h3'
SCOPES = ('work','github')
work_config = HERE/'work-directory.local'
WORK_DIRECTORY = work_config.read_text().strip() if work_config.exists() else 'work'
if not re.fullmatch(r'[A-Za-z0-9_-]+', WORK_DIRECTORY) or WORK_DIRECTORY=='github':
    raise Refused('Invalid work directory')
TEMPLATE = json.loads((HERE/'template.json').read_text())
LIMIT = 24*1024*1024
lock = threading.Lock()
promo_slot = threading.Lock()


def local_root(scope):
    if scope not in (*SCOPES, WORK_DIRECTORY): raise Refused('未知工作区')
    return Path.home()/'Code'/('github' if scope=='github' else WORK_DIRECTORY)/'h3-renders'


def atomic(path,data):
    tmp=path.with_name('.'+path.name+'.tmp')
    tmp.write_bytes(data)
    os.replace(tmp,path)


def save(meta,folder):
    atomic(folder/'job.json',json.dumps(meta,ensure_ascii=False,indent=2).encode())


PNG_UNREADABLE='图片无法读取，请选择有效的 PNG 图片'


def png(data):
    if not isinstance(data,str): raise Refused(PNG_UNREADABLE)
    if len(data)>12*1024**2: raise Refused('每张参考帧限 8 MiB')
    try: raw=base64.b64decode(data,validate=True)
    except ValueError as e: raise Refused(PNG_UNREADABLE) from e
    if len(raw)>8*1024**2: raise Refused('每张参考帧限 8 MiB')
    # Only Pillow's own rejections of bad bytes are input errors; anything else is an internal failure.
    try:
        with Image.open(io.BytesIO(raw)) as im:
            fmt,pixels=im.format,im.width*im.height
            im.verify()
    except (OSError, SyntaxError, Image.DecompressionBombError) as e: raise Refused(PNG_UNREADABLE) from e
    if fmt!='PNG' or pixels>24000000: raise Refused('请选择不超过 2400 万像素的 PNG')
    return raw


def create(scope,data):
    root=local_root(scope)
    first=png(data['first'])
    last=png(data['last']) if data.get('last') else None
    meta={'id':uuid.uuid4().hex,'scope':scope,'prompt':data['prompt'],'size':data['size'],'seed':data['seed'],
          'ending':last is not None,'created':int(time.time()),'state':'draft'}
    try: graph=build_graph(TEMPLATE,meta)
    except InputError as e: raise Refused(str(e)) from e
    root.mkdir(exist_ok=True,parents=True)
    stage=root/('.'+meta['id']);stage.mkdir(mode=0o700)
    try:
        (stage/'first.png').write_bytes(first)
        if last: (stage/'last.png').write_bytes(last)
        (stage/'01-shot.json').write_text(json.dumps(graph,ensure_ascii=False,indent=2))
        save(meta,stage)
        with zipfile.ZipFile(stage/'input.zip','x',zipfile.ZIP_STORED) as z:
            for f in sorted(stage.iterdir()):
                if f.suffix in {'.json','.png'}: z.write(f,f.name)
        stage.rename(root/meta['id'])
    finally:
        if stage.exists():
            for f in stage.iterdir(): f.unlink()
            stage.rmdir()
    return meta


EXPLAINER_SKIP={'out','review','node_modules','.git'}
FORMAT=re.compile(r'[1-9][0-9]{2,3}x[1-9][0-9]{2,3}')


def create_explainer(scope,project,title=''):
    """A motion-use project packed as a queue job; Colab renders it on CPU and returns 01-shot.mp4/.png."""
    project=Path(project).resolve()
    film=json.loads((project/'film.json').read_text())
    if not isinstance(film.get('shots'),list) or not film['shots']: raise Refused('film.json 没有镜头')
    size=(film.get('formats') or ['1920x1080'])[0]
    if not isinstance(size,str) or not FORMAT.fullmatch(size): raise Refused('film.json 的画幅无效')
    title=(title or film.get('name') or project.name).strip()
    if not title: raise Refused('请填写讲解片标题')
    files=[f for f in sorted(project.rglob('*')) if f.is_file() and not f.is_symlink()
           and not any(p.startswith('.') or p in EXPLAINER_SKIP for p in f.relative_to(project).parts)]
    if sum(f.stat().st_size for f in files)>20*1024**2: raise Refused('讲解片工程超过 20 MiB')
    meta={'id':uuid.uuid4().hex,'kind':'explainer','scope':scope,'prompt':title,'size':size,
          'created':int(time.time()),'state':'draft'}
    root=local_root(scope);root.mkdir(exist_ok=True,parents=True)
    stage=root/('.'+meta['id']);stage.mkdir(mode=0o700)
    try:
        save(meta,stage)
        with zipfile.ZipFile(stage/'input.zip','x',zipfile.ZIP_DEFLATED) as z:
            z.write(stage/'job.json','job.json')
            for f in files: z.write(f,'project/'+f.relative_to(project).as_posix())
        stage.rename(root/meta['id'])
    finally:
        if stage.exists(): shutil.rmtree(stage)
    return meta


class Drive:
    token=''
    expires=0
    def access_token(self):
        if time.time()>=self.expires:
            cfg=json.loads((CONFIG/'config.json').read_text())['keychain']
            cmd=['security','find-generic-password','-s',cfg['service'],'-a',cfg['account'],'-w']
            r=subprocess.run(cmd,capture_output=True)
            if r.returncode: raise Refused('无法读取本机钥匙串中的 Drive 凭据')
            creds=json.loads(r.stdout)
            form={k:creds[k] for k in ['client_id','client_secret','refresh_token']}
            form['grant_type']='refresh_token'
            req=Request('https://oauth2.googleapis.com/token',data=urlencode(form).encode())
            with urlopen(req, timeout=25) as response: auth=json.load(response)
            self.token=auth['access_token'];self.expires=time.time()+int(auth['expires_in'])-90
        return self.token
    def cache_id(self):
        cache=json.loads((CONFIG/'config.json').read_text())['drive_cache_url'].rstrip('/').split('/')[-1]
        if not re.fullmatch(r'[\w-]+',cache): raise Refused('Drive 缓存目录配置无效')
        return cache
    def request(self,path,method='GET',body=None,ctype='application/json',binary=False):
        token=self.access_token()
        data=json.dumps(body).encode() if isinstance(body,dict) else body
        req=Request('https://www.googleapis.com/'+path,data=data,method=method,
                    headers={'Authorization':'Bearer '+token,'Content-Type':ctype})
        with urlopen(req,timeout=90) as response: raw=response.read()
        return raw if binary else json.loads(raw)
    def queue(self,scope):
        cache=self.cache_id()
        name='H3 Studio '+scope
        q=f"'{cache}' in parents and name='{name}' and trashed=false and mimeType='application/vnd.google-apps.folder'"
        items=self.request('drive/v3/files?'+urlencode({'q':q,'fields':'files(id)'}))['files']
        if len(items)>1: raise Refused('Drive 中存在重名队列')
        return items[0]['id'] if items else self.request('drive/v3/files','POST',{'name':name,'parents':[cache],'mimeType':'application/vnd.google-apps.folder'})['id']


drive=Drive()


def submit(folder,m):
    if m['state']!='draft': return m
    data=(folder/'input.zip').read_bytes()
    if 'remote' not in m:
        ids=drive.request('drive/v3/files/generateIds?count=2')['ids']
        m.update(remote=ids[0],claim=ids[1],queue=drive.queue(m['scope']));save(m,folder)
    header={'id':m['remote'],'name':m['id']+'.zip','parents':[m['queue']],
            'appProperties':{'state':'queued','scope':m['scope'],'claim':m['claim'],'job':m['id'],'digest':hashlib.sha256(data).hexdigest(),
                             'kind':m.get('kind','h3')}}
    boundary=uuid.uuid4().hex
    parts=[b'Content-Type: application/json\r\n\r\n'+json.dumps(header).encode(),b'Content-Type: application/zip\r\n\r\n'+data]
    sep=b'--'+boundary.encode()
    body=b''.join(sep+b'\r\n'+p+b'\r\n' for p in parts)+sep+b'--\r\n'
    try:
        drive.request('upload/drive/v3/files?uploadType=multipart','POST',body,'multipart/related; boundary='+boundary)
    except HTTPError as e:
        if e.code!=409: raise
        existing=drive.request('drive/v3/files/'+m['remote']+'?fields=md5Checksum')
        if existing.get('md5Checksum')!=hashlib.md5(data).hexdigest(): raise Refused('Drive 已有同 ID 异内容的输入包')
    m['state']='queued';save(m,folder)
    return m


def sync(folder,m):
    if m['state'] not in ('queued','running'): return m
    prop=drive.request('drive/v3/files/'+m['remote']+'?fields=appProperties')['appProperties']
    if prop['state']=='done':
        for ext in ('png','mp4'):
            data=drive.request('drive/v3/files/'+prop[ext]+'?alt=media',binary=True)
            if hashlib.md5(data).hexdigest()!=prop[ext+'MD5']: raise Refused('成品校验失败')
            atomic(folder/('01-shot.'+ext),data)
    m.update(state=prop['state'],reason=prop.get('reason',''));save(m,folder);return m


PROMO_OPEN_FAILED='短片发布失败，请查看连接器终端输出后重试'


def _identity(scope):
    return 'github' if scope=='github' else 'work'


def _job_path(scope,task_id):
    """Path-level checks only; ownership is confirmed by the single fd read in open_job."""
    root=local_root(scope).resolve();folder=root/task_id;real=folder.resolve()
    other=local_root('github' if _identity(scope)=='work' else WORK_DIRECTORY).resolve()
    try:
        if other==root or other in root.parents or root in other.parents: raise Refused
        if folder.is_symlink() or real.parent!=root or real.name!=task_id: raise Refused
        for name in ('job.json','01-shot.mp4'):
            if (real/name).is_symlink() or (real/name).resolve().parent!=real: raise Refused
    except (OSError,ValueError) as e:
        raise Refused(JOB_MISSING) from e
    return real


def owned_job(scope,task_id):
    """Resolve a task that must live under this scope's own root; the job.json read goes through open_job's fd."""
    fd,meta,real=open_job(scope,task_id)
    os.close(fd)
    return real,meta


STREAM_TYPES={'mp4':'video/mp4','png':'image/png'}
MEDIA_FILES={'shot':'01-shot.mp4','cover':'01-shot.png','first':'first.png','last':'last.png'}
MEDIA_FAILED='媒体文件不存在或不可读，请刷新后重试'


OPERATION_FAILED='操作失败，请查看连接器终端输出后重试'
JOB_MISSING='任务不存在或不在当前工作区'


def _ident(value,label):
    if not isinstance(value,str) or not re.fullmatch('[a-f0-9]{32}',value): raise Refused(label)
    return value


def _no_constant(name):
    raise Refused('JSON 含非有限数值')


def _read_json(dir_fd,name,limit=1024*1024):
    """Read one regular, non-link JSON file relative to an open directory fd."""
    fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dir_fd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise Refused('不是普通文件')
        handle=os.fdopen(fd,'rb'); fd=-1
    finally:
        if fd>=0: os.close(fd)
    with handle: raw=handle.read(limit+1)
    if len(raw)>limit: raise Refused('JSON 过大')
    return json.loads(raw.decode('utf-8'),parse_constant=_no_constant)


def _open_dir(parent_fd,name):
    try: return os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent_fd)
    except OSError as e: raise Refused(MEDIA_FAILED) from e


def _open_regular(dir_fd,name):
    """Open a leaf without following links or blocking on FIFOs; only a regular file is returned."""
    try: fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dir_fd)
    except OSError as e: raise Refused(MEDIA_FAILED) from e
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise Refused(MEDIA_FAILED)
        handle=os.fdopen(fd,'rb')
    except BaseException:
        os.close(fd); raise
    return handle


def _finite(value):
    if type(value) not in (int,float): return False
    try: return math.isfinite(value)
    except OverflowError: return False


def _valid_promo(meta,promo_id):
    if not isinstance(meta,dict) or meta.get('id')!=promo_id: return False
    numbers=all(_finite(meta.get(k)) for k in ('created','duration','width','height'))
    texts=all(isinstance(meta.get(k),str) for k in ('title','subtitle'))
    return numbers and texts and type(meta.get('audio')) is bool


def _valid_row(row):
    """A job row the UI can sort and show; a row that fails this is skipped, not allowed to break the list."""
    return (_finite(row.get('created')) and all(isinstance(row.get(k),str) for k in ('id','prompt','state','size','scope'))
            and isinstance(row.get('reason',''),str))


def open_job(scope,task_id):
    """The job directory, opened relative to its root after owned_job's checks; metadata is read through that fd."""
    real=_job_path(scope,task_id)
    try: root_fd=os.open(real.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    except OSError as e: raise Refused(JOB_MISSING) from e
    try:
        fd=os.open(task_id,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root_fd)
    except OSError as e:
        raise Refused(JOB_MISSING) from e
    finally:
        os.close(root_fd)
    try:
        if not os.path.samestat(os.fstat(fd),os.stat(real)): raise Refused(JOB_MISSING)
        meta=_read_json(fd,'job.json')
        if meta.get('id')!=task_id or meta.get('scope') not in (*SCOPES,WORK_DIRECTORY): raise Refused(JOB_MISSING)
        if _identity(meta['scope'])!=_identity(scope): raise Refused(JOB_MISSING)
    except (OSError,ValueError,TypeError,AttributeError) as e:
        os.close(fd); raise Refused(JOB_MISSING) from e
    except BaseException:
        os.close(fd); raise
    return fd,meta,real


def _promo_of_dir(promo_fd,promo_id):
    try: mp4=os.stat('product-promo.mp4',dir_fd=promo_fd,follow_symlinks=False)
    except OSError: return None
    if not stat.S_ISREG(mp4.st_mode): return None
    try: meta=_read_json(promo_fd,'promo.json')
    except FileNotFoundError:
        return {'id':promo_id,'legacy':True,'created':int(os.fstat(promo_fd).st_mtime)}
    except (OSError,ValueError): return None
    return meta if _valid_promo(meta,promo_id) else None


def promos_of(job_fd):
    """Published promos under one job fd, newest first. Anything that is not a plain, complete entry is skipped."""
    found=[]
    with os.scandir(job_fd) as entries: names=[e.name for e in entries]
    for name in names:
        if not re.fullmatch('product-promo-[a-f0-9]{32}',name): continue
        try: promo_fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=job_fd)
        except OSError: continue
        try: item=_promo_of_dir(promo_fd,name[len('product-promo-'):])
        finally: os.close(promo_fd)
        if item: found.append(item)
    return sorted(found,key=lambda x:x['created'],reverse=True)


def open_media(data):
    """One fixed file of a job (or of its promo), opened through directory fds so no link is ever followed."""
    task_id=_ident(data.get('id'),'任务 ID 无效')
    kind=data.get('kind')
    if kind=='promo': promo=_ident(data.get('promo'),'成片 ID 无效')
    elif not (isinstance(kind,str) and kind in MEDIA_FILES): raise Refused('媒体类型无效')
    job_fd,_,_=open_job(data.get('scope'),task_id)
    opened=[job_fd]
    try:
        if kind=='promo':
            opened.append(_open_dir(job_fd,'product-promo-'+promo))
            name,base='product-promo.mp4',opened[-1]
        else:
            name,base=MEDIA_FILES[kind],job_fd
        handle=_open_regular(base,name)
    finally:
        for fd in opened: os.close(fd)
    return handle, STREAM_TYPES[name.rsplit('.',1)[1]]


def dispatch(data):
    scope=data['scope']; root=local_root(scope);action=data['action']
    if scope!='github' and action in ('submit','connect','sync','colab_status','colab_start','colab_stop','colab_url'):
        raise Refused('工作中素材仅在本机保存，尚未配置公司 Drive')
    if action=='list':
        rows=[]
        for f in root.glob('*/job.json'):
            if not re.fullmatch('[a-f0-9]{32}',f.parent.name): continue
            try:
                job_fd,row,_=open_job(scope,f.parent.name)
                try:
                    if not _valid_row(row): continue
                    row['promos']=promos_of(job_fd)
                finally: os.close(job_fd)
            except (OSError,ValueError): continue
            rows.append(row)
        return {'path':'~/'+str(root.relative_to(Path.home())), 'jobs':sorted(rows,key=lambda x:x['created'],reverse=True),
                'features':['compose','media','probe','shutdown'], 'colab_cli':colab_runner.available()}
    if action=='save':return create(scope,data)
    if action=='colab_status':
        return colab_runner.status(query_remote=bool(data.get('remote',True)))
    if action=='colab_start':
        kind=data.get('kind','h3')
        if kind not in ('h3','explainer'): raise Refused('未知的渲染类型')
        idle_timeout=data.get('idle_timeout',25)
        if type(idle_timeout) is not int or not 0<=idle_timeout<=600: raise Refused('空闲超时无效')
        queue=drive.queue(scope)
        cache_id=drive.cache_id()
        return colab_runner.start(
            kind,
            queue_id=queue,
            cache_id=cache_id,
            access_token_fn=drive.access_token,
            scope=scope,
            gpu=data.get('gpu','T4'),
            high_mem=data.get('high_mem',None),
            auto_stop=bool(data.get('auto_stop',True)),
            idle_timeout=idle_timeout,
            azure_key=os.environ.get('AZURE_SPEECH_KEY','').strip() if kind=='explainer' else '',
        )
    if action=='colab_stop':
        return colab_runner.stop(data.get('kind','h3'))
    if action=='colab_url':
        return colab_runner.url(data.get('kind','h3'))
    if action=='connect':
        kind=data.get('kind','h3')
        if kind not in ('h3','explainer'): raise Refused('未知的渲染类型')
        queue=drive.queue(scope)
        source=(HERE/'workflow.py').read_text()+'\n'+(HERE/'worker.py').read_text()+'\nrender_waiting('+repr(queue)+','+repr(scope)+','+repr(kind)+')'
        return {'code':source,'notebook':json.loads((CONFIG/'config.json').read_text())['notebook_url'],'colab_cli':colab_runner.available()}
    _ident(data.get('id'),'任务 ID 无效')
    if action in ('promo','compose'):
        if not promo_slot.acquire(blocking=False): raise Refused('另一条短片正在渲染，请稍后再试')
        try:
            folder,m=owned_job(scope,data['id'])
            path,meta=render_promo(folder,m,data['title'],data['subtitle'])
            return path if action=='promo' else meta
        finally: promo_slot.release()
    if action=='probe':
        folder,m=owned_job(scope,data['id'])
        if m['state']!='done': raise Refused('镜头尚未完成，无法读取信息')
        return probe_source(folder/'01-shot.mp4')
    if action=='reveal':
        folder,_=owned_job(scope,data['id'])
        if 'promo' in data:
            _ident(data.get('promo'),'成片 ID 无效')
            target=folder/('product-promo-'+data['promo'])
            if target.is_symlink() or not target.is_dir(): raise Refused('短片目录不存在')
            subprocess.run(['open',str(target)],check=True);return {}
        subprocess.run(['open',str(folder)],check=True);return {}
    folder,m=owned_job(scope,data['id'])
    if action=='submit':return submit(folder,m)
    if action=='sync':return sync(folder,m)
    raise Refused('未知操作')


LOCAL_ORIGIN = 'http://127.0.0.1:18766'
HOSTED_ORIGIN = 'https://h3-render-studio.vercel.app'
LAUNCH_TTL = 90


def launch_directory():
    return Path.home()/'Library'/'Caches'/'H3 Studio'/'pairing'


def approve_launch(nonce):
    if not re.fullmatch(r'[0-9a-f]{32}', nonce):
        raise ValueError('无效的启动请求')
    directory = launch_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for grant in directory.glob('*.grant'):
        try:
            if time.time() - grant.stat().st_mtime > LAUNCH_TTL:
                grant.unlink()
        except FileNotFoundError:
            pass
    (directory/(nonce+'.grant')).touch(mode=0o600)


def consume_launch(nonce):
    if not re.fullmatch(r'[0-9a-f]{32}', nonce):
        return False
    grant = launch_directory()/(nonce+'.grant')
    try:
        created = grant.stat().st_mtime
        grant.unlink()
    except FileNotFoundError:
        return False
    return 0 <= time.time() - created <= LAUNCH_TTL


class ConnectorServer(ThreadingHTTPServer):
    def __init__(self, *args):
        super().__init__(*args)
        self.activity_lock = threading.Lock()
        self.active_requests = 0
        self.stop_request = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def cors(self):
        origin = self.headers.get('Origin')
        if origin == self.server.origin or (origin == HOSTED_ORIGIN and self.server.origin == LOCAL_ORIGIN):
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Access-Control-Allow-Private-Network','true')
        self.send_header('Access-Control-Allow-Headers','Authorization, Content-Type, X-H3-Launch')
        self.send_header('Access-Control-Allow-Methods','POST, OPTIONS')
    def reply(self,status,payload):
        raw=json.dumps(payload,ensure_ascii=False).encode()
        self.send_response(status)
        self.cors()
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        assets={'/':('index.html','text/html'), '/style.css':('style.css','text/css'), '/studio.js':('studio.js','application/javascript')}
        if (self.server.origin=='http://127.0.0.1:18766' and self.path in assets
                and self.headers.get('Host')=='127.0.0.1:18766'):
            name, mime=assets[self.path]
            asset = HERE/'web'/'dist'/name
            if not asset.is_file():
                return self.reply(503, {'error':'请在 web 目录运行 npm ci 和 npm run build'})
            body = asset.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type',mime+'; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data: blob:; media-src blob:; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path != '/open' or self.headers.get('Host') != '127.0.0.1:18766':
            return self.reply(404, {'error':'未知入口'})
        self.send_response(302)
        self.send_header('Location',self.server.origin+'/#pair='+self.server.pair)
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
    def do_OPTIONS(self): self.reply(200,{})
    def do_POST(self):
        origin = self.headers.get('Origin')
        hosted = self.server.origin == LOCAL_ORIGIN and origin == HOSTED_ORIGIN
        if self.path == '/pair' and hosted and self.headers.get('Host') == '127.0.0.1:18766':
            if consume_launch(self.headers.get('X-H3-Launch', '')):
                return self.reply(200, {'pair': self.server.hosted_pair})
            return self.reply(403, {'error': '等待本机启动器确认'})
        expected = self.server.hosted_pair if hosted else self.server.pair
        if (self.path!='/api' or (not hosted and origin != self.server.origin)
            or not secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+expected)):
            return self.reply(403,{'error':'请从本机连接器打开工作台'})
        with self.server.activity_lock:
            if self.server.stop_request:
                return self.reply(503, {'error':'本机服务正在关闭'})
            self.server.active_requests += 1
        try:
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=LIMIT:return self.reply(413,{'error':'请求体过大'})
                data=json.loads(self.rfile.read(size))
            except ValueError: return self.reply(400,{'error':'请求格式无效'})
            if not isinstance(data,dict): return self.reply(400,{'error':'请求格式无效'})
            if data.get('action') != 'shutdown':
                return self.handle_action(data)
            with self.server.activity_lock:
                if self.server.active_requests > 1:
                    return self.reply(409, {'error':'本机仍在处理请求，请在操作完成后重试。'})
                self.server.stop_request = threading.current_thread()
            self.server.shutdown()
            self.server.server_close()
            return self.reply(200, {'stopped':True})
        finally:
            with self.server.activity_lock:
                self.server.active_requests -= 1

    def handle_action(self, data):
        video=None
        action=data.get('action')
        try:
            if action in ('promo','media'):
                try:
                    if action=='media': video,mime=open_media(data)
                    else: video,mime=dispatch(data).open('rb'),'video/mp4'
                    length=os.fstat(video.fileno()).st_size
                except ValueError: raise
                except Exception:
                    traceback.print_exc()
                    if video: video.close()
                    return self.reply(400,{'error':PROMO_OPEN_FAILED if action=='promo' else MEDIA_FAILED})
            elif action in ('compose','probe','colab_status','colab_start','colab_stop','colab_url'): result=dispatch(data)
            else:
                with lock: result=dispatch(data)
        except HTTPError as e:return self.reply(502,{'error':'Google API 返回 HTTP '+str(e.code)})
        except Refused as e:
            if video: video.close()
            return self.reply(400,{'error':str(e)[:180]})
        except Exception:  # every unclassified failure gets the fixed message and a terminal traceback
            traceback.print_exc()
            if video: video.close()
            return self.reply(400,{'error':OPERATION_FAILED})
        if video is None: return self.reply(200,result)
        with video:
            self.send_response(200)
            self.cors()
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(length))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            try: shutil.copyfileobj(video,self.wfile)
            except (BrokenPipeError,ConnectionResetError): self.close_connection=True


if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('origin');args.add_argument('--no-open',action='store_true');args.add_argument('--approve-launch');opts=args.parse_args()
    u=urlsplit(opts.origin)
    if not u.hostname or u.path not in ('','/') or u.query or u.fragment or u.username or not (u.scheme=='https' or (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1'))):args.error('需要工作台的 HTTPS 来源或本机开发地址')
    os.umask(0o077)
    if opts.approve_launch:
        if opts.origin != LOCAL_ORIGIN or not opts.no_open:
            args.error('后台启动需要本机来源和 --no-open')
        approve_launch(opts.approve_launch)
    try:
        server=ConnectorServer(('127.0.0.1',18766),Handler)
    except OSError as error:
        if opts.approve_launch and error.errno == errno.EADDRINUSE:
            raise SystemExit(0)
        raise
    server.hosted_pair = secrets.token_urlsafe(32)
    server.origin=opts.origin.rstrip('/');server.pair=secrets.token_urlsafe(32)
    if not opts.no_open: webbrowser.open(server.origin+'/#pair='+server.pair)
    print('H3 local connector started / H3 本机连接器已启动：127.0.0.1:18766',flush=True)
    server.serve_forever()
    # The listener closes before the acknowledgement; keep the request thread alive to finish it.
    if server.stop_request:
        server.stop_request.join()
