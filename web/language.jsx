import React from 'react';
import {chooseLanguage, language} from './i18n';

export function LanguagePicker() {
  return <label className="language-picker">English / 简体中文
    <select aria-label="Language / 语言" value={language} onChange={e => chooseLanguage(e.target.value)}>
      <option value="en" lang="en">English</option>
      <option value="zh-CN" lang="zh-CN">简体中文</option>
    </select>
  </label>;
}
