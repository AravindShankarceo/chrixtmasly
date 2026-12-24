(function () {
  'use strict';
  const { greeting, theme, url, fonts } = window.BOOT;
  const $ = s => document.querySelector(s);
  const c = greeting.customisation;
  const scene = Xmas.Scene($('#canvas'), fonts);
  const cover = $('#cover'), music = $('#music-btn');
  const send = name => fetch(`/api/events/${greeting.id}/${name}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}', keepalive: true }).catch(() => {});

  function show() {
    scene.reveal(); scene.set(theme, greeting);
  }
  const label = () => { music.textContent = Xmas.Music.playing ? '❚❚ Pause' : '🎵 Play'; };
  music.hidden = !c.music;
  music.addEventListener('click', () => { Xmas.Music.playing ? Xmas.Music.stop() : Xmas.Music.play(); label(); });

  if (c.envelope) {
    scene.set(theme, { ...greeting, message: '', recipient_name: '', sender_name: '' });
    $('#open-btn').addEventListener('click', () => {
      cover.classList.add('opening');
      if (c.music) { Xmas.Music.play(); label(); } // starts only after this tap
      send('open');
      setTimeout(() => { cover.hidden = true; show(); }, c.reduced_motion || matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900);
    });
  } else { cover.hidden = true; show(); }

  const text = 'A little Christmas surprise 🎄';
  $('#share-btn').addEventListener('click', e => {
    send('share');
    if (navigator.share) navigator.share({ title: 'Christmasly', text, url }).catch(() => {});
    else copyText(url, e.currentTarget.querySelector('span'));
  });
  $('#wa').href = 'https://wa.me/?text=' + encodeURIComponent(text + '\n' + url);
  $('#wa').addEventListener('click', () => send('share'));
  $('#save').addEventListener('click', () => Xmas.exportImage(theme, greeting, fonts).then(blob => {
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'christmas-greeting.png'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }));
  $('#cta').addEventListener('click', () => send('cta'));
})();
