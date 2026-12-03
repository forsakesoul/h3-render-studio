import english from './en.json';

const key = 'h3-language';
function readLanguage() {
  let preferred = navigator.language;
  try { preferred = localStorage.getItem(key) || preferred; } catch {}
  return /^zh(?:-|$)/i.test(preferred) ? 'zh-CN' : 'en';
}
export let language = readLanguage();
document.documentElement.lang = language;
const listeners = new Set();

function applyLanguage(next) {
  if (next === language) return;
  language = next;
  document.documentElement.lang = next;
  for (const notify of listeners) notify();
}
export function subscribeLanguage(notify) {
  listeners.add(notify);
  return () => listeners.delete(notify);
}
export function chooseLanguage(next) {
  try { localStorage.setItem(key, next); } catch {}
  applyLanguage(next);
}
window.addEventListener('storage', event => {
  if (event.key === key || event.key === null) applyLanguage(readLanguage());
});

// Call only for product copy. Prompts, titles and filenames belong to the user.
export function t(text) {
  if (language === 'en' && /^Google API 返回 HTTP \d{3}$/.test(text)) return 'Google API returned HTTP ' + text.slice(-3);
  return language === 'en' && Object.hasOwn(english, text) ? english[text] : text;
}
