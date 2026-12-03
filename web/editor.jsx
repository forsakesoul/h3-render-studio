import {t} from './i18n';
import React, {useEffect, useRef, useState} from 'react';
import {request} from './connector';

export const INTRO = 1.5;
export const OUTRO = 1;
const NAMES = {intro: "片头", shot: "原镜头", outro: "片尾", cap: "字幕", aud: "音轨"};

export const fmt = x => {
  const m = Math.floor(x / 60), s = x % 60;
  return String(m).padStart(2, '0') + ':' + s.toFixed(2).padStart(5, '0');
};

// Segments on the timeline: the template's fixed title cards around the shot.
export function plan(mode, shotDur) {
  if (!shotDur) return [];
  if (mode === 'shot') return [{k: 'shot', start: 0, dur: shotDur}];
  return [{k: 'intro', start: 0, dur: INTRO}, {k: 'shot', start: INTRO, dur: shotDur},
    {k: 'outro', start: INTRO + shotDur, dur: OUTRO}];
}

function segAt(segs, t) {
  for (const s of segs) if (t < s.start + s.dur) return {k: s.k, local: Math.max(0, t - s.start)};
  const last = segs[segs.length - 1];
  return last ? {k: last.k, local: last.dur} : {k: 'shot', local: 0};
}

// The hook only reports a result for the request key it is currently showing; anything older is hidden.
export function useMedia(scope, id, kind, promo, enabled, epoch = '') {
  const [nonce, setNonce] = useState(0);
  const key = JSON.stringify([scope, id || '', kind, promo || '', Boolean(enabled), nonce]);
  const [state, setState] = useState({key: '', url: '', error: ''});
  // A loaded media keeps its request when the selection moves; only a failed one is asked again.
  const seenEpoch = useRef(epoch);
  useEffect(() => {
    if (seenEpoch.current === epoch) return;
    seenEpoch.current = epoch;
    if (state.key === key && state.error) setNonce(n => n + 1);
  }, [epoch]);
  useEffect(() => {
    if (!enabled || !id) return undefined;
    let live = true, url = '';
    setState({key, url: '', error: ''});
    request(scope, 'media', {id, kind, promo}).then(blob => {
      if (!live) return;
      url = URL.createObjectURL(blob);
      setState({key, url, error: ''});
    }).catch(e => {
      if (live) setState({key, url: '', error: e.message});
    });
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
      setState({key: '', url: '', error: ''});
    };
  }, [scope, id, kind, promo, enabled, nonce]);
  const current = state.key === key;
  return {url: current ? state.url : '', error: current ? state.error : '', retry: () => setNonce(n => n + 1)};
}

// Results are tagged with the request key they answer, so a previous job's numbers are never shown for the new one.
export function useProbe(scope, id, enabled) {
  const key = JSON.stringify([scope, id || '', Boolean(enabled)]);
  const [state, setState] = useState({key: '', info: null});
  useEffect(() => {
    if (!enabled || !id) return undefined;
    let live = true;
    request(scope, 'probe', {id}).then(data => {
      if (live) setState({key, info: data});
    }).catch(e => {
      if (live) setState({key, info: {error: e.message}});
    });
    return () => {
      live = false;
    };
  }, [scope, id, enabled]);
  return state.key === key ? state.info : null;
}

// Thumbnails request their media only once they scroll into view.
export function JobThumb({scope, job, enabled, className = 'th'}) {
  const ref = useRef(null);
  const [near, setNear] = useState(typeof IntersectionObserver === 'undefined');
  useEffect(() => {
    if (near || !ref.current) return undefined;
    const io = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) {
        setNear(true);
        io.disconnect();
      }
    });
    io.observe(ref.current);
    return () => io.disconnect();
  }, [near]);
  const done = job.state === 'done';
  const cover = useMedia(scope, job.id, 'cover', undefined, enabled && near && done);
  const first = useMedia(scope, job.id, 'first', undefined, enabled && near && (!done || Boolean(cover.error)));
  const url = done && !cover.error ? cover.url : first.url;
  return <span className={className} ref={ref}>{url ? <img src={url} alt=""/> : null}</span>;
}

