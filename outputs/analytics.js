(() => {
  const script = document.currentScript;
  const app = script?.dataset.app;
  const bridgeUrl = script?.dataset.bridgeUrl;
  if (!app || !bridgeUrl || location.origin !== 'https://boredpolymath.github.io') return;
  const bridge = new URL(bridgeUrl);
  if (bridge.protocol !== 'https:' || bridge.origin === location.origin) return;

  const key = `boredpolymath.analytics:${app}:v1`;
  const canMeasure = () => navigator.globalPrivacyControl !== true;
  function readPreference() {
    try { return localStorage.getItem(key) === 'allowed'; } catch { return false; }
  }
  let allowed = readPreference();
  let frame;
  let started = false;

  const details = document.createElement('details');
  details.className = 'bp-analytics';
  const summary = document.createElement('summary');
  summary.textContent = 'Analytics preferences';
  const panel = document.createElement('div');
  const explanation = document.createElement('p');
  explanation.textContent = 'Optional Google Analytics counts opens of this app and receives basic connection and browser details. It may use analytics cookies that expire when the browser session ends. Your workspace, searches, and in-app activity stay out of analytics.';
  const toggle = document.createElement('button');
  toggle.type = 'button';
  const status = document.createElement('p');
  status.setAttribute('role', 'status');
  panel.append(explanation, toggle, status);
  details.append(summary, panel);
  document.body.append(details);

  function refresh() {
    const enabled = allowed && canMeasure();
    toggle.textContent = enabled ? 'Turn off analytics' : 'Allow analytics';
    toggle.disabled = !canMeasure();
    status.textContent = canMeasure() ? (enabled ? 'Analytics allowed' : 'Analytics off') : 'Analytics off due to your browser privacy preference';
    if (!enabled) {
      frame?.remove();
      return;
    }
    if (started || !navigator.onLine) return;
    started = true;
    frame = document.createElement('iframe');
    frame.hidden = true;
    frame.title = 'Isolated usage measurement';
    frame.setAttribute('sandbox', 'allow-scripts allow-same-origin');
    frame.referrerPolicy = 'no-referrer';
    const sessionFrame = frame;
    sessionFrame.addEventListener('load', () => {
      if (sessionFrame.isConnected && allowed && canMeasure()) sessionFrame.contentWindow?.postMessage({type: 'boredpolymath:app-open', app}, bridge.origin);
    }, {once: true});
    frame.src = bridge.href;
    document.body.append(frame);
  }

  toggle.addEventListener('click', () => {
    allowed = !allowed;
    try { localStorage.setItem(key, allowed ? 'allowed' : 'denied'); } catch {}
    refresh();
  });
  window.addEventListener('online', refresh);
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) {
      allowed = readPreference();
      refresh();
    }
  });
  refresh();
})();
