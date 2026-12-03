import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {disconnect, paired, pairLaunch, request} from './connector';
import Studio from './studio';
import {emptyShot} from './ShotEditor';

const REQUIRED = ['compose', 'media', 'probe'];
const repo = 'https://github.com/forsakesoul/h3-render-studio';
const help = {title: '联机说明', content: <ConnectionGuide/>};

function GuideLink({href, children}) {
  return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
}

function ConnectionGuide() {
  return <div className="connection-guide">
    <p>本机工作台把素材和镜头记录保存在这台 Mac。第一次安装请从下面开始；要用云端 GPU，再配置 Google 账号。</p>
    <details open><summary>在 Mac 上安装工作台</summary>
      <ol>
        <li>登录有仓库读取权限的 GitHub 账号，下载源码并解压到长期使用的文件夹。仓库为私有时，看到 404 可先核对账号，并向维护者申请读取权限。
          <div><GuideLink href="https://github.com/login">登录 GitHub</GuideLink> · <GuideLink href={repo}>打开仓库</GuideLink> · <GuideLink href={repo + '/archive/refs/heads/main.zip'}>下载工作台 ZIP</GuideLink></div></li>
        <li>安装 Node.js 22 或更新版本，安装包包含 npm 和 npx。连接器使用 <code>/usr/bin/python3</code>；如果这台 Mac 缺少开发工具，在终端运行 <code>xcode-select --install</code>。再运行 <code>/usr/bin/python3 -m pip install --user Pillow</code>。
          <div><GuideLink href="https://nodejs.org/en/download">下载 Node.js</GuideLink> · <GuideLink href="https://developer.apple.com/xcode/resources/">Apple 开发工具</GuideLink> · <GuideLink href="https://pillow.readthedocs.io/en/stable/installation/basic-installation.html">Pillow 安装说明</GuideLink></div></li>
        <li>本机合成 MP4 还需要 ffmpeg 和 ffprobe。已有 Homebrew 可运行 <code>brew install ffmpeg</code>。首次合成会联网下载 HyperFrames 渲染浏览器。
          <div><GuideLink href="https://brew.sh/">安装 Homebrew</GuideLink> · <GuideLink href="https://ffmpeg.org/download.html">下载 FFmpeg</GuideLink></div></li>
      </ol>
    </details>
    <details open><summary>连接、退出与关闭服务</summary>
      <p>在解压目录双击「安装浏览器启动器.command」。回到本页点击「启动本机工作台」，允许打开 H3 Studio Launcher；Chrome 提示访问本地网络时选择允许。看到「本机已连接」即可保存镜头。当前 macOS 用户需要能写入自己的镜头目录（默认在 ~/Code 下）。</p>
      <p>「设置 → 返回入口」只断开当前标签页。「设置 → 关闭本机服务」会断开这台 Mac 的所有工作台连接。正在保存、传输或渲染时，请等操作完成再关闭。</p>
      <p>连接超时可先双击「打开工作台.command」查看终端提示。移动项目或更新旧启动器后，请在新目录重新安装启动器；旧连接器仍在运行时，请先退出旧进程。</p>
    </details>
    <details><summary>Google Drive 与 Colab · 云端渲染</summary>
      <ol>
        <li>使用能读写任务队列和结果目录的 Google 账号。运行笔记本的账号还需能读取模型权重、执行笔记本，并有可用的 GPU 配额。本机保存和本机合成无需 Google 账号。
          <div><GuideLink href="https://accounts.google.com/">登录 Google</GuideLink> · <GuideLink href="https://drive.google.com/drive/my-drive">打开 Drive</GuideLink> · <GuideLink href="https://colab.research.google.com/">打开 Colab</GuideLink></div></li>
        <li>首次配置时，由有权限的 Google Cloud 项目成员启用 Drive API 并创建 OAuth 客户端。用能访问队列的账号授权 Drive 读写范围，将 OAuth 凭据存入 macOS 钥匙串。将仓库中的 <code>config.example.json</code> 复制为 <code>~/.config/colab-h3/config.json</code>，填写自己的缓存文件夹和笔记本地址。笔记本侧的凭据放入自己的 Colab Secrets。
          <div><GuideLink href="https://console.cloud.google.com/apis/library/drive.googleapis.com">启用 Drive API</GuideLink> · <GuideLink href="https://console.cloud.google.com/apis/credentials">管理 OAuth 凭据</GuideLink> · <GuideLink href={repo + '/blob/main/使用说明.md#drive-与-colab-首次配置'}>钥匙串与配置步骤</GuideLink></div></li>
        <li>在「工作外」保存镜头并点击「提交到 Drive」，提示词、图片和工作流会上传到队列。点「连接 Colab」，在自己的 GPU 笔记本完成模型准备并运行给出的执行单元，完成后点「同步结果」。关闭本机服务后，已启动的云端任务继续运行；用完 GPU 请在 Colab 的「管理会话」中释放。
          <div><GuideLink href="https://gist.github.com/forsakesoul/5b6d38a8fd1d281e547c6d1976ce23ac">准备笔记本</GuideLink> · <GuideLink href="https://huggingface.co/MiniMaxAI/MiniMax-H3">H3 模型与下载说明</GuideLink></div></li>
      </ol>
    </details>
    <details><summary>Vercel · 管理网站部署</summary>
      <p>日常使用直接打开工作台即可。维护者需要登录属于该 Vercel 项目或团队的账号，并具有对应的部署或设置权限。GitHub 的仓库读取权限单独管理。</p>
      <GuideLink href="https://vercel.com/login">登录 Vercel</GuideLink> · <GuideLink href="https://vercel.com/dashboard">打开项目控制台</GuideLink>
    </details>
    <details><summary>Azure Speech · 为讲解片重新配音</summary>
      <p>Nakama 示例已附定稿旁白。重新配音时，使用有权访问 Azure Speech 资源的账号，在本机设置资源区域和密钥；调用语音合成可能产生费用。</p>
      <GuideLink href="https://portal.azure.com/">登录 Azure 门户</GuideLink> · <GuideLink href={repo + '/tree/main/examples/nakama-project-context'}>配音配置与重建示例</GuideLink>
    </details>
  </div>;
}

