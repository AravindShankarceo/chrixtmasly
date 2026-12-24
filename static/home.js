(function () {
  'use strict';
  const { themes, fonts, suggestions } = window.BOOT;
  const sample = [
    { recipient_name: 'Ananya', sender_name: 'Rahul', message: suggestions[0], customisation: {} },
    { recipient_name: 'Amma', sender_name: 'Neha', message: suggestions[4], customisation: {} },
    { recipient_name: 'Joel', sender_name: 'Fathima', message: suggestions[2], customisation: {} },
  ];
  Xmas.thumbs(document, themes, sample, fonts);

  const dlg = document.getElementById('preview'), canvas = dlg.querySelector('canvas');
  let scene;
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-preview]');
    if (b) {
      const theme = themes.find(t => t.id === b.dataset.preview);
      dlg.querySelector('h3').textContent = theme.name;
      dlg.querySelector('a').href = '/create?theme=' + theme.id;
      dlg.showModal();
      scene = scene || Xmas.Scene(canvas, fonts);
      scene.set(theme, { ...sample[0], customisation: { effects: theme.config.effects } });
    }
    if (e.target.closest('[data-close]')) dlg.close();
  });
  if (document.querySelector('.adsbygoogle')) (window.adsbygoogle = window.adsbygoogle || []).push({});
})();
