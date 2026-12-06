'use strict';
const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
function row(parent, tag, values) {
  const node = document.createElement(tag);
  values.forEach(([type, value, cls]) => {
    const child = document.createElement(type); child.textContent = value;
    if (cls) child.className = cls; node.append(child);
  }); parent.append(node); return node;
}
async function refresh() {
  byId('refresh').disabled = true;
  try {
    const [response, readiness] = await Promise.all([
      fetch('/api/config', {cache:'no-store'}), fetch('/ready', {cache:'no-store'})
    ]);
    if (!response.ok || ![200,503].includes(readiness.status)) throw new Error('Unexpected server response');
    const {config:c, secrets:s, pod, namespace, image} = await response.json();
    const {ready} = await readiness.json();
    text('env',c.APP_ENV.toUpperCase()); text('namespace',`Namespace: ${namespace}`);
    text('version',c.APP_VERSION); text('log',c.LOG_LEVEL); text('ready',ready?'Ready':'Not ready');
    text('pod',pod); text('image',image); text('connection','Connected');
    text('timestamp',`Updated ${new Date().toLocaleTimeString()}`);
    byId('status-dot').classList.remove('bad'); byId('error').hidden=true;
    byId('config-rows').replaceChildren(); byId('secret-rows').replaceChildren();
    Object.entries(c).forEach(([k,v])=>row(byId('config-rows'),'tr',[['td',k],['td',v]]));
    Object.entries(s).forEach(([k,v])=>row(byId('secret-rows'),'div',[['code',k],['span',v?'● Configured':'○ Missing',v?'configured':'missing']]).classList.add('secret'));
    byId('feature').hidden=c.FEATURE_FLAG!=='true'; byId('debug').hidden=c.DEBUG_MODE!=='true';
    document.querySelectorAll('[data-env]').forEach(a=>{const active=a.dataset.env===c.APP_ENV;a.classList.toggle('active',active);if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  } catch(e) {
    text('connection','Disconnected'); text('ready','Unknown'); byId('status-dot').classList.add('bad');
    byId('error').hidden=false; text('error','Unable to refresh. Previously displayed values may be stale. Check the server or port-forward.');
  } finally {byId('refresh').disabled=false;}
}
byId('refresh').addEventListener('click',refresh); refresh();
