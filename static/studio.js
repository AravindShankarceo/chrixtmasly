(function () {
  'use strict';
  const { themes, fonts, suggestions } = window.BOOT;
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const DRAFT = 'christmasly-draft';
  const state = { sender_name: '', recipient_name: '', message: suggestions[0], theme_id: themes[0].id,
    customisation: { font: null, size: 1, color: null, background: null, align: 'center', position: 'middle', decorations: true,
      effects: themes[0].config.effects.slice(), envelope: true, fade: true, music: false, reduced_motion: false } };
  try { // restore the draft (stays on this device only)
    const d = JSON.parse(localStorage.getItem(DRAFT));
    if (d && themes.some(t => t.id === d.theme_id)) { Object.assign(state, d, { customisation: { ...state.customisation, ...d.customisation } }); }
  } catch (e) { /* storage unavailable */ }

  const theme = () => themes.find(t => t.id === state.theme_id);
  const scene = Xmas.Scene($('#canvas'), fonts);
  let pending = 0;
  function render() {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(() => scene.set(theme(), JSON.parse(JSON.stringify(state))));
    try { localStorage.setItem(DRAFT, JSON.stringify(state)); } catch (e) { /* ignore */ }
  }
  function chooseTheme(id) {
    state.theme_id = id;
    Object.assign(state.customisation, { font: null, color: null, background: null, effects: theme().config.effects.slice() });
    syncControls(); render();
  }
  function syncControls() {
    const c = state.customisation, t = theme().config;
    for (const k of ['sender_name', 'recipient_name', 'message']) if ($('#' + k).value !== state[k]) $('#' + k).value = state[k];
    $('#count').textContent = `${state.message.length}/280`;
    $$('[data-theme-id]').forEach(b => b.setAttribute('aria-pressed', b.dataset.themeId === state.theme_id));
    $('#font').value = c.font || t.font;
    $('#size').value = c.size;
    $('#color').value = c.color || t.ink;
    $('#background').value = c.background || t.sky[0];
    for (const k of ['align', 'position']) $$(`[name=${k}]`).forEach(r => { r.checked = r.value === c[k]; });
    for (const k of ['decorations', 'envelope', 'fade', 'music', 'reduced_motion']) $('#' + k).checked = c[k];
    $$('[name=effect]').forEach(x => { x.checked = c.effects.includes(x.value); });
  }

  // text fields
  for (const k of ['sender_name', 'recipient_name', 'message']) $('#' + k).addEventListener('input', e => { state[k] = e.target.value; $('#count').textContent = `${state.message.length}/280`; render(); });
  $$('[data-suggest]').forEach(b => b.addEventListener('click', () => { state.message = suggestions[+b.dataset.suggest]; syncControls(); render(); }));
  $$('[data-theme-id]').forEach(b => b.addEventListener('click', () => chooseTheme(b.dataset.themeId)));
  $('#font').addEventListener('change', e => { state.customisation.font = e.target.value; render(); });
  $('#size').addEventListener('input', e => { state.customisation.size = +e.target.value; render(); });
  $('#color').addEventListener('input', e => { state.customisation.color = e.target.value; render(); });
  $('#background').addEventListener('input', e => { state.customisation.background = e.target.value; render(); });
  $('#reset-colours').addEventListener('click', () => { state.customisation.color = state.customisation.background = null; syncControls(); render(); });
  $$('[name=align],[name=position]').forEach(r => r.addEventListener('change', () => { state.customisation[r.name] = r.value; render(); }));
  for (const k of ['decorations', 'envelope', 'fade', 'reduced_motion']) $('#' + k).addEventListener('change', e => { state.customisation[k] = e.target.checked; render(); });
  $$('[name=effect]').forEach(x => x.addEventListener('change', () => { state.customisation.effects = $$('[name=effect]:checked').map(i => i.value); render(); }));
  $('#music').addEventListener('change', e => { state.customisation.music = e.target.checked; if (!e.target.checked) stopMusic(); render(); });
  const musicBtn = $('#music-test');
  function stopMusic() { Xmas.Music.stop(); musicBtn.textContent = '▶ Listen'; }
  musicBtn.addEventListener('click', () => { if (Xmas.Music.playing) return stopMusic(); if (Xmas.Music.play()) musicBtn.textContent = '❚❚ Pause'; });

  // steps
  let step = 0;
  const panels = $$('.panel'), tabs = $$('.tabs button');
  function go(n) {
    step = Math.max(0, Math.min(panels.length - 1, n));
    panels.forEach((p, i) => { p.hidden = i !== step; });
    tabs.forEach((b, i) => b.setAttribute('aria-selected', i === step));
    $('#back').disabled = step === 0;
    $('#next').hidden = step === panels.length - 1;
  }
  tabs.forEach((b, i) => b.addEventListener('click', () => go(i)));
  $('#back').addEventListener('click', () => go(step - 1));
  $('#next').addEventListener('click', () => go(step + 1));

  // preview modes
  const stage = $('#stage');
  $$('[data-mode]').forEach(b => b.addEventListener('click', () => {
    stage.dataset.mode = b.dataset.mode;
    $$('[data-mode]').forEach(x => x.setAttribute('aria-pressed', x === b));
    scene.resize();
  }));
  const full = on => { stage.classList.toggle('full', on); document.body.classList.toggle('noscroll', on); $('#exit-full').hidden = !on; scene.resize(); };
  $('#full').addEventListener('click', () => full(true));
  $('#exit-full').addEventListener('click', () => full(false));
  document.addEventListener('keydown', e => { if (e.key === 'Escape') full(false); });

  // create
  let busy = false;
  $$('.create').forEach(btn => btn.addEventListener('click', async () => {
    if (busy) return;
    busy = true;
    const err = $('#error'); err.textContent = '';
    $$('.create').forEach(b => { b.disabled = true; b.textContent = 'Creating your greeting…'; });
    try {
      const res = await fetch('/api/greetings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...state, website: $('#website').value }) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || 'The server could not save your greeting.');
      stopMusic(); showShare(data);
    } catch (e) {
      err.textContent = e instanceof TypeError ? 'No connection. Your greeting was not created. Please try again.' : e.message;
      err.scrollIntoView({ block: 'center' });
    } finally {
      busy = false;
      $$('.create').forEach(b => { b.disabled = false; b.textContent = 'Create My Christmas Greeting'; });
    }
  }));

  function showShare(data) {
    const view = $('#share');
    $('#studio').hidden = true; view.hidden = false; window.scrollTo(0, 0);
    const text = 'A little Christmas surprise for you 🎄';
    $('#link').value = data.url;
    $('#open').href = data.url;
    $('#wa').href = 'https://wa.me/?text=' + encodeURIComponent(text + '\n' + data.url);
    $('#tg').href = 'https://t.me/share/url?url=' + encodeURIComponent(data.url) + '&text=' + encodeURIComponent(text);
    $('#copy').onclick = e => copyText(data.url, e.target);
    $('#native').hidden = !navigator.share;
    $('#native').onclick = () => navigator.share({ title: 'Christmasly', text, url: data.url }).catch(() => {});
    $('#qr').src = `/g/${data.id}/qr.png`;
    $('#download').onclick = () => Xmas.exportImage(theme(), state, fonts).then(blob => {
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'christmas-greeting.png'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    });
    ['#wa', '#tg', '#copy', '#native'].forEach(s => $(s).addEventListener('click', () => fetch(`/api/events/${data.id}/share`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }), { once: true }));

    const box = $('#monetised'), warn = $('#warn');
    function shortState(d) {
      box.hidden = !d.short_url;
      warn.hidden = d.shortlink_status !== 'unavailable';
      if (d.short_url) { $('#short').value = d.short_url; $('#copy-short').onclick = e => copyText(d.short_url, e.target); }
    }
    shortState(data);
    $('#retry').onclick = async e => {
      e.target.disabled = true;
      try {
        const r = await fetch(`/api/greetings/${data.id}/shortlink`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ manage_token: data.manage_token }) });
        if (r.ok) shortState(await r.json());
      } finally { e.target.disabled = false; }
    };
  }
  $('#again').addEventListener('click', () => { $('#share').hidden = true; $('#studio').hidden = false; scene.resize(); });

  const wanted = new URLSearchParams(location.search).get('theme');
  if (wanted && themes.some(t => t.id === wanted)) chooseTheme(wanted);
  Xmas.thumbs(document, themes, [], fonts);
  syncControls(); go(0); render();
})();
