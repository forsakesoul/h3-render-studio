const storedKey = 'h3-pair';
const fragment = new URLSearchParams(location.hash.slice(1));
if (fragment.has('pair')) {
  sessionStorage.setItem(storedKey, fragment.get('pair'));
  history.replaceState(null, '', location.pathname + location.search);
}

export const UNREACHABLE = '本机连接器不可达。请确认已启动，并允许浏览器访问本地网络。';
// The request reached the connector but the reply was cut off or malformed; the outcome is unknown.
export const BAD_RESPONSE = '本机连接器返回的数据不完整，结果未知。';
const BINARY = ['promo', 'media'];

export function paired() {
  return Boolean(sessionStorage.getItem(storedKey));
}

export function disconnect() {
  sessionStorage.removeItem(storedKey);
}

export async function request(scope, action, fields = {}, signal) {
  const key = sessionStorage.getItem(storedKey);
  if (!key) throw Error('请先通过本机连接器打开工作台。');
  let response;
  try {
    response = await fetch('http://127.0.0.1:18766/api', {
      method: 'POST', signal,
      headers: {'Content-Type': 'application/json', Authorization: 'Bearer ' + key},
      body: JSON.stringify({scope, action, ...fields})
    });
  } catch {
    throw Error(UNREACHABLE);
  }
  if (BINARY.includes(action) && response.ok) return response.blob();
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error(response.ok ? BAD_RESPONSE : '请求失败');
  }
  if (!response.ok) throw Error(data.error || '请求失败');
  // ponytail: 旧连接器不返回 promos；这里补齐，让版本横幅接管而不是整页崩溃。
  if (action === 'list') return {...data, jobs: (data.jobs || []).map(job => ({...job, promos: job.promos || []}))};
  return data;
}

export async function pairLaunch(nonce, signal) {
  const reply = await fetch('http://127.0.0.1:18766/pair', {
    method: 'POST', headers: {'X-H3-Launch': nonce}, signal, redirect: 'error'
  });
  if (signal?.aborted) return;
  if (!reply.ok) throw Error('连接器尚未配对');
  const {pair} = await reply.json();
  // A cancelled attempt must not leave a pair behind for the next page load.
  if (signal?.aborted) return;
  if (!pair) throw Error(BAD_RESPONSE);
  sessionStorage.setItem(storedKey, pair);
}
