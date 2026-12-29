'use strict';

const byId = id => document.getElementById(id);
const text = (id, value) => {
  const el = byId(id);
  if (el) el.textContent = value;
};
const formatINR = value => `₹${Number(value).toLocaleString('en-IN')}`;

let state = {
  maintenanceMode: false,
  catalogMode: 'live',
  products: [],
};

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

function showFeedback(kind, title, message, detailObj) {
  const box = byId('checkout-feedback');
  box.hidden = false;
  box.className = `checkout-feedback ${kind}`;
  text('feedback-title', title);
  text('feedback-message', message);
  const pre = byId('feedback-detail');
  if (detailObj) {
    pre.hidden = false;
    pre.textContent = JSON.stringify(detailObj, null, 2);
  } else {
    pre.hidden = true;
    pre.textContent = '';
  }
  box.scrollIntoView({behavior: 'smooth', block: 'nearest'});
}

function showInlineError(title, message, detailObj) {
  const box = byId('inline-error-result');
  box.hidden = false;
  text('inline-error-title', title);
  text('inline-error-message', message);
  const pre = byId('inline-error-detail');
  if (detailObj) {
    pre.hidden = false;
    pre.textContent = JSON.stringify(detailObj, null, 2);
  } else {
    pre.hidden = true;
    pre.textContent = '';
  }
}

async function performCheckout(productId, quantity, button, opts = {}) {
  const originalLabel = button ? button.textContent : '';
  if (button) {
    button.disabled = true;
    button.textContent = 'Processing…';
  }
  try {
    const resp = await fetch('/api/checkout', {
      method: 'POST',
      cache: 'no-store',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({product_id: productId, quantity}),
    });
    const data = await resp.json();
    if (resp.ok) {
      const discountNote = data.discount_percentage > 0
        ? ` (${data.discount_percentage}% off, saved ${formatINR(data.discount_amount_inr)})`
        : '';
      showFeedback(
        'ok',
        `Order confirmed · ${data.order_id}`,
        `${data.quantity}× ${data.product_name} — Paid ${formatINR(data.total_inr)}${discountNote} via ${data.payment_label}.`,
        {
          simulated: data.simulated,
          order_id: data.order_id,
          subtotal_inr: data.subtotal_inr,
          discount_percentage: data.discount_percentage,
          total_inr: data.total_inr,
          payment_provider: data.payment_provider,
          environment: data.environment,
        },
      );
    } else {
      const detailPayload = data.error_mode === 'detailed' || data.error_mode === 'controlled' ? data : null;
      const title = `Checkout blocked (HTTP ${resp.status} · ${data.code || 'ERROR'})`;
      const msg = data.error || 'Checkout could not be completed.';
      if (opts.inline) {
        showInlineError(title, msg, detailPayload);
      } else {
        showFeedback('err', title, msg, detailPayload);
      }
    }
  } catch (err) {
    const msg = 'Could not reach /api/checkout. Check the server or port-forward.';
    if (opts.inline) {
      showInlineError('Network error', msg, null);
    } else {
      showFeedback('err', 'Network error', msg, null);
    }
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = originalLabel;
    }
  }
}

function renderProducts(products, discountPct, maintenanceMode) {
  const grid = byId('product-grid');
  grid.replaceChildren();
  products.forEach(item => {
    const card = document.createElement('article');
    card.className = 'product-card';

    const media = document.createElement('div');
    media.className = 'product-media';
    const img = document.createElement('img');
    img.src = item.image;
    img.alt = item.name;
    img.loading = 'lazy';
    const badge = document.createElement('span');
    badge.className = `product-badge badge-${item.badge.toLowerCase().replace(/\s+/g, '-')}`;
    badge.textContent = item.badge;
    media.append(img, badge);

    const body = document.createElement('div');
    body.className = 'product-body';

    const cat = document.createElement('span');
    cat.className = 'product-cat';
    cat.textContent = item.category;

    const title = document.createElement('h3');
    title.textContent = item.name;

    const desc = document.createElement('p');
    desc.className = 'product-desc';
    desc.textContent = item.description;

    const priceRow = document.createElement('div');
    priceRow.className = 'price-row';
    const finalEl = document.createElement('strong');
    finalEl.className = 'price-final';
    finalEl.textContent = formatINR(item.final_price_inr);
    priceRow.append(finalEl);
    if (discountPct > 0) {
      const origEl = document.createElement('span');
      origEl.className = 'price-orig';
      origEl.textContent = formatINR(item.original_price_inr);
      const saveEl = document.createElement('span');
      saveEl.className = 'price-save';
      saveEl.textContent = `${discountPct}% off`;
      priceRow.append(origEl, saveEl);
    }

    const actions = document.createElement('div');
    actions.className = 'product-actions';

    const qty = document.createElement('select');
    qty.setAttribute('aria-label', `Quantity for ${item.name}`);
    [1, 2, 3, 4, 5].forEach(n => {
      const opt = document.createElement('option');
      opt.value = String(n);
      opt.textContent = `Qty ${n}`;
      qty.append(opt);
    });

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn-buy';
    btn.textContent = maintenanceMode ? 'Maintenance' : 'Simulate checkout';
    btn.addEventListener('click', () => performCheckout(item.id, Number(qty.value), btn));

    actions.append(qty, btn);
    body.append(cat, title, desc, priceRow, actions);
    card.append(media, body);
    grid.append(card);
  });
}

