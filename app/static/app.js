'use strict';
const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };

function row(parent, tag, values) {
  const node = document.createElement(tag);
  values.forEach(([type, value, cls]) => {
    const child = document.createElement(type);
    child.textContent = value;
    if (cls) child.className = cls;
    node.append(child);
  });
  parent.append(node);
  return node;
}

async function refresh() {
  const btn = byId('refresh');
  btn.disabled = true;
  btn.textContent = '↻ Refreshing…';
  text('connection', 'Refreshing…');
  try {
    const [configResp, readyResp, healthResp] = await Promise.all([
      fetch('/api/config', {cache: 'no-store'}),
      fetch('/ready', {cache: 'no-store'}),
      fetch('/health', {cache: 'no-store'})
    ]);
    if (!configResp.ok || ![200, 503].includes(readyResp.status) || !healthResp.ok) {
      throw new Error('Unexpected server response');
    }
    const {config: c, secrets: s, pod, namespace, image} = await configResp.json();
    const {ready} = await readyResp.json();
    const health = await healthResp.json();

    text('env', c.APP_ENV.toUpperCase());
    text('namespace', `Namespace: ${namespace}`);
    text('version', c.APP_VERSION);
    text('shared-image', `Reusable image: ${image}`);
    text('hero-image', image);
    text('log', c.LOG_LEVEL);
    text('debug-summary', `Debug: ${c.DEBUG_MODE} · Flag: ${c.FEATURE_FLAG}`);
    text('ready', ready ? 'Ready' : 'Not ready');
    text('health-summary', `Liveness /health: ${health.status === 'ok' ? 'OK' : 'Error'}`);
    text('pod', pod);
    text('image', image);
    text('db-host', c.DB_HOST);
    text('connection', 'Connected');
    text('timestamp', `Updated ${new Date().toLocaleTimeString()}`);

    byId('status-dot').classList.remove('bad');
    byId('error').hidden = true;
    byId('config-rows').replaceChildren();
    byId('secret-rows').replaceChildren();

    Object.entries(c).forEach(([k, v]) => row(byId('config-rows'), 'tr', [['td', k], ['td', v]]));
    Object.entries(s).forEach(([k, v]) => {
      row(byId('secret-rows'), 'div', [
        ['code', k],
        ['span', v ? '● Configured' : '○ Missing', v ? 'configured' : 'missing']
      ]).classList.add('secret');
    });

    byId('feature').hidden = c.FEATURE_FLAG !== 'true';
    byId('debug').hidden = c.DEBUG_MODE !== 'true';

    document.querySelectorAll('[data-env]').forEach(a => {
      const active = a.dataset.env === c.APP_ENV;
      a.classList.toggle('active', active);
      if (active) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    document.querySelectorAll('[data-target-env]').forEach(tr => {
      tr.classList.toggle('active-row', tr.dataset.targetEnv === c.APP_ENV);
    });
  } catch (e) {
    text('connection', 'Disconnected');
    text('ready', 'Unknown');
    text('health-summary', 'Liveness /health: Unreachable');
    byId('status-dot').classList.add('bad');
    byId('error').hidden = false;
    text('error', 'Unable to refresh. Previously displayed values may be stale. Check the server or port-forward.');
  } finally {
    btn.disabled = false;
    btn.textContent = '↻ Refresh';
  }
}

byId('refresh').addEventListener('click', refresh);
refresh();