export default function Editor(props) {
  const {scope, job, promo, mode, draft, onEdit, block, setBlock, busy, readOnly, notice,
    clips, form, inputRef, onCompose, onApplyTemplate, onSync, onReveal, title, canCompose, emptyText} = props;
  const native = mode !== 'html';
  const legacy = mode === 'promo' && Boolean(promo?.legacy);
  const ready = Boolean(job) && job.state === 'done' && !readOnly;
  const shot = useMedia(scope, job?.id, 'shot', undefined, ready, promo?.id || '');
  const promoMedia = useMedia(scope, job?.id, 'promo', promo?.id, Boolean(promo) && !readOnly);
  const probe = useProbe(scope, job?.id, ready);
  const probeOk = probe && !probe.error ? probe : null;
  // Used only when the probe fails: the shot's own metadata, loaded by the browser. Keyed by job so it never leaks across jobs.
  const [shotMeta, setShotMeta] = useState(null);
  const shotMetaOk = shotMeta && shotMeta.key === job?.id ? shotMeta : null;
  // A legacy promo has no stored length, so its total comes from the MP4 that is actually playing, keyed by the promo.
  const legacyKey = legacy ? JSON.stringify([scope, job?.id, promo?.id]) : '';
  const [legacyMeta, setLegacyMeta] = useState(null);
  const legacyOk = legacy && legacyMeta && legacyMeta.key === legacyKey ? legacyMeta : null;
  const finite = v => typeof v === 'number' && Number.isFinite(v) && v > 0;
  const promoLen = mode !== 'promo' ? 0 : finite(promo?.duration) ? promo.duration : finite(legacyOk?.duration) ? legacyOk.duration : 0;
  const promoShot = promoLen ? promoLen - INTRO - OUTRO : 0;
  const shotDur = promoShot || (legacy ? 0 : probeOk?.duration || shotMetaOk?.duration || 0);
  const segs = plan(mode, shotDur);
  const total = segs.length ? segs[segs.length - 1].start + segs[segs.length - 1].dur : 0;
  const videoUrl = mode === 'promo' ? promoMedia.url : shot.url;
  // The probe's numbers when it worked, otherwise the browser's own metadata for the shot.
  const shotInfo = probeOk || (shotMetaOk ? {duration: shotMetaOk.duration, width: shotMetaOk.width, height: shotMetaOk.height} : null);
  const sizeText = shotInfo ? shotInfo.width + ' × ' + shotInfo.height : t('读取中…');
  const durText = shotInfo ? shotInfo.duration.toFixed(2) + ' s' : (probe?.error ? t('读取失败') : t('读取中…'));
  const frameSize = mode === 'promo' && finite(promo?.width) ? {w: promo.width, h: promo.height}
    : mode === 'promo' && legacy ? (finite(legacyOk?.width) ? {w: legacyOk.width, h: legacyOk.height} : null)
      : probeOk ? {w: probeOk.width, h: probeOk.height} : shotMetaOk ? {w: shotMetaOk.width, h: shotMetaOk.height} : null;

  const [menu, setMenu] = useState(false);
  const menuRef = useRef(null);
  useEffect(() => {
    if (!menu) return undefined;
    const outside = e => { if (!menuRef.current?.contains(e.target)) setMenu(false); };
    const esc = e => { if (e.key === 'Escape') setMenu(false); };
    document.addEventListener('pointerdown', outside);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('keydown', esc);
    };
  }, [menu]);
  const [zoom, setZoom] = useState(1);
  const [seg, setSeg] = useState('shot');
  const [playing, setPlaying] = useState(false);
  const videoRef = useRef(null), timeRef = useRef(null), headRef = useRef(null), knobRef = useRef(null), fillRef = useRef(null);
  const progRef = useRef(null);
  const segsRef = useRef(segs), totalRef = useRef(total), segNow = useRef('shot');
  segsRef.current = segs;
  totalRef.current = total;
  const clk = useRef({t: 0, playing: false, last: 0, wasShot: false, raf: 0});
  const seqRef = useRef(0);
  const pendingSeek = useRef(null);

  // Leaving the editor (for example for the library mid-playback) stops the clock and any pending seek.
  useEffect(() => () => {
    const c = clk.current;
    c.playing = false;
    cancelAnimationFrame(c.raf);
    seqRef.current++;
    pendingSeek.current?.();
  }, []);

  function paint(t, cur) {
    const all = totalRef.current;
    if (timeRef.current) timeRef.current.textContent = fmt(t) + ' / ' + fmt(all);
    const pct = all ? t / all * 100 : 0;
    if (progRef.current) progRef.current.setAttribute('aria-valuenow', t.toFixed(2));
    if (headRef.current) headRef.current.style.left = pct + '%';
    if (knobRef.current) knobRef.current.style.left = pct + '%';
    if (fillRef.current) fillRef.current.style.width = pct + '%';
    const k = cur ? cur.k : 'shot';
    if (k !== segNow.current) {
      segNow.current = k;
      setSeg(k);
    }
  }

  // Title cards are overlays driven by the clock; the shot segment follows the original video.
  function htmlTick() {
    const c = clk.current, v = videoRef.current;
    const cur = segAt(segsRef.current, c.t);
    if (v && cur.k === 'shot') {
      if (!c.wasShot || Math.abs(v.currentTime - cur.local) > 0.12) v.currentTime = cur.local;
      if (c.playing && v.paused) v.play().catch(() => {
        if (clk.current.playing) pause();
      });
    } else if (v && !v.paused) v.pause();
    c.wasShot = cur.k === 'shot';
    paint(c.t, cur);
  }

  // In the shot segment the clock is the original video's own time, and it holds until that video is really playing.
  function frame(now) {
    const c = clk.current, v = videoRef.current, segsNow = segsRef.current;
    const dt = (now - c.last) / 1000;
    c.last = now;
    if (c.playing) {
      const shotSeg = segsNow.find(s => s.k === 'shot');
      const inShot = Boolean(shotSeg && segAt(segsNow, c.t).k === 'shot');
      if (inShot) {
        if (v && v.ended) c.t = shotSeg.start + shotSeg.dur;
        else if (v && !v.paused) c.t = shotSeg.start + v.currentTime;
      } else {
        const seg = segsNow.find(x => c.t < x.start + x.dur);
        c.t = Math.min(seg ? seg.start + seg.dur : totalRef.current, c.t + dt);
      }
    }
    if (c.t >= totalRef.current) {
      c.playing = false;
      setPlaying(false);
    }
    htmlTick();
    if (c.playing) c.raf = requestAnimationFrame(frame);
  }

  function play() {
    const c = clk.current;
    if (c.playing || !totalRef.current) return;
    if (c.t >= totalRef.current) c.t = 0;
    c.playing = true;
    c.last = performance.now();
    setPlaying(true);
    c.raf = requestAnimationFrame(frame);
  }

  function pause() {
    const c = clk.current;
    c.playing = false;
    cancelAnimationFrame(c.raf);
    setPlaying(false);
    if (videoRef.current) videoRef.current.pause();
    htmlTick();
  }

  // Seeking the video is asynchronous; only the newest seek may paint, and it waits for 'seeked' (bounded).
  async function seekHtml(x) {
    pendingSeek.current?.();
    pause();
    const my = ++seqRef.current;
    const c = clk.current, v = videoRef.current;
    c.t = Math.max(0, Math.min(totalRef.current, x));
    const cur = segAt(segsRef.current, c.t);
    if (v && cur.k === 'shot') {
      v.currentTime = cur.local;
      await new Promise(resolve => {
        const finish = () => {
          clearTimeout(timer);
          v.removeEventListener('seeked', finish);
          if (pendingSeek.current === finish) pendingSeek.current = null;
          resolve();
        };
        const timer = setTimeout(finish, 400);
        pendingSeek.current = finish;
        v.addEventListener('seeked', finish);
      });
    }
    if (my !== seqRef.current) return;
    c.wasShot = cur.k === 'shot';
    paint(c.t, cur);
  }

  function seek(x) {
    if (!native) return seekHtml(x);
    seqRef.current++;
    const v = videoRef.current;
    const t = Math.max(0, Math.min(totalRef.current, x));
    if (v) v.currentTime = t;
    paint(t, segAt(segsRef.current, t));
    return undefined;
  }

  function togglePlay() {
    if (native) {
      const v = videoRef.current;
      if (!v) return;
      if (v.paused) v.play().catch(() => {});
      else v.pause();
    } else if (clk.current.playing) pause();
    else play();
  }

  useEffect(() => {
    pendingSeek.current?.();
    pause();
    clk.current.t = 0;
    clk.current.wasShot = false;
    paint(0, segAt(segsRef.current, 0));
  }, [mode, job?.id, promo?.id]);

  useEffect(() => {
    const s = segs.find(x => x.k === block);
    const start = s ? s.start : (block === 'cap' || block === 'aud' ? INTRO : 0);
    seek(start + (block === 'shot' || block === 'cap' ? 0.2 : 0));
  }, [block, mode, total]);

  function scrub(event) {
    if (!event.target.closest('.ruler') || !total) return;
    const lanes = event.currentTarget, rect = lanes.getBoundingClientRect();
    const move = e => seek(Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)) * totalRef.current);
    move(event);
    lanes.setPointerCapture(event.pointerId);
    lanes.onpointermove = move;
    lanes.onpointerup = () => {
      lanes.onpointermove = null;
    };
  }

  function progressClick(event) {
    if (!total) return;
    const rect = event.currentTarget.getBoundingClientRect();
    seek((event.clientX - rect.left) / rect.width * total);
  }

  const pct = x => (total ? x / total * 100 : 0) + '%';

  // Title cards replace the frame in intro/outro; the caption sits over the shot segment, independently of it.
  function overlay() {
    if (native) return null;
    if (seg === 'intro' || seg === 'outro') return <div className="tc"><span>{draft.title || t('标题')}</span></div>;
    if (seg === 'shot' && draft.sub) return <div className="cap"><span>{draft.sub}</span></div>;
    return null;
  }

  function screen() {
    if (!job) return <div className="empty">{emptyText}</div>;
    if (readOnly) return <div className="empty">{t('本机连接器版本较旧，请重新运行 打开工作台.command 更新后查看预览')}</div>;
    if (job.state !== 'done') return <div className="empty">{job.state === 'failed' ? t('执行失败 · ') + (t(job.reason) || '') : t('等待渲染')}</div>;
    const failed = mode === 'promo' ? promoMedia : shot;
    if (failed.error) return <div className="empty">{t(failed.error)}<button onClick={failed.retry}>{t('重试加载')}</button></div>;
    if (!videoUrl && native) return <div className="empty">{t('正在加载…')}</div>;
    return <>
      {videoUrl && <video ref={videoRef} className="stage" src={videoUrl} playsInline preload="auto"
        style={{visibility: native || seg === 'shot' ? 'visible' : 'hidden'}}
        onTimeUpdate={native ? e => paint(e.currentTarget.currentTime, segAt(segsRef.current, e.currentTarget.currentTime)) : undefined}
        onPlay={native ? () => setPlaying(true) : undefined} onPause={native ? () => setPlaying(false) : undefined}
        onLoadedMetadata={legacy ? e => setLegacyMeta({key: legacyKey, duration: e.currentTarget.duration,
          width: e.currentTarget.videoWidth, height: e.currentTarget.videoHeight}) : undefined}/>}
      {overlay()}
    </>;
  }

  function inspector() {
    if (form) return form;
    if (!job) return <aside className="inspector"><div className="empty">{t('选择左侧的一条记录。')}</div></aside>;
    if (job.state !== 'done') return <aside className="inspector">
      <h3>{job.prompt}</h3>
      <div className="sub">{job.state === 'failed' ? t('执行失败') : t('等待渲染')}{job.reason ? ' · ' + t(job.reason) : ''}</div>
      <div className="kv"><span>{t('尺寸')}</span><b>{job.size.replace('x', ' × ')}</b></div>
      {!readOnly && <button className="primary" disabled={busy} onClick={onSync}>{t('同步结果')}</button>}
    </aside>;
    if (mode === 'shot') return <aside className="inspector">
      <h3>{t('原镜头')}</h3><div className="sub">{job.prompt}</div>
      <div className="kv"><span>{t('来源')}</span><b>{t('01-shot.mp4（只读）')}</b></div>
      <div className="kv"><span>{t('尺寸')}</span><b>{shotInfo ? sizeText : job.size.replace('x', ' × ')}</b></div>
      <div className="kv"><span>{t('时长')}</span><b>{durText}</b></div>
      <div className="kv"><span>{t('音轨')}</span><b>{probeOk ? (probeOk.audio ? t('有') : t('无')) : '—'}</b></div>
      <button className="primary green" disabled={busy || readOnly} onClick={onApplyTemplate}>{t('✦ 套用模板')}</button>
      <div className="sub">{t('原镜头不会被修改；每次生成都另存一份工程和成片。')}</div>
    </aside>;
    const locked = busy || readOnly || legacy;
    return <aside className="inspector">
      <h3>{t('产品短片')}</h3>
      <div className="sub">{job.prompt} · {legacy ? t('旧成片') : mode === 'promo' ? t('已生成') : t('未生成')}</div>
      {legacy && <>
        <div className="note">{t('旧成片没有标题和字幕记录，只能预览和下载。要修改，请从原镜头重新套用模板。')}</div>
        <button className="primary green" disabled={busy || readOnly} onClick={onApplyTemplate}>{t('从原镜头重新套模板')}</button>
      </>}
      {block === 'shot' && !legacy && <>
        <div className="kv"><span>{t('来源')}</span><b>{t('01-shot.mp4（只读）')}</b></div>
        <div className="kv"><span>{t('画幅')}</span><b>{shotInfo ? sizeText + t(' · 完整画面') : t('读取中…')}</b></div>
        <div className="kv"><span>{t('时长')}</span><b>{shotInfo ? durText + t(' · 不可裁剪') : durText}</b></div>
        <div className="kv"><span>{t('音轨')}</span><b>{probeOk ? (probeOk.audio ? t('AAC · 仅镜头段') : t('无')) : '—'}</b></div>
      </>}
      {(block === 'intro' || block === 'outro' || block === 'shot') && !legacy && <div className="f">
        <label>{t('片头与片尾标题（共用，1–48 字）')}</label>
        <input ref={inputRef} maxLength={48} value={draft.title} disabled={locked}
          onChange={e => onEdit({title: e.target.value})}/></div>}
      {(block === 'cap' || block === 'shot') && !legacy && <div className="f">
        <label>{t('镜头字幕（可选，最多 100 字）')}</label>
        <textarea rows="3" maxLength={100} value={draft.sub} disabled={locked}
          onChange={e => onEdit({sub: e.target.value})}/></div>}
      {block === 'aud' && <div className="kv"><span>{t('音轨')}</span><b>{probeOk?.audio ? t('AAC · 仅镜头段') : t('无')}</b></div>}
      {!legacy && <button className="primary" disabled={!canCompose || busy || readOnly} onClick={onCompose}>
        {mode === 'promo' ? t('重新生成 MP4') : t('生成 MP4')}</button>}
      {!legacy && <div className="sub">{t('生成会在本机合成，完成后预览切换为成片。')}</div>}
    </aside>;
  }

  const stateLine = job ? (job.state === 'done' ? (legacy ? t('旧成片 product-promo.mp4') : mode === 'promo' ? t('本机成片 product-promo.mp4') : mode === 'html' ? t('HTML 实时预览 · 未生成') : '01-shot.mp4') : '') : '';
  const showCap = mode !== 'shot' && segs.length > 0;
  return <section className="editor" aria-label={t('镜头编辑')}>
    <div className="ehead">
      <span className="saved">{scope === 'github' ? t('工作外') : t('工作中')}{t('· 本机工作区')}</span>
      <span className="title">{title}</span>
      <div className="menuwrap" ref={menuRef}>
        <button className="export" aria-expanded={menu} onClick={() => setMenu(m => !m)}>{t('导出')}</button>
        {menu && <div className="menu" role="menu" onClick={e => { if (!e.target.closest('a')) setMenu(false); }}>
          <button role="menuitem" disabled={!canCompose || busy || readOnly || legacy} onClick={onCompose}>{t('生成 MP4')}<small>{t('本机 HyperFrames')}</small></button>
          {mode === 'promo' && promoMedia.url
            ? <a role="menuitem" href={promoMedia.url} download="product-promo.mp4" onClick={() => setTimeout(() => setMenu(false), 0)}>{t('下载 MP4')}<small>{t('与预览同一份')}</small></a>
            : <button role="menuitem" disabled>{t('下载 MP4')}<small>{t('先选择一个成片')}</small></button>}
          <button role="menuitem" disabled={!job || busy || readOnly} onClick={() => onReveal('job')}>{t('打开镜头目录')}</button>
          <button role="menuitem" disabled={mode !== 'promo' || busy || readOnly} onClick={() => onReveal('promo')}>{t('打开短片工程')}<small>index.html</small></button>
        </div>}
      </div>
    </div>
    <div className="mid">
      {clips}
      <div className="preview">
        <div className="pbar">{t('预览')}<small>{stateLine}</small></div>
        <div className="stagewrap">
          <div className="screen" style={{aspectRatio: frameSize ? `${frameSize.w} / ${frameSize.h}` : '3 / 2'}}>{screen()}</div>
        </div>
        <div className="player">
          <div className="prog" ref={progRef} onClick={progressClick} role="slider" aria-label={t('播放进度')} aria-valuemin={0} aria-valuemax={total}>
            <i ref={fillRef}/><b ref={knobRef}/></div>
          <div className="pctl">
            <span ref={timeRef}>{fmt(0)} / {fmt(total)}</span>
            <button className="play" disabled={!total} onClick={togglePlay} aria-label={playing ? t('暂停') : t('播放')}>{playing ? '❚❚' : '▶'}</button>
            <span>{t(notice)}</span>
          </div>
        </div>
      </div>
      {inspector()}
    </div>
    <div className="tl">
      <div className="ttool">
        <button className="ib" aria-pressed="true" title={t('选择')}>⬉</button>
        <button className="ib" disabled title={t('分割（规划中）')}>✂</button>
        <button className="ib" disabled={!total} onClick={() => seek(0)} title={t('跳到开头')}>⇤</button>
        <button className="ib" disabled={!total} onClick={() => seek(totalRef.current)} title={t('跳到结尾')}>⇥</button>
        <span className="sp"/>
        <small>{t('中段按镜头实际时长排列 · 片头/片尾/字幕可编辑')}</small>
        <span className="sp"/>
        <button className="ib" onClick={() => setZoom(z => Math.max(1, z - 0.25))} aria-label={t('缩小')}>－</button>
        <input className="zoom" type="range" min="1" max="3" step="0.1" value={zoom} aria-label={t('时间轴缩放')}
          onChange={e => setZoom(Number(e.target.value))}/>
        <button className="ib" onClick={() => setZoom(z => Math.min(3, z + 0.25))} aria-label={t('放大')}>＋</button>
      </div>
      <div className="tbody">
        <div className="heads">
          <div className="trk-h">{t('▣ 视频')}</div>
          <div className="trk-h cap">{t('T 字幕')}</div>
          <div className="trk-h aud">{t('♫ 音轨')}</div>
        </div>
        <div className="lanes" style={{width: zoom * 100 + '%'}} onPointerDown={scrub}>
          <div className="ruler">{Array.from({length: Math.min(200, Math.ceil(total) + 1)}, (_, i) => i).map(i =>
            <span key={i} style={{left: pct(i)}}>{fmt(i).slice(0, 5)}</span>)}</div>
          <div className="lane">{segs.map(s => <button key={s.k} className={'blk ' + (s.k === 'shot' ? 'shot' : 'title') + (block === s.k ? ' sel' : '')}
            style={{left: pct(s.start), width: pct(s.dur)}} onClick={() => setBlock(s.k)}>{t(NAMES[s.k])}</button>)}
            {!segs.length && <span className="noaud">{t('镜头渲染完成后显示')}</span>}</div>
          <div className="lane cap">{showCap ? <button className={'blk capb' + (block === 'cap' ? ' sel' : '')}
            style={{left: pct(INTRO), width: pct(shotDur)}} onClick={() => setBlock('cap')}>{draft.sub || t('＋ 添加字幕')}</button> : null}</div>
          <div className="lane aud">{probeOk && probeOk.audio && segs.length
            ? <button className={'blk audb' + (block === 'aud' ? ' sel' : '')} style={{left: pct(mode === 'shot' ? 0 : INTRO), width: pct(shotDur)}}
              onClick={() => setBlock('aud')}><i/></button>
            : <span className="noaud">{segs.length ? t('镜头无音轨 · 成片仅视频轨') : ''}</span>}</div>
          <div className="playhead" ref={headRef}/>
        </div>
      </div>
    </div>
    {/* Hidden metadata source for the shot, used only when the probe fails. */}
    {probe?.error && shot.url && <video hidden preload="metadata" src={shot.url}
      onLoadedMetadata={e => setShotMeta({key: job?.id, duration: e.currentTarget.duration, width: e.currentTarget.videoWidth, height: e.currentTarget.videoHeight})}/>}
  </section>;
}