function renderRecommendations(items, maintenanceMode) {
  const grid = byId('rec-grid');
  grid.replaceChildren();
  items.forEach(item => {
    const chip = document.createElement('div');
    chip.className = 'rec-card';

    const img = document.createElement('img');
    img.src = item.image;
    img.alt = item.name;
    img.loading = 'lazy';

    const info = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = item.name;
    const price = document.createElement('span');
    price.className = 'rec-price';
    price.textContent = `${formatINR(item.final_price_inr)}${item.discount_percentage > 0 ? ` (${item.discount_percentage}% off)` : ''}`;
    info.append(title, price);

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn-secondary btn-sm';
    btn.textContent = maintenanceMode ? 'Paused' : 'Quick buy';
    btn.addEventListener('click', () => performCheckout(item.id, 1, btn));

    chip.append(img, info, btn);
    grid.append(chip);
  });
}

function renderLogs(entries) {
  const feed = byId('log-feed');
  feed.replaceChildren();
  entries.forEach(entry => {
    const line = document.createElement('div');
    line.className = `log-line level-${entry.level.toLowerCase()}`;
    const lvl = document.createElement('span');
    lvl.className = 'log-lvl';
    lvl.textContent = `[${entry.level}]`;
    const msg = document.createElement('span');
    msg.textContent = entry.message;
    line.append(lvl, msg);
    feed.append(line);
  });
}

