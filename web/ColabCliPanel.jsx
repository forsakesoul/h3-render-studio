import React, {useEffect, useState} from 'react';
import {request} from './connector';
import {t} from './i18n';

const RUN_STATES = new Map([
  ['idle', '空闲'],
  ['starting', '启动中'],
  ['running', '运行中'],
  ['stopping', '停止中'],
  ['done', '已完成'],
  ['failed', '执行失败'],
]);

export default function ColabCliPanel({scope, kind, text, code, notebook}) {
  const [status, setStatus] = useState(null);
  const [gpu, setGpu] = useState('T4');
  const [highMem, setHighMem] = useState(kind === 'explainer');
  const [autoStop, setAutoStop] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);

  const run = status?.runs?.[kind] || null;
  const active = run && (run.state === 'starting' || run.state === 'running' || run.state === 'stopping');

  async function poll(remote = false) {
    try {
      const next = await request(scope, 'colab_status', {remote});
      setStatus(next);
      setError(next.error || '');
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    poll(true);
  }, [scope, kind]);

  useEffect(() => {
    if (!active) return undefined;
    const id = setInterval(() => poll(false), 2500);
    return () => clearInterval(id);
  }, [active, scope, kind]);

  async function start() {
    setBusy(true);
    setError('');
    try {
      const payload = kind === 'h3'
        ? {kind, gpu, high_mem: highMem, auto_stop: autoStop}
        : {kind, high_mem: highMem, auto_stop: autoStop};
      const next = await request(scope, 'colab_start', payload);
      setStatus(next);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function stop() {
    setBusy(true);
    setError('');
    try {
      const next = await request(scope, 'colab_stop', {kind});
      setStatus(next);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function openBrowser() {
    setBusy(true);
    setError('');
    try {
      const res = await request(scope, 'colab_url', {kind});
      if (res.url) window.open(res.url, '_blank', 'noopener,noreferrer');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
    } catch {}
  }

  return <div className="colab-cli">
    <p className="colab-lead">{t('已检测到 google-colab-cli：可直接一键拉起无头 Colab 消费队列，权重与依赖全程留在云端，完成后自动释放运行时。')}</p>
    <div className="colab-controls">
      {kind === 'h3' && <label>
        <span>GPU</span>
        <select value={gpu} disabled={busy || active} onChange={e => setGpu(e.target.value)}>
          {['T4', 'L4', 'A100', 'H100'].map(g => <option key={g} value={g}>{g}</option>)}
        </select>
      </label>}
      <label className="colab-check">
        <input type="checkbox" checked={highMem} disabled={busy || active} onChange={e => setHighMem(e.target.checked)}/>
        <span>{kind === 'explainer' ? t('CPU 高内存（推荐）') : t('高内存形状')}</span>
      </label>
      <label className="colab-check">
        <input type="checkbox" checked={autoStop} disabled={busy || active} onChange={e => setAutoStop(e.target.checked)}/>
        <span>{t('队列完成后自动释放运行时')}</span>
      </label>
    </div>
    <div className="colab-acts">
      <button className="primary" disabled={busy || active} onClick={start}>{active ? t('运行中…') : t('一键启动 Colab')}</button>
      <button disabled={busy} onClick={stop}>{t('停止并释放')}</button>
      <button disabled={busy} onClick={openBrowser}>{t('浏览器打开会话 ↗')}</button>
      <button disabled={busy} onClick={() => poll(true)}>{t('刷新状态')}</button>
    </div>
    {run && <div className="colab-meta">
      <b>{t(RUN_STATES.get(run.state) || run.state)}</b>
      <span>{run.hardware}</span>
      {run.error && <span className="colab-err">{run.error}</span>}
    </div>}
    {error && <p className="colab-err">{error}</p>}
    {run?.lines?.length > 0 && <pre className="colab-log">{run.lines.slice(-40).join('\n')}</pre>}
    {status?.usage && <details className="colab-fold">
      <summary>{t('Colab 余额与活动会话')}</summary>
      <pre className="colab-log">{[status.usage, status.sessions].filter(Boolean).join('\n\n')}</pre>
    </details>}
    <details className="colab-fold">
      <summary>{t('手动复制笔记本单元代码（备用）')}</summary>
      <p>{t(text)}</p>
      <textarea readOnly value={code} aria-label={t('Colab 执行单元')}/>
      <div className="actions">
        {notebook && <a href={notebook} target="_blank" rel="noreferrer">{t('打开笔记本 ↗')}</a>}
        <button onClick={copyCode}>{copied ? t('已复制') : t('复制执行单元')}</button>
      </div>
    </details>
  </div>;
}
