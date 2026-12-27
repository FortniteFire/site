/* Counts visits with GoatCounter, without cookies. Pages count when opened; card pop-ups and black label lookups count as events. */
(() => {
  let last;
  const send = o => { try { goatcounter.count(o) } catch (e) {} };
  const event = n => send({ path: n.slice(0, 120), title: n.slice(0, 120), event: true });
  window.hit = () => {
    const p = location.pathname.replace(/\/index\.html$/, '/');
    if (p == last) return;
    if (last == null) { send({ path: p }); send({ path: 'visitor', title: 'One per person and visit', event: true }) }
    else send({ path: p, referrer: '' });
    last = p;
  };
  // the page may have drawn itself before this file arrived: count that first page now
  const st = document.getElementById('status');
  if (st && st.hidden) hit();
  const g = document.getElementById('gd');
  if (g) new MutationObserver(() => {
    const h = g.open && g.querySelector('#gdh');
    if (h) event('card: ' + h.textContent.trim());
  }).observe(g, { attributes: true, attributeFilter: ['open'] });
  const c = document.getElementById('card'); let shown;
  if (c) new MutationObserver(() => {
    const h = c.querySelector('h2'), n = h && h.textContent.trim();
    if (!n || n == shown) return;
    if (shown) event('lookup: ' + n);
    shown = n;
  }).observe(c, { childList: true, subtree: true });
})();
