import {t} from './i18n';
import React, {useEffect, useRef, useState} from 'react';
import {BAD_RESPONSE, request, UNREACHABLE} from './connector';
import ColabCliPanel from './ColabCliPanel';
import Editor, {JobThumb} from './editor';
import Library from './library';
import ShotEditor from './ShotEditor';

// A Map, so a state such as '__proto__' is looked up as plain text and never as an inherited property.
export const states = new Map([['draft', "已保存"], ['queued', "等待 Colab"], ['running', "运行中"], ['done', "已保存成品"], ['failed', "执行失败"]]);

function ago(seconds) {
  const d = Math.max(0, Date.now() / 1000 - seconds);
  if (d < 60) return t('刚刚');
  if (d < 3600) return Math.floor(d / 60) + t(' 分钟前');
  if (d < 86400) return Math.floor(d / 3600) + t(' 小时前');
  return Math.floor(d / 86400) + t(' 天前');
}

// The server's list is the source of truth; a newly made promo is merged in locally so a failed refresh loses nothing.
function addPromo(listing, jobId, item) {
  if (!listing) return listing;
  return {...listing, jobs: listing.jobs.map(row => row.id !== jobId || row.promos.some(p => p.id === item.id)
    ? row : {...row, promos: [item, ...row.promos]})};
}

