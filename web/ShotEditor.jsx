import {t} from './i18n';
import React, {useRef, useState} from 'react';
import {acceptFrames, formats, readReferenceFrame} from './referenceFrame';
import sizes from './sizes.json';

export const emptyShot = {prompt: '', seed: '12345', size: '672x448'};

export default function ShotEditor({shot, update, save, busy, path, notice, readOnly}) {
  const [slot, setSlot] = useState('first');
  const picker = useRef(null);
  const frame = shot[slot];

  const selections = useRef({first: 0, last: 0});
  const [loading, setLoading] = useState({});

  async function readFrame(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    const version = ++selections.current[slot];
    setLoading(old => ({...old, [slot]: true}));
    try {
      const {frame, resized} = await readReferenceFrame(file);
      if (selections.current[slot] !== version) return;
      update({[slot]: frame});
      notice(resized ? '已缩小图片以符合 8 MiB 限制。' : '');
    } catch (error) {
      if (selections.current[slot] === version) {
        notice(error instanceof Error && error.name === 'Error' ? error.message : '读取图片失败，请重新选择。');
      }
    } finally {
      if (selections.current[slot] === version) setLoading(old => ({...old, [slot]: false}));
    }
  }
  return <aside className="inspector" aria-label={t('新建镜头')}>
    <h3>{t('新建镜头')}</h3>
    <div className="sub">{t('MiniMax H3 图生视频 · ComfyUI')}</div>
    <div className="f"><label>{t('参考帧')}</label>
      <div className="frames">
        {['first', 'last'].map(key => <button key={key} aria-pressed={slot === key} className="frame"
          onClick={() => setSlot(key)}>{key === 'first' ? t('首帧') : t('尾帧')}<small>{shot[key]?.name || (key === 'first' ? t('未选择') : t('可选'))}</small></button>)}
      </div>
      <div className="framepreview">
        {frame ? <img src={frame.url} alt={t('当前参考帧预览')}/>
          : <span>＋ {slot === 'first' ? t('首帧') : t('尾帧')}<br/>{formats} · 8 MiB</span>}
      </div>
      <div className="framebtns">
        <button disabled={readOnly} onClick={() => picker.current.click()}>{t('选择图片')}</button>
        {frame && <button disabled={loading[slot]} onClick={() => update({[slot]: null})}>{t('移除')}</button>}
        <input ref={picker} id="file" type="file" accept={acceptFrames} hidden onChange={readFrame}/>
      </div>
    </div>
    <div className="f"><label htmlFor="prompt">{t('运动提示词')}</label>
      <textarea id="prompt" rows="4" maxLength="3000" value={shot.prompt}
        onChange={e => update({prompt: e.target.value})} placeholder={t('描述主体如何移动、镜头是否固定，以及最后停在哪里。')}/>
    </div>
    <div className="f"><label>{t('成品分辨率')}<select value={shot.size} onChange={e => update({size: e.target.value})}>
        {Object.entries(sizes).map(([value, label]) => <option key={value} value={value}>{t(label)}</option>)}
      </select></label>
    </div>
    <div className="f"><label>{t('随机种子')}<input type="number" min="0" max="4294967295" step="1" value={shot.seed}
        onChange={e => update({seed: e.target.value})}/></label>
    </div>
    <div className="kv"><span>{t('时长 · 帧率 · 步数')}</span><b>4.46 s · 24 fps · 20</b></div>
    <button className="primary" disabled={busy || readOnly || loading.first || loading.last} onClick={save}>{t('保存到工作区')}</button>
    <small id="path">{path}</small>
    <div className="sub">{t('工作外：保存后可「提交到 Drive」交给 Colab 渲染。')}</div>
  </aside>;
}
