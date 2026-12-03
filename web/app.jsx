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

function Gate({onPreview, onConnected, stopped}) {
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
      setNotice("请从 https://h3-render-studio.vercel.app 启动，或双击 H3 Studio Launcher。");
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    const nonce = crypto.randomUUID().replaceAll('-', '');
    const timeout = setTimeout(() => controller.abort(), 60000);
    setWaiting(true);
    setNotice("请允许打开启动器，并允许浏览器访问本地网络。");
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
      if (controller.signal.aborted) throw Error("连接超时。请双击启动器完成组件检查，再回到此页重试，并允许本地网络访问。");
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
    <LanguagePicker/>
    <div className="slate" aria-hidden="true"><div className="clapper"/><b>H3</b><span>24 FPS</span></div>
    <h1>{t('私人影像工作台')}</h1><p>{t('连接这台 Mac，打开你的镜头和渲染记录。')}</p>
    <button className="primary" onClick={launch} disabled={waiting}>{waiting ? t('等待本机连接…') : t('启动本机工作台')}</button>
    {(notice || stopped) && <p role="status">{t(notice) || t('本机服务已关闭。')}</p>}
    <a href={connectorDownload}>{t('下载 macOS 连接器')}</a>
    <button disabled={waiting} onClick={onPreview}>{t('预览空白工作台')}</button>
    <a href="#guide" target="_blank" rel="noreferrer">{t('联机说明')}</a>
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
      show({title: "连接失败", text: e.message});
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
      <Gate stopped={stopped} onConnected={connected} onPreview={() => setMode('preview')}/>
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
          shot={drafts[scope]} update={patch => setDrafts(old => ({...old, [scope]: {...old[scope], ...patch}}))}/>
      </main>
    </div>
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