export default function Studio({scope, online, initial, readOnly, changeScope, show, shot, update, view, setView, actions, onNeedsConnection}) {
  const [listing, setListing] = useState(initial);
  const [message, notice] = useState('');
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const inputRef = useRef(null);
  const [sel, setSel] = useState({jobId: '', promoId: '', block: 'shot'});
  const [draftNew, setDraftNew] = useState(false);
  const [tpl, setTpl] = useState({});
  const [query, setQuery] = useState('');
  const [tab, setTab] = useState('seg');
  const personal = scope === 'github';
  const jobs = listing?.jobs || [];
  const job = jobs.find(j => j.id === sel.jobId) || null;
  const promo = job?.promos.find(p => p.id === sel.promoId) || null;
  const mode = !job ? 'none' : promo ? 'promo' : tpl[job.id] ? 'html' : 'shot';
  const draft = (job && tpl[job.id]) || {title: '', sub: ''};
  const canCompose = Boolean(job) && job.state === 'done' && mode !== 'shot' && mode !== 'none'
    && draft.title.trim().length > 0 && draft.title.length <= 48 && draft.sub.length <= 100;
  // What the user is looking at now; a finished request only moves the selection if it still matches its origin.
  const here = useRef({});
  here.current = {scope, jobId: sel.jobId, draftNew};

  // A second click while a request is running is ignored; errors become the status line.
  async function run(action) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    try {
      await action();
    } catch (e) {
      notice(e.message);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  // The periodic sync is followed by one fresh list, so the view ends on the connector's final state.
  async function refresh(sync = false) {
    let data = await request(scope, 'list');
    if (personal && sync && !readOnly) {
      for (const row of data.jobs) {
        if (['queued', 'running'].includes(row.state)) await request(scope, 'sync', {id: row.id});
      }
      data = await request(scope, 'list');
    }
    setListing(data);
  }

  useEffect(() => {
    if (!online) return undefined;
    if (!initial) run(refresh);
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') run(() => refresh(!readOnly));
    }, 60000);
    return () => clearInterval(timer);
  }, []);

  // The rail's settings menu reaches these through the App-owned ref.
  useEffect(() => {
    if (!actions) return;
    actions.current = {
      connect: personal && online && !readOnly ? () => run(connect) : null,
      connectExplainer: personal && online && !readOnly ? () => run(connectExplainer) : null,
      sync: online && !readOnly ? () => run(() => refresh(true)) : null,
    };
  });

  async function save() {
    if (!shot.first || !shot.prompt.trim()) throw Error("请选择首帧并填写运动提示词。");
    const created = await request(scope, 'save', {
      first: shot.first.url.split(',')[1], last: shot.last?.url.split(',')[1],
      prompt: shot.prompt, size: shot.size, seed: shot.seed === '' ? null : Number(shot.seed)});
    await refresh();
    setDraftNew(false);
    setSel({jobId: created.id, promoId: '', block: 'shot'});
    notice("已保存到本机。");
  }

  async function connect() {
    const data = await request(scope, 'connect');
    const text = "在自己的 GPU 笔记本中运行配置、Drive 连接、模型目录、完整性、Drive 支持和视频模板定义单元。复制下方代码到新单元并运行。空闲两分钟后停止监听。";
    if (data.colab_cli) {
      show({title: "连接当前工作区的 Colab", content: <ColabCliPanel scope={scope} kind="h3" text={text} code={data.code} notebook={data.notebook}/>});
      return;
    }
    show({title: "连接当前工作区的 Colab", text, code: data.code, notebook: data.notebook});
  }

  async function connectExplainer() {
    const data = await request(scope, 'connect', {kind: 'explainer'});
    const text = "讲解片由 explainer.py 从本机 motion-use 工程排队。笔记本选 CPU 高 RAM 运行时，在 Colab Secrets 中保存 AZURE_SPEECH_KEY，运行配置、Drive 连接和 Drive 支持单元后，复制下方代码到新单元并运行。空闲两分钟后停止监听。";
    if (data.colab_cli) {
      show({title: "连接讲解片 Colab（CPU）", content: <ColabCliPanel scope={scope} kind="explainer" text={text} code={data.code} notebook={data.notebook}/>});
      return;
    }
    show({title: "连接讲解片 Colab（CPU）", text, code: data.code, notebook: data.notebook});
  }

  async function submit(id) {
    await request(scope, 'submit', {id});
    await refresh();
    notice("已排队，请保持 Colab 执行单元运行。");
  }

  async function reveal(id, promoId) {
    await request(scope, 'reveal', promoId ? {id, promo: promoId} : {id});
  }

  // A dropped or unreadable reply does not prove the render failed, and the promo may already be on disk, so the
  // list is refreshed and the user decides; nothing is re-run automatically.
  async function compose() {
    const id = job.id, wanted = tpl[id];
    let made;
    try {
      made = await request(scope, 'compose', {id, title: wanted.title.trim(), subtitle: wanted.sub.trim()});
    } catch (e) {
      if (e.message !== UNREACHABLE && e.message !== BAD_RESPONSE) throw e;
      notice("可能已生成，正在刷新…");
      try {
        await refresh();
        notice("连接中断，可能已生成，请在成片列表确认。");
      } catch {
        notice("连接中断，可能已生成；列表也暂时无法刷新，请稍后在成片列表确认。");
      }
      return;
    }
    setListing(old => addPromo(old, id, made));
    const at = here.current;
    if (at.scope === scope && at.jobId === id && !at.draftNew) setSel({jobId: id, promoId: made.id, block: 'intro'});
    notice("MP4 和可编辑工程已另存到镜头目录。");
    try {
      await refresh();
    } catch {
      notice("MP4 已生成，但列表刷新失败；请稍后同步结果。");
    }
  }

  function applyTemplate(id) {
    if (lock.current || readOnly) return;
    notice('');
    setTpl(old => ({...old, [id]: old[id] || {title: '', sub: ''}}));
    setSel({jobId: id, promoId: '', block: 'intro'});
    setDraftNew(false);
    setView('studio');
    setTab('seg');
    setTimeout(() => inputRef.current?.focus(), 50);
  }

  function pickJob(row) {
    if (lock.current) return;
    notice('');
    setDraftNew(false);
    setSel({jobId: row.id, promoId: '', block: tpl[row.id] ? 'intro' : 'shot'});
  }

  function pickPromo(row, item) {
    if (lock.current) return;
    notice('');
    setDraftNew(false);
    setTpl(old => ({...old, [row.id]: {title: item.title || '', sub: item.subtitle || ''}}));
    setSel({jobId: row.id, promoId: item.id, block: 'intro'});
    setView('studio');
  }

  // Editing a title or caption switches the preview back to the live HTML; the generated promo stays in the list.
  function edit(patch) {
    setTpl(old => ({...old, [job.id]: {...(old[job.id] || {title: '', sub: ''}), ...patch}}));
    if (sel.promoId) setSel(s => ({...s, promoId: ''}));
  }

  function setBlock(block) {
    notice('');
    setSel(s => ({...s, block}));
  }

  function startNew() {
    if (lock.current) return;
    if (!online) {
      onNeedsConnection();
      return;
    }
    setDraftNew(true);
    setSel({jobId: '', promoId: '', block: 'shot'});
  }

  const needle = query.trim();
  const shown = jobs.filter(row => !needle || row.prompt.includes(needle));
  const segments = mode === 'shot' ? [['shot', t('原镜头')]]
    : [['intro', t('片头')], ['shot', t('原镜头')], ['outro', t('片尾')], ['cap', t('字幕')]];

  function clipList() {
    if (tab === 'mine') {
      const done = jobs.filter(row => row.state === 'done');
      return done.length ? done.map(row => <button key={row.id} className={'clip' + (row.id === sel.jobId && !draftNew ? ' sel' : '')}
        disabled={busy} onClick={() => pickJob(row)}><JobThumb scope={scope} job={row} enabled={!readOnly && online}/>
        <div><b>{row.prompt}</b><small>{row.kind === 'explainer' ? t('讲解片') + ' · ' : ''}{row.size.replace('x', ' × ')}{row.promos.length ? ' · ✦ ' + row.promos.length + t(' 个成片') : ''}</small></div></button>)
        : <div className="hint">{t('还没有已完成的镜头。')}</div>;
    }
    if (tab === 'tpl') return <>
      <button className="clip" disabled={busy || readOnly} onClick={() => job?.state === 'done' && !draftNew ? applyTemplate(job.id) : notice("先选择一条已完成的镜头，再套用模板。")}>
        <span className="th title"><i>TITLE</i></span><div><b>{t('产品短片')}<span className="tagx">{t('可用')}</span></b><small>{t('片头 + 镜头 + 片尾')}</small></div></button>
      <div className="clip off"><span className="th black"/><div><b>{t('故障艺术标题')}<span className="tagx">{t('规划中')}</span></b><small>{t('示意，本次不做')}</small></div></div>
      <div className="clip off"><span className="th outro"/><div><b>{t('Logo 片尾')}<span className="tagx">{t('规划中')}</span></b><small>{t('示意，本次不做')}</small></div></div>
    </>;
    if (!job || draftNew) return <div className="hint">{draftNew ? t('新镜头保存后，这里会出现片段。') : t('选择左侧一条镜头。')}</div>;
    if (job.state !== 'done') return <div className="hint">{t('镜头渲染完成后可在这里套用模板、编辑片段。')}</div>;
    if (mode === 'shot') return <div className="hint">{t('这条镜头还没有套用模板。在检查器点「✦ 套用模板」。')}</div>;
    return segments.map(([k, name]) => <button key={k} className={'clip' + (sel.block === k ? ' sel' : '')} onClick={() => setBlock(k)}>
      {k === 'shot' ? <JobThumb scope={scope} job={job} enabled={!readOnly && online}/>
        : k === 'cap' ? <span className="th cap"><i>{t('字幕')}</i></span>
          : <span className="th title"><i>{name}</i></span>}
      <div><b>{name}</b><small>{k === 'cap' ? (draft.sub || t('未填写')) : k === 'shot' ? job.size.replace('x', ' × ') : ''}</small></div></button>);
  }

  const clips = <aside className="clips" aria-label={t('片段')}>
    <div className="ctabs" role="tablist">
      {[['seg', t('片段')], ['mine', t('我的镜头')], ['tpl', t('模板')]].map(([k, name]) =>
        <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{name}</button>)}
    </div>
    <div className="clist">{clipList()}</div>
  </aside>;

  const title = draftNew ? t('新建镜头')
    : !job ? '—'
      : (mode === 'promo' && promo ? '✦ ' + (promo.legacy ? t('旧成片') : promo.title) + ' — '
        : mode === 'html' && draft.title ? '✦ ' + draft.title + ' — ' : '') + job.prompt;

  if (view === 'library') {
    return <Library scope={scope} jobs={jobs} readOnly={readOnly} busy={busy} onApply={applyTemplate} onNew={() => { if (!online) { onNeedsConnection(); return; } setView('studio'); startNew(); }}
      onOpenPromo={(jobId, promoId) => {
        const row = jobs.find(j => j.id === jobId), item = row?.promos.find(p => p.id === promoId);
        if (row && item) pickPromo(row, item);
      }}/>;
  }

  const filesLabel = listing?.path || '';
  return <div className="body">
    <aside className="proj" aria-label={t('渲染记录')}>
      <div className="projtop"><b>{t('渲染记录')}</b><small>{jobs.length}</small></div>
      <div className="seg" role="group" aria-label={t('本机工作区')}>
        {['github', 'work'].map(key => <button key={key} disabled={busy} aria-pressed={key === scope}
          title={key === 'github' ? t('工作外：保存后可提交到 Drive，用 Colab 云端渲染') : t('工作中：样例和素材只保存在本机')}
          onClick={() => changeScope(key)}>{key === 'github' ? t('工作外') : t('工作中')} <small>{key}</small></button>)}
      </div>
      <p className="seghint">{t('工作外：云端渲染 · 工作中：仅本机')}</p>
      <button className="newbtn" disabled={readOnly || busy} onClick={startNew}>{t('＋ 新建镜头')}</button>
      <input className="search" placeholder={t('搜索镜头…')} value={query} onChange={e => setQuery(e.target.value)}/>
      <div className="plist">
        {shown.map(row => <div className={'pitem' + (row.id === sel.jobId && !draftNew ? ' sel' : '')} key={row.id}>
          <button className="pmain" disabled={busy} onClick={() => pickJob(row)}>
            <JobThumb scope={scope} job={row} enabled={!readOnly && online}/>
            <span className="ptext"><b>{row.prompt}</b>
              <small><i className={'dot ' + row.state}/>{t(states.get(row.state)) ?? row.state} · {row.size.replace('x', ' × ')} · {ago(row.created)}</small>
              {row.reason && <small title={t(row.reason)}>{t(row.reason)}</small>}</span>
          </button>
          {row.promos.map(item => <button key={item.id} className={'psub' + (item.id === sel.promoId ? ' sel' : '')}
            disabled={busy} onClick={() => pickPromo(row, item)}>✦ {item.legacy ? t('旧成片') : item.title}</button>)}
          {personal && !readOnly && row.state === 'draft' && <button className="psub" disabled={busy}
            onClick={() => run(() => submit(row.id))}>{t('提交到 Drive')}</button>}
        </div>)}
        {!shown.length && <div className="empty">{!online ? <>
          <span>{t('只读预览：连接本机后可新建、保存和生成。')}</span>
          <button onClick={onNeedsConnection}>{t('连接本机')}</button>
        </> : listing ? t('这个工作区还没有渲染任务。') : t('正在读取本机记录…')}</div>}
      </div>
      <div className="ws-foot"><span>{filesLabel}</span><b>{online ? t('● 本机已连接') : t('离线预览')}</b></div>
    </aside>
    <Editor scope={scope} job={draftNew ? null : job} promo={draftNew ? null : promo} mode={draftNew ? 'none' : mode}
      draft={draft} onEdit={edit} block={sel.block} setBlock={setBlock} busy={busy} readOnly={readOnly}
      notice={message} clips={clips} inputRef={inputRef} title={title} canCompose={canCompose}
      emptyText={draftNew ? t('选择首帧后在此预览')
        : online ? t('选择一条镜头，或新建镜头')
          : <><span>{t('只读预览：连接本机后可新建、保存和生成。')}</span><button onClick={onNeedsConnection}>{t('连接本机')}</button></>}
      form={draftNew ? <ShotEditor shot={shot} update={update} save={() => run(save)} busy={busy || readOnly}
        path={listing?.path || ('~/Code/' + scope + '/h3-renders/')} notice={notice} readOnly={readOnly}/> : null}
      onCompose={() => run(compose)} onApplyTemplate={() => applyTemplate(job.id)}
      onSync={() => run(() => refresh(true))}
      onReveal={kind => run(() => reveal(job.id, kind === 'promo' ? promo.id : ''))}/>
  </div>;
}
