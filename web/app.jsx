import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {disconnect, paired, pairLaunch, request} from './connector';
import Studio from './studio';
import {emptyShot} from './ShotEditor';

const REQUIRED = ['compose', 'media', 'probe'];
const help = {
  title: '联机说明',
  text: [
    '日常启动　点击「启动本机工作台」。Chrome 若询问是否打开 H3 Studio Launcher，选择「打开」。当前页面显示「本机已连接」后，就可以保存镜头。',
    '首次使用或换 Mac　用有仓库访问权的 GitHub 账号取得项目文件，准备好 Node.js（含 npm）、Python 3 和 Pillow，再双击项目里的「安装浏览器启动器.command」。Vercel 项目权限用于管理网站部署。',
    '点击后没反应　确认项目仍在原位置。若移动过目录，在新位置重新运行安装程序；也可以直接双击同目录的「打开工作台.command」启动并查看终端提示。',
    '开始渲染　在「工作外」保存镜头，点「提交到 Drive」，再点「连接 Colab」，按提示在自己的笔记本运行执行单元。完成后点「同步结果」取回 PNG 和 MP4。「工作中」的素材仅保存在本机。'
  ].join('\n\n')
};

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
    <h2 id="dialog-title">{info.title}</h2><p>{info.text}</p>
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
