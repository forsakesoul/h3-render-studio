import {language, t} from './i18n';
import React, {useEffect, useRef, useState} from 'react';
import {JobThumb} from './editor';

const categories = ["全部", "产品短片", "片头与片尾", "字幕", "我的成片"];
const productCats = ["全部", "产品短片", "片头与片尾", "字幕"];
const mineCats = ["全部", "我的成片"];

function dateText(seconds) {
  return new Date(seconds * 1000).toLocaleDateString(language);
}

// The product card's cover cycles between the title card and the shot, as in the prototype.
function Detail({done, scope, readOnly, busy, onApply, onClose}) {
  const [pick, setPick] = useState(done[0]?.id || '');
  const [frame, setFrame] = useState(0);
  const picked = done.find(job => job.id === pick) || done[0];
  useEffect(() => {
    const timer = setInterval(() => setFrame(k => (k + 1) % 2), 1500);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const esc = e => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, []);
  return <div className="detail" role="dialog" aria-label={t('模板详情')}>
    <div className="dstage">
      <div className="screen">
        {frame === 1 && picked
          ? <><JobThumb scope={scope} job={picked} enabled={!readOnly} className="fill"/><div className="cap"><span>{t('一句字幕')}</span></div></>
          : <div className="tc"><span>{t('产品短片')}</span></div>}
      </div>
    </div>
    <div className="dpanel">
      <div className="dnav"><button className="circle" onClick={onClose} aria-label={t('关闭')}>✕</button><span className="sp"/>
        <small>{done.length}{t('可用镜头')}</small></div>
      <h2>{t('产品短片')}</h2>
      <p>{t('片头标题卡淡入 → 原镜头按实际时长播放、可叠一句字幕 → 片尾标题收束。适合把单个 H3 镜头包装成可发布的短片。')}</p>
      <div className="src"><i>↗</i>{t('改编自 HyperFrames product-promo · Apache-2.0')}</div>
      <h4>{t('套用到哪个镜头')}</h4>
      {done.length
        ? <div className="pickshot">{done.map(job => <button key={job.id} aria-pressed={job.id === picked?.id} onClick={() => setPick(job.id)}>
          <JobThumb scope={scope} job={job} enabled={!readOnly}/>{job.prompt}<small>{job.size.replace('x', ' × ')}
            {job.promos.length ? t(' · 已有短片') : ''}</small></button>)}</div>
        : <p>{t('还没有已完成的镜头。')}</p>}
      <button className="primary" disabled={!picked || readOnly || busy} onClick={() => onApply(picked.id)}>{t('套用模板 ✦')}</button>
      <div className="dl"><span>{t('查看来源与许可')}</span><span>{t('导出工程含 LICENSE / NOTICE')}</span></div>
      <div className="kv"><span>{t('时长')}</span><b>{t('1.5s + 镜头 + 1s')}</b></div>
      <div className="kv"><span>{t('画幅')}</span><b>{t('跟随镜头')}</b></div>
      <div className="kv"><span>{t('音轨')}</span><b>{t('跟随镜头（仅镜头段）')}</b></div>
      <div className="kv"><span>{t('可编辑')}</span><b>{t('标题 · 字幕')}</b></div>
      <div className="kv"><span>{t('渲染')}</span><b>{t('本机 HyperFrames 0.8.123')}</b></div>
    </div>
  </div>;
}

export default function Library({scope, jobs, readOnly, busy, onApply, onOpenPromo, onNew}) {
  const [category, setCategory] = useState("全部");
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const search = useRef(null);
  const done = jobs.filter(job => job.state === 'done');
  const needle = query.trim();
  const mine = jobs.flatMap(job => job.promos.map(promo => ({job, promo})))
    .filter(({job, promo}) => !needle || (promo.title || '').includes(needle) || job.prompt.includes(needle));
  const showProduct = productCats.includes(category) && (!needle || t('产品短片').toLowerCase().includes(needle.toLowerCase()));
  const showMine = mineCats.includes(category);
  const cover = done[0];

  useEffect(() => {
    const k = e => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); search.current?.focus(); } };
    document.addEventListener('keydown', k);
    return () => document.removeEventListener('keydown', k);
  }, []);

  return <section className="library" aria-label={t('模板库')}>
    <div className="lhead"><h1>H3 Studio</h1><span className="crumb">{t('模板库')}</span><span className="sp"/>
      <input ref={search} className="lsearch" value={query} onChange={e => setQuery(e.target.value)} placeholder={t('搜索模板…   ⌘K')} aria-label={t('搜索模板')}/></div>
    <div className="chips" role="group" aria-label={t('分类')}>
      {categories.map(item => <button key={item} aria-pressed={item === category} onClick={() => setCategory(item)}>{t(item)}</button>)}
    </div>
    <div className="grid">
      <aside className="intro">
        <small>{t('让镜头变成成片')}</small>
        <h2>{t('给 H3 镜头')}<br/>{t('套一个片子')}</h2>
        <p>{t('选模板，挑一条已完成的镜头，改标题和字幕，本机合成 MP4。')}</p>
        <button className="b1" disabled={readOnly || busy} onClick={onNew}>{t('＋ 新建镜头')}</button>
        <button className="b2" disabled={!done.length || busy} title={!done.length ? t('还没有已完成的镜头。') : undefined}
          onClick={() => setOpen(true)}>{t('套用产品短片 ↗')}</button>
        <p className="count">{t('1 个可用模板 ·')}{jobs.reduce((n, job) => n + job.promos.length, 0)}{t('条我的成片')}</p>
      </aside>
      {showProduct && <div className="card" role="button" tabIndex={0} onClick={() => setOpen(true)}
        onKeyDown={e => { if (e.key === 'Enter') setOpen(true); }}>
        <span className="badge">{t('★ 可用')}</span>
        <div className="cv">
          {cover ? <JobThumb className="sh" scope={scope} job={cover} enabled={!readOnly}/> : <div className="sh gradient"/>}
          <div className="tcard"><span>{t('产品短片')}</span></div>
        </div>
        <div className="meta"><b>{t('产品短片')}</b><small>{t('片头 + 原镜头 + 字幕 + 片尾 · 跟随画幅')}</small></div>
      </div>}
      {showProduct && <div className="card off" aria-disabled="true">
        <span className="badge">{t('规划中')}</span><div className="cv"><div className="glitch">SIGNAL</div></div>
        <div className="meta"><b>{t('故障艺术标题')}</b><small>{t('示意，本次不做')}</small></div></div>}
      {showProduct && <div className="card off" aria-disabled="true">
        <span className="badge">{t('规划中')}</span><div className="cv"><div className="outro"><i/></div></div>
        <div className="meta"><b>{t('Logo 片尾')}</b><small>{t('示意，本次不做')}</small></div></div>}
      {showMine && mine.map(({job, promo}) => <div className="card" role="button" tabIndex={0} key={promo.id}
        onClick={() => onOpenPromo(job.id, promo.id)} onKeyDown={e => { if (e.key === 'Enter') onOpenPromo(job.id, promo.id); }}>
        <span className="badge">{promo.legacy ? t('旧成片') : t('我的成片')}</span>
        <div className="cv"><JobThumb className="sh static" scope={scope} job={job} enabled={!readOnly}/></div>
        <div className="meta"><b>{promo.legacy ? t('旧成片 · ') + dateText(promo.created) : promo.title}</b>
          <small>{job.prompt}</small></div>
      </div>)}
    </div>
    {open && <Detail done={done} scope={scope} readOnly={readOnly} busy={busy} onApply={id => { setOpen(false); onApply(id); }}
      onClose={() => setOpen(false)}/>}
  </section>;
}