async function refresh() {
  const btn = byId('refresh');
  btn.disabled = true;
  btn.textContent = '↻ Refreshing…';
  text('connection', 'Refreshing…');
  try {
    const [configResp, catalogResp, readyResp, healthResp] = await Promise.all([
      fetch('/api/config', {cache: 'no-store'}),
      fetch('/api/catalog', {cache: 'no-store'}),
      fetch('/ready', {cache: 'no-store'}),
      fetch('/health', {cache: 'no-store'}),
    ]);
    if (!configResp.ok || !catalogResp.ok || ![200, 503].includes(readyResp.status) || !healthResp.ok) {
      throw new Error('Unexpected server response');
    }
    const cfgPayload = await configResp.json();
    const catPayload = await catalogResp.json();
    const readyPayload = await readyResp.json();
    const healthPayload = await healthResp.json();

    const {config: c, secrets: s, pod, namespace, image, error_mode: errMode, payment_label: payLabel, catalog_label: catLabel, logs} = cfgPayload;
    state.maintenanceMode = catPayload.maintenance_mode;
    state.catalogMode = catPayload.catalog_mode;
    state.products = catPayload.products;

    document.body.dataset.env = c.APP_ENV;
    text('brand-name', c.APP_NAME);
    text('env-badge', c.APP_ENV.toUpperCase());
    text('side-env', `${c.APP_ENV} · ${pod}`);
    text('env', c.APP_ENV.toUpperCase());
    text('namespace', `Namespace: ${namespace}`);
    text('version', c.APP_VERSION);
    text('pod', pod);
    text('image', image);
    text('db-host', c.DB_HOST);
    text('error-mode-val', errMode);

    const pct = catPayload.discount_percentage;
    text('discount-badge', pct > 0 ? `${pct}% OFF` : 'NO DISCOUNT');
    text('metric-discount', `${pct}%`);
    text('metric-error-mode', `Errors: ${errMode}`);
    text('payment-pill', `Payment: ${payLabel}`);
    text('catalog-pill', `Catalog: ${catPayload.catalog_mode}`);
    text('metric-payment', c.PAYMENT_PROVIDER);
    text('metric-rec', `Recommendations: ${catPayload.feature_recommendation ? 'ON' : 'OFF'}`);
    text('ready', readyPayload.ready ? 'Ready' : 'Not ready');
    text('health-summary', `Liveness /health: ${healthPayload.status === 'ok' ? 'OK' : 'Error'}`);
    text('log-level-tag', `LOG_LEVEL: ${c.LOG_LEVEL}`);
    text('catalog-count', `${catPayload.products.length} items · ${catPayload.catalog_mode}`);
    text('catalog-note', `${catLabel}. Prices calculated server-side from DISCOUNT_PERCENTAGE=${pct}%.`);
    text('connection', 'Connected');
    text('timestamp', `Updated ${new Date().toLocaleTimeString()}`);

    const bannerCopy = {
      dev: `DEV (${c.APP_NAME}) — Experimental storefront with ${pct}% discount, beta products, mock payment, and verbose debug logs.`,
      test: `TEST (${c.APP_NAME}) — QA staging catalog with ${pct}% discount, sandbox payment gateway, and controlled error responses.`,
      prod: `PRODUCTION (${c.APP_NAME}) — Approved customer catalog with ${pct}% discount, live-mode simulation, and debug disabled.`,
    };
    text('hero-eyebrow', `${c.APP_ENV.toUpperCase()} ENVIRONMENT · ${image}`);
    text('hero-subtitle', bannerCopy[c.APP_ENV] || `Configured externally via ConfigMap (${catLabel}).`);

    byId('maintenance-banner').hidden = !catPayload.maintenance_mode;
    byId('catalog-section').classList.toggle('dimmed', catPayload.maintenance_mode);
    text('maintenance-meta', `Environment: ${c.APP_ENV} · Pod: ${pod}`);

    byId('recommendations').hidden = !catPayload.feature_recommendation;
    byId('rec-disabled-note').hidden = catPayload.feature_recommendation;
    byId('nav-recommendations').hidden = !catPayload.feature_recommendation;

    renderProducts(catPayload.products, pct, catPayload.maintenance_mode);
    if (catPayload.feature_recommendation) {
      renderRecommendations(catPayload.recommendations, catPayload.maintenance_mode);
    }
    renderLogs(logs);

    byId('config-rows').replaceChildren();
    Object.entries(c).forEach(([k, v]) => row(byId('config-rows'), 'tr', [['td', k], ['td', v]]));

    byId('secret-rows').replaceChildren();
    const secretLabels = {
      DB_PASSWORD: 'DB_PASSWORD (Database)',
      API_KEY: 'API_KEY (Payment Gateway)',
    };
    Object.entries(s).forEach(([k, v]) => {
      row(byId('secret-rows'), 'div', [
        ['code', secretLabels[k] || k],
        ['span', v ? '● Configured' : '○ Missing', v ? 'configured' : 'missing'],
      ]).classList.add('secret');
    });

    document.querySelectorAll('[data-env]').forEach(a => {
      if (a.tagName !== 'A') return;
      const active = a.dataset.env === c.APP_ENV;
      a.classList.toggle('active', active);
      if (active) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    document.querySelectorAll('[data-target-env]').forEach(tr => {
      tr.classList.toggle('active-row', tr.dataset.targetEnv === c.APP_ENV);
    });

    byId('status-dot').classList.toggle('bad', !readyPayload.ready);
    byId('side-dot').classList.toggle('bad', !readyPayload.ready);
    byId('error').hidden = true;
  } catch (e) {
    text('connection', 'Disconnected');
    text('ready', 'Unknown');
    text('health-summary', 'Liveness /health: Unreachable');
    byId('status-dot').classList.add('bad');
    byId('side-dot').classList.add('bad');
    byId('error').hidden = false;
    text('error', 'Unable to refresh. Previously displayed values may be stale. Check the server or port-forward.');
  } finally {
    btn.disabled = false;
    btn.textContent = '↻ Refresh';
  }
}

byId('refresh').addEventListener('click', refresh);
byId('feedback-close').addEventListener('click', () => { byId('checkout-feedback').hidden = true; });
byId('test-maintenance-checkout').addEventListener('click', e => {
  const firstId = state.products[0] ? state.products[0].id : 'headphones';
  performCheckout(firstId, 1, e.currentTarget);
});
byId('test-bad-qty').addEventListener('click', e => {
  const firstId = state.products[0] ? state.products[0].id : 'headphones';
  performCheckout(firstId, 99, e.currentTarget, {inline: true});
});

refresh();
