(function () {
  'use strict';
  const el = document.getElementById('boot');
  window.BOOT = el ? JSON.parse(el.textContent) : null;

  // falling snow over hero sections (CSS animation only)
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.querySelectorAll('.snow').forEach(snow => {
    const party = snow.classList.contains('confetti');
    for (let i = 0; !calm && i < 40; i++) {
      const f = document.createElement('i'), size = (party ? 5 : 2) + Math.random() * 4;
      f.style.cssText = `left:${Math.random() * 100}%;width:${size}px;height:${size}px;animation-duration:${(party ? 4 : 9) + Math.random() * 10}s;animation-delay:${-Math.random() * 20}s;opacity:${0.35 + Math.random() * 0.6}`;
      if (party) f.style.background = ['#b42335', '#d8b66b', '#174d3a', '#5ab8ff'][i % 4];
      snow.appendChild(f);
    }
  });

  const report = document.getElementById('report-form');
  if (report) {
    const q = new URLSearchParams(location.search).get('id');
    if (q) report.greeting.value = location.origin + '/g/' + q;
    report.addEventListener('submit', async e => {
      e.preventDefault();
      const out = document.getElementById('report-status');
      out.textContent = 'Sending…';
      try {
        const r = await fetch('/api/reports', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ greeting: report.greeting.value, reason: report.reason.value }) });
        const j = await r.json();
        out.textContent = r.ok ? 'Thank you. We will review this greeting.' : j.error;
        if (r.ok) report.reset();
      } catch (err) { out.textContent = 'Could not send. Check your connection and try again.'; }
    });
  }

  window.copyText = async function (value, button) {
    let ok = true;
    try { await navigator.clipboard.writeText(value); }
    catch (e) {
      const t = document.createElement('textarea'); t.value = value; document.body.appendChild(t); t.select();
      ok = document.execCommand('copy'); t.remove();
    }
    const old = button.textContent; button.textContent = ok ? 'Copied ✓' : 'Press and hold the link to copy';
    setTimeout(() => { button.textContent = old; }, 2000);
  };
})();
