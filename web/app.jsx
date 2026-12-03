import {language, subscribeLanguage, t} from './i18n';
import React, {useEffect, useRef, useState, useSyncExternalStore} from 'react';
import {createRoot} from 'react-dom/client';
import {disconnect, paired, pairLaunch, request} from './connector';
import ConnectionGuide, {connectorDownload} from './guide';
import {LanguagePicker} from './language';
import Studio from './studio';
import {emptyShot} from './ShotEditor';

const REQUIRED = ['compose', 'media', 'probe'];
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
    <h2 id="dialog-title">{t(info.title)}</h2>{info.content || <p>{t(info.text)}</p>}
    {info.code && <textarea ref={code} readOnly value={info.code} aria-label={t('Colab 执行单元')}/>}
    <div className="actions">
      {info.notebook && <a href={info.notebook} target="_blank" rel="noreferrer">{t('打开笔记本 ↗')}</a>}
      {info.code && <button onClick={copy}>{copied ? t('已复制') : t('复制执行单元')}</button>}
      <button onClick={() => dialog.current.close()}>{t('关闭')}</button>
    </div>
  </dialog>;
}

const TIMEOUT_NOTICE = '没有连上本机连接器。第一次使用请先下载连接器；已安装请双击打开启动器后重试。';

function Gate({onPreview, launch, waiting, notice, elapsed, cancel, stopped}) {
  const local = location.origin === 'http://127.0.0.1:18766';
  return <section className="gate panel">
    <LanguagePicker/>
    <div className="slate" aria-hidden="true"><div className="clapper"/><b>H3</b><span>24 FPS</span></div>
    <h1>{t('私人影像工作台')}</h1>
    <p className="lead">{t('把 H3 镜头套上模板，在本机合成可直接发布的短片。')}</p>
    {(notice || stopped) && <p className="notice" role="status">{t(notice) || t('本机服务已关闭。')}</p>}
    {waiting ? <div className="waiting">
      <span className="spinner" aria-hidden="true"/>
      <div>
        <b>{t('正在打开本机连接器…')} <span className="secs">{elapsed}s</span></b>
        <p>{t('请允许浏览器打开 H3 Studio Launcher，并允许访问本地网络。')}</p>
        {elapsed >= 5 && <p className="waithelp">{t('没有反应？')} <a href={connectorDownload}>{t('下载连接器')}</a> · <a href="#guide" target="_blank" rel="noreferrer">{t('联机说明')}</a></p>}
        <div className="waitacts">
          <button onClick={onPreview}>{t('先预览界面')}</button>
          <button onClick={cancel}>{t('取消')}</button>
        </div>
      </div>
    </div> : <>
      {!local && <>
        <ol className="steps" aria-label={t('第一次使用')}>
          <li><b>1</b><span>{t('下载并打开启动器')}</span></li>
          <li><b>2</b><span>{t('按提示安装所需组件')}</span></li>
          <li><b>3</b><span>{t('回到这里连接，新建第一个镜头')}</span></li>
        </ol>
        <a className="primary" href={connectorDownload}>{t('下载 macOS 连接器')}</a>
        <small className="hint">{t('下载后：解压 → 把 H3 Studio Launcher 拖进「应用程序」→ 双击打开。')}</small>
        <button className="secondary" onClick={launch}>{t('已安装连接器？启动本机工作台')}</button>
      </>}
      {local && <button className="primary" onClick={launch}>{t('启动本机工作台')}</button>}
      <div className="gatelinks">
        <button onClick={onPreview}>{t('预览界面（不连接）')}</button>
        {local && <a href={connectorDownload}>{t('下载 macOS 连接器')}</a>}
        <a href="#guide" target="_blank" rel="noreferrer">{t('联机说明')}</a>
      </div>
    </>}
  </section>;
}