function Dialog({info, close}) {
  const dialog = useRef(null);
  const code = useRef(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => {dialog.current.showModal();}, []);
  async function copy() {
    try {await navigator.clipboard.writeText(info.code); setCopied(true);}
    catch {code.current.select();}
  }
  return <dialog ref={dialog} onClose={close} aria-labelledby="dialog-title" className="dialog">
    <h2 id="dialog-title">{info.title}</h2>{info.content || <p>{info.text}</p>}
    {info.code && <textarea ref={code} readOnly value={info.code} aria-label="Colab 执行单元"/>}
    <div className="actions">
      {info.notebook && <a href={info.notebook} target="_blank" rel="noreferrer">打开笔记本 ↗</a>}
      {info.code && <button onClick={copy}>{copied ? '已复制' : '复制执行单元'}</button>}
      <button onClick={() => dialog.current.close()}>关闭</button>
    </div>
  </dialog>;
}

function Gate({onPreview, onHelp, onConnected, stopped}) {
  const [waiting, setWaiting] = useState(false);
  const [notice, setNotice] = useState('');
  const pending = useRef(null);
  useEffect(() => () => pending.current?.abort(), []);

  async function launch() {
    if (pending.current) return;
    const local = location.origin === 'http://127.0.0.1:18766';
    if (local && !stopped) {
      location.assign('/open');
      return;
    }
    if (!local && location.origin !== 'https://h3-render-studio.vercel.app') {
      setNotice('请从 https://h3-render-studio.vercel.app 启动，或双击「打开工作台.command」。');
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    const nonce = crypto.randomUUID().replaceAll('-', '');
    const timeout = setTimeout(() => controller.abort(), 60000);
    setWaiting(true);
    setNotice('请允许打开启动器，并允许浏览器访问本地网络。');
    try {
      location.href = 'h3studio://launch/' + nonce;
      while (!controller.signal.aborted) {
        try {
          if (local) {
            const response = await fetch('/', {signal:controller.signal, cache:'no-store'});
            if (response.ok) {
              location.replace('/open');
              return;
            }
          } else {
            await pairLaunch(nonce, controller.signal);
            break;
          }
        } catch {
          // The connector may still be starting.
        }
        if (!controller.signal.aborted) await new Promise(resolve => setTimeout(resolve, 750));
      }
      if (controller.signal.aborted) throw Error('连接超时。请重新安装本版浏览器启动器，退出旧连接器后重试，并允许本地网络访问。');
      const data = await request('github', 'list', {}, controller.signal);
      if (!controller.signal.aborted) onConnected(data);
    } catch (error) {
      disconnect();
      setNotice(error.message);
    } finally {
      clearTimeout(timeout);
      pending.current = null;
      setWaiting(false);
    }
  }
  return <section className="gate panel">
    <div className="slate" aria-hidden="true"><div className="clapper"/><b>H3</b><span>24 FPS</span></div>
    <h1>私人影像工作台</h1><p>连接这台 Mac，打开你的镜头和渲染记录。</p>
    <button className="primary" onClick={launch} disabled={waiting}>{waiting ? '等待本机连接…' : '启动本机工作台'}</button>
    {(notice || stopped) && <p role="status">{notice || '本机服务已关闭。'}</p>}
    <button disabled={waiting} onClick={onPreview}>预览空白工作台</button>
    <button onClick={onHelp}>联机说明</button>
  </section>;
}

function App() {
  const [mode, setMode] = useState('gate');
  const [view, setView] = useState('studio');
  const [scope, setScope] = useState('github');
  const [initial, setInitial] = useState(null);
  // Connector capabilities come from the first list and survive scope switches; the list itself does not.
  const [features, setFeatures] = useState(null);
  const [drafts, setDrafts] = useState({github: emptyShot, work: emptyShot});
  const [dialog, show] = useState(null);
  const [stopped, setStopped] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [menu, setMenu] = useState(false);
  const menuRef = useRef(null);
  const actions = useRef({});
  const outdated = mode === 'online' && features !== null && !REQUIRED.every(f => features.includes(f));

  function connected(data) {
    setStopped(false);
    setInitial(data);
    setFeatures(data.features || []);
    setMode('online');
  }

  useEffect(() => {
    if (paired()) request('github', 'list').then(connected).catch(e => {
      disconnect();
      show({title: '连接失败', text: e.message});
    });
  }, []);

  useEffect(() => {
    if (!menu) return undefined;
    const outside = e => { if (!menuRef.current?.contains(e.target)) setMenu(false); };
    document.addEventListener('pointerdown', outside);
    return () => document.removeEventListener('pointerdown', outside);
  }, [menu]);

  function changeScope(key) {
    if (key !== scope) {
      setInitial(null);
      setScope(key);
    }
  }

  function settingsAction(name) {
    setMenu(false);
    actions.current[name]?.();
  }

  async function stopService() {
    setMenu(false);
    if (!features?.includes('shutdown')) {
      show({title:'请更新本机连接器', text:'当前运行的版本不支持从网页关闭。请先退出旧进程，再启动新版连接器。'});
      return;
    }
    if (!window.confirm('关闭这台 Mac 的 H3 服务？所有已连接的标签页都会断开，已提交的 Colab 任务会继续运行。')) return;
    setStopping(true);
    try {
      await request(scope, 'shutdown');
      disconnect();
      setStopped(true);
      setMode('gate');
    } catch (error) {
      show({title:'关闭本机服务失败', text:error.message});
    } finally {
      setStopping(false);
    }
  }

  if (mode === 'gate') {
    return <>
      <Gate stopped={stopped} onConnected={connected} onPreview={() => setMode('preview')} onHelp={() => show(help)}/>
      {dialog && <Dialog info={dialog} close={() => show(null)}/>}
    </>;
  }

  return <>
    <div className="shell">
      <nav className="rail" aria-label="主导航">
        <div className="logo" aria-hidden="true">H3</div>
        <button aria-current={view === 'studio'} title="工作室" onClick={() => setView('studio')}>⌂</button>
        <button aria-current={view === 'library'} title="模板库" onClick={() => setView('library')}>▦</button>
        <span className="sp"/>
        <button title="联机说明" onClick={() => show(help)}>?</button>
        <div className="settingswrap" ref={menuRef}>
          <button title="设置" aria-label="设置" aria-expanded={menu} onClick={() => setMenu(m => !m)}>⚙︎</button>
          {menu && <div className="settings" role="menu">
            <button role="menuitem" disabled={!actions.current.connect} onClick={() => settingsAction('connect')}>连接 Colab<small>仅工作外</small></button>
            <button role="menuitem" disabled={!actions.current.sync} onClick={() => settingsAction('sync')}>同步结果</button>
            {mode === 'online' && <button role="menuitem" disabled={stopping} onClick={stopService}>关闭本机服务</button>}
            <button role="menuitem" onClick={() => {disconnect(); location.reload();}}>返回入口</button>
          </div>}
        </div>
      </nav>
      <main className="main">
        {outdated && <div className="outdated" role="alert">本机连接器版本较旧：请重新运行 打开工作台.command 更新</div>}
        <Studio key={scope + mode} scope={scope} online={mode === 'online'} initial={initial} readOnly={outdated}
          changeScope={changeScope} show={show} view={view} setView={setView} actions={actions}
          shot={drafts[scope]} update={patch => setDrafts(old => ({...old, [scope]: {...old[scope], ...patch}}))}/>
      </main>
    </div>
    {dialog && <Dialog info={dialog} close={() => show(null)}/>}
  </>;
}

createRoot(document.getElementById('root')).render(<App/>);
