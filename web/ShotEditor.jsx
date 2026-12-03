import {t} from './i18n';
import React, {useRef, useState} from 'react';
import sizes from './sizes.json';

export const emptyShot = {prompt: '', seed: '12345', size: '672x448'};

export default function ShotEditor({shot, update, save, busy, path, notice, readOnly}) {
  const [slot, setSlot] = useState('first');
  const picker = useRef(null);
  const frame = shot[slot];

  function readFrame(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    if (file.type !== 'image/png' || file.size > 8388608) {
      notice("请选择不超过 8 MiB 的 PNG。");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => update({[slot]: {name: file.name, url: reader.result}});
    reader.onerror = () => notice("读取图片失败，请重新选择。");
    reader.readAsDataURL(file);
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
          : <span>＋ {slot === 'first' ? t('首帧') : t('尾帧')}<br/>{t('PNG · 最大 8 MiB')}</span>}
      </div>
      <div className="framebtns">
        <button disabled={readOnly} onClick={() => picker.current.click()}>{t('选择图片')}</button>
        {frame && <button onClick={() => update({[slot]: null})}>{t('移除')}</button>}
        <input ref={picker} id="file" type="file" accept="image/png" hidden onChange={readFrame}/>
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
    <button className="primary" disabled={busy || readOnly} onClick={save}>{t('保存到工作区')}</button>
    <small id="path">{path}</small>
    <div className="sub">{t('工作外：保存后可「提交到 Drive」交给 Colab 渲染。')}</div>
  </aside>;
}