function ConnectPrompt({close, connect}) {
  const ref = useRef(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return <dialog ref={ref} className="dialog prompt" onClose={close} aria-labelledby="connect-title">
    <h2 id="connect-title">{t('新建镜头需要连接本机')}</h2>
    <p>{t('镜头会保存到这台 Mac，选图、保存和生成也都在本机完成。连接后即可新建。')}</p>
    <div className="actions">
      <button onClick={close}>{t('继续预览')}</button>
      <button className="primary" onClick={connect}>{t('连接本机')}</button>
    </div>
  </dialog>;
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
  const [needConnect, setNeedConnect] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [notice, setNotice] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const pending = useRef(null);
  const menuRef = useRef(null);
  const actions = useRef({});
  const outdated = mode === 'online' && features !== null && !REQUIRED.every(f => features.includes(f));

  // First-run users often created the sample in Work while the app opens on Personal; land where the records are.
  async function connected(data) {
    setStopped(false);
    setFeatures(data.features || []);
    if (!data.jobs?.length) {
      try {
        const work = await request('work', 'list');
        if (work.jobs?.length) {
          setScope('work');
          data = work;
        }
      } catch {
        // Keep Personal when Work cannot be read.
      }
    }
    setInitial(data);
    setMode('online');
  }

  useEffect(() => {
    if (paired()) request('github', 'list').then(connected).catch(e => {
      disconnect();
      show({title: "连接失败", text: e.message});
    });
  }, []);

  useEffect(() => {
    if (!waiting) return undefined;
    setElapsed(0);
    const timer = setInterval(() => setElapsed(s => s + 1), 1000);
    return () => clearInterval(timer);
  }, [waiting]);

  async function launch() {
    if (pending.current) return;
    const local = location.origin === 'http://127.0.0.1:18766';
    if (local && !stopped) {
      location.assign('/open');
      return;
    }
    if (!local && location.origin !== 'https://h3-render-studio.vercel.app') {
      setNotice("请从 https://h3-render-studio.vercel.app 启动，或双击 H3 Studio Launcher。");
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    const nonce = crypto.randomUUID().replaceAll('-', '');
    const timeout = setTimeout(() => controller.abort(), 60000);
    setWaiting(true);
    setNotice('');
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
      if (controller.signal.aborted) throw Error(TIMEOUT_NOTICE);
      const data = await request('github', 'list', {}, controller.signal);
      if (!controller.signal.aborted) await connected(data);
    } catch (error) {
      if (pending.current === controller) {
        disconnect();
        setNotice(error.message);
      }
    } finally {
      clearTimeout(timeout);
      if (pending.current === controller) {
        pending.current = null;
        setWaiting(false);
      }
    }
  }

  function cancelConnect() {
    const controller = pending.current;
    pending.current = null;
    controller?.abort();
    setWaiting(false);
    setElapsed(0);
    setNotice('');
  }

  function preview() {
    cancelConnect();
    setMode('preview');
  }

  function connectNow() {
    setNeedConnect(false);
    setMode('gate');
    launch();
  }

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
      show({title:"请更新本机连接器", text:"当前运行的版本不支持从网页关闭。请先退出旧进程，再启动新版连接器。"});
      return;
    }
    if (!window.confirm(t('关闭这台 Mac 的 H3 服务？所有已连接的标签页都会断开，已提交的 Colab 任务会继续运行。'))) return;
    setStopping(true);
    try {
      await request(scope, 'shutdown');
      disconnect();
      setStopped(true);
      setMode('gate');
    } catch (error) {
      show({title:"关闭本机服务失败", text:error.message});
    } finally {
      setStopping(false);
    }
  }

  if (mode === 'gate') {
    return <>
      <Gate stopped={stopped} onPreview={preview} launch={launch} waiting={waiting} notice={notice} elapsed={elapsed} cancel={cancelConnect}/>
      {dialog && <Dialog info={dialog} close={() => show(null)}/>}
    </>;
  }

  return <>
    <div className="shell">
      <nav className="rail" aria-label={t('主导航')}>
        <div className="logo" aria-hidden="true">H3</div>
        <button aria-current={view === 'studio'} title={t('工作室')} aria-label={t('工作室')} onClick={() => setView('studio')}>⌂</button>
        <button aria-current={view === 'library'} title={t('模板库')} aria-label={t('模板库')} onClick={() => setView('library')}>▦</button>
        <span className="sp"/>
        <a className="rail-help" aria-label={t('联机说明')} title={t('联机说明')} href="#guide" target="_blank" rel="noreferrer">?</a>
        <div className="settingswrap" ref={menuRef}>
          <button title={t('设置')} aria-label={t('设置')} aria-expanded={menu} onClick={() => setMenu(m => !m)}>⚙︎</button>
          {menu && <div className="settings" role="menu">
            <LanguagePicker/>
            <button role="menuitem" disabled={!actions.current.connect} onClick={() => settingsAction('connect')}>{t('连接 Colab')}<small>{t('仅工作外')}</small></button>
            <button role="menuitem" disabled={!actions.current.sync} onClick={() => settingsAction('sync')}>{t('同步结果')}</button>
            {mode === 'online' && <button role="menuitem" disabled={stopping} onClick={stopService}>{t('关闭本机服务')}</button>}
            <button role="menuitem" onClick={() => {disconnect(); location.reload();}}>{t('返回入口')}</button>
          </div>}
        </div>
      </nav>
      <main className="main">
        {outdated && <div className="outdated" role="alert">{t('本机连接器版本较旧，请关闭旧服务并从发布页更新启动器。')}</div>}
        <Studio key={scope + mode} scope={scope} online={mode === 'online'} initial={initial} readOnly={outdated}
          changeScope={changeScope} show={show} view={view} setView={setView} actions={actions}
          onNeedsConnection={() => setNeedConnect(true)}
          shot={drafts[scope]} update={patch => setDrafts(old => ({...old, [scope]: {...old[scope], ...patch}}))}/>
      </main>
    </div>
    {needConnect && <ConnectPrompt close={() => setNeedConnect(false)} connect={connectNow}/>}
    {dialog && <Dialog info={dialog} close={() => show(null)}/>}
  </>;
}

function LocalizedStudio() {
  useSyncExternalStore(subscribeLanguage, () => language);
  const [guide, setGuide] = useState(() => location.hash === '#guide');
  useEffect(() => {
    const navigate = () => setGuide(location.hash === '#guide');
    window.addEventListener('hashchange', navigate);
    return () => window.removeEventListener('hashchange', navigate);
  }, []);
  return guide ? <ConnectionGuide/> : <App/>;
}

createRoot(document.getElementById('root')).render(<LocalizedStudio/>);
