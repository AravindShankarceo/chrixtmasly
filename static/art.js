// One renderer for thumbnails, live preview, the published greeting and the downloaded image.
// All artwork is original and drawn in code, so there is nothing to license and almost nothing to download.
(function () {
  'use strict';
  function rng(seed) { // deterministic, so a theme always looks the same
    let a = 2166136261;
    for (const c of seed) a = Math.imul(a ^ c.charCodeAt(0), 16777619);
    return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t ^= t + Math.imul(t ^ (t >>> 7), 61 | t); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  const TAU = Math.PI * 2;
  function circle(c, x, y, r, fill) { c.beginPath(); c.arc(x, y, r, 0, TAU); c.fillStyle = fill; c.fill(); }
  function poly(c, pts, fill) { c.beginPath(); pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); c.fillStyle = fill; c.fill(); }
  function glow(c, x, y, r, color) { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, color); g.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); }
  function pine(c, x, y, h, color, snow) {
    for (let i = 0; i < 3; i++) {
      const top = y - h + i * h * 0.24, w = h * (0.2 + i * 0.08), base = top + h * 0.42;
      poly(c, [[x, top], [x + w, base], [x - w, base]], color);
      if (snow) poly(c, [[x, top], [x + w * 0.35, top + h * 0.14], [x, top + h * 0.11], [x - w * 0.35, top + h * 0.14]], 'rgba(255,255,255,.75)');
    }
    c.fillStyle = '#4a2f22'; c.fillRect(x - h * 0.03, y - h * 0.11, h * 0.06, h * 0.11);
  }
  function hill(c, W, H, y, amp, color, phase) {
    c.beginPath(); c.moveTo(0, H);
    for (let x = 0; x <= W; x += W / 40) c.lineTo(x, y + Math.sin(x / W * 5 + phase) * amp);
    c.lineTo(W, H); c.closePath(); c.fillStyle = color; c.fill();
  }
  function star(c, x, y, r, color) {
    const p = []; for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, d = i % 2 ? r * 0.45 : r; p.push([x + Math.cos(a) * d, y + Math.sin(a) * d]); }
    poly(c, p, color);
  }
  function heart(c, x, y, r, color) {
    c.beginPath(); c.moveTo(x, y + r);
    c.bezierCurveTo(x - r * 1.6, y - r * 0.2, x - r * 0.7, y - r * 1.3, x, y - r * 0.4);
    c.bezierCurveTo(x + r * 0.7, y - r * 1.3, x + r * 1.6, y - r * 0.2, x, y + r);
    c.fillStyle = color; c.fill();
  }

  const LAYERS = {
    stars(c, W, H, u, t, R) { for (let i = 0; i < 90; i++) circle(c, R() * W, R() * H * 0.6, u * (0.6 + R() * 1.8), `rgba(255,255,255,${0.25 + R() * 0.6})`); },
    moon(c, W, H, u) { glow(c, W * 0.8, H * 0.12, u * 130, 'rgba(255,255,240,.35)'); circle(c, W * 0.8, H * 0.12, u * 40, '#fdf8e4'); },
    sun(c, W, H, u) { circle(c, W * 0.85, H * 0.1, u * 55, '#ffe45c'); },
    bigstar(c, W, H, u, t) { glow(c, W * 0.5, H * 0.1, u * 110, 'rgba(255,240,190,.55)'); star(c, W * 0.5, H * 0.1, u * 28, '#fff2c2'); },
    aurora(c, W, H) {
      ['rgba(70,230,180,.20)', 'rgba(120,120,255,.20)', 'rgba(70,230,180,.12)'].forEach((col, k) => {
        c.beginPath(); c.moveTo(0, H * (0.3 + k * 0.05));
        c.bezierCurveTo(W * 0.3, H * (0.05 + k * 0.1), W * 0.6, H * 0.45, W, H * (0.15 + k * 0.08));
        c.lineTo(W, H * (0.3 + k * 0.08)); c.bezierCurveTo(W * 0.6, H * 0.55, W * 0.3, H * 0.25, 0, H * (0.45 + k * 0.05));
        c.fillStyle = col; c.fill(); });
    },
    hills(c, W, H, u, t) { c.globalAlpha = 0.55; hill(c, W, H, H * 0.82, H * 0.025, t.ground, 1); c.globalAlpha = 1; hill(c, W, H, H * 0.89, H * 0.018, t.ground, 4); },
    goldhills(c, W, H, u, t) { hill(c, W, H, H * 0.87, H * 0.025, '#2a2f45', 2); hill(c, W, H, H * 0.92, H * 0.02, t.ground, 5); for (const f of [0.1, 0.2, 0.82, 0.92]) pine(c, W * f, H * 0.93, u * 130, '#d8b66b'); },
    mountains(c, W, H) {
      const peak = (x, y, w, col) => { poly(c, [[x - w, H * 0.86], [x, y], [x + w, H * 0.86]], col); poly(c, [[x, y], [x + w * 0.22, y + (H * 0.86 - y) * 0.22], [x, y + (H * 0.86 - y) * 0.17], [x - w * 0.22, y + (H * 0.86 - y) * 0.22]], '#f4e3da'); };
      peak(W * 0.22, H * 0.6, W * 0.42, '#3b3f5c'); peak(W * 0.75, H * 0.55, W * 0.5, '#2c3550'); hill(c, W, H, H * 0.85, H * 0.012, '#1a2533', 0);
    },
    pines(c, W, H, u, t, R) {
      for (let i = 0; i < 16; i++) { const side = i % 2 ? 1 : 0, x = side ? W * (0.68 + R() * 0.34) : W * (R() * 0.32 - 0.02);
        pine(c, x, H * (0.87 + i * 0.01), u * (90 + R() * 120), ['#0f3327', '#174d3a', '#1f5c45'][i % 3], true); }
    },
    cabin(c, W, H, u) {
      const x = W * 0.5, y = H * 0.91, s = u * 100;
      c.fillStyle = '#5b3426'; c.fillRect(x - s, y - s, s * 2, s);
      c.fillStyle = '#3a2119'; c.fillRect(x + s * 0.45, y - s * 1.75, s * 0.24, s * 0.6);
      poly(c, [[x - s * 1.25, y - s], [x, y - s * 1.85], [x + s * 1.25, y - s]], '#eef2f8');
      for (const dx of [-0.7, 0.35]) { glow(c, x + s * (dx + 0.18), y - s * 0.55, s * 0.6, 'rgba(255,190,80,.55)'); c.fillStyle = '#ffd27a'; c.fillRect(x + s * dx, y - s * 0.72, s * 0.36, s * 0.34); }
      c.fillStyle = '#2b1812'; c.fillRect(x - s * 0.17, y - s * 0.52, s * 0.34, s * 0.52);
    },
    onetree(c, W, H, u, t) { c.fillStyle = t.ground; c.fillRect(W * 0.2, H * 0.9, W * 0.6, u * 3); pine(c, W * 0.5, H * 0.9, u * 190, '#174d3a'); star(c, W * 0.5, H * 0.9 - u * 200, u * 13, '#d8b66b'); },
    tree(c, W, H, u) { const x = W * 0.18, y = H * 0.94, h = u * 290; pine(c, x, y, h, '#1d8a53'); star(c, x, y - h, u * 24, '#ffe45c'); [[0, .72], [-.08, .55], [.1, .45], [-.14, .28], [.06, .25], [.18, .2]].forEach((p, i) => circle(c, x + p[0] * h, y - p[1] * h, u * 10, ['#ff5a5f', '#ffe45c', '#ffffff'][i % 3])); },
    baubles(c, W, H, u, t, R) {
      [0.08, 0.2, 0.82, 0.93].forEach((f, i) => { const x = W * f, len = H * (0.07 + R() * 0.1), r = u * (26 + R() * 16);
        c.strokeStyle = t.accent; c.lineWidth = u * 2; c.beginPath(); c.moveTo(x, 0); c.lineTo(x, len); c.stroke();
        const g = c.createRadialGradient(x - r * 0.3, len + r * 0.7, 1, x, len + r, r); g.addColorStop(0, '#fff6da'); g.addColorStop(0.35, i % 2 ? '#d8b66b' : '#c8303f'); g.addColorStop(1, i % 2 ? '#7c5f22' : '#5c0d17');
        circle(c, x, len + r, r, g); });
    },
    frame(c, W, H, u, t) { c.strokeStyle = t.accent; c.lineWidth = u * 4; c.strokeRect(u * 24, u * 24, W - u * 48, H - u * 48); c.lineWidth = u * 1.5; c.strokeRect(u * 36, u * 36, W - u * 72, H - u * 72); },
    paper(c, W, H, u, t, R) { for (let i = 0; i < 1400; i++) { c.fillStyle = `rgba(90,60,20,${R() * 0.12})`; c.fillRect(R() * W, R() * H, u * 3, u * 3); } },
    holly(c, W, H, u) {
      const leaf = (x, y, a, l) => { c.save(); c.translate(x, y); c.rotate(a); c.beginPath(); c.moveTo(0, 0); c.quadraticCurveTo(l * 0.5, -l * 0.45, l, 0); c.quadraticCurveTo(l * 0.5, l * 0.45, 0, 0); c.fillStyle = '#2f5a3a'; c.fill(); c.restore(); };
      for (const [x, y] of [[W * 0.5, H * 0.09], [W * 0.5, H * 0.91]]) { leaf(x, y, Math.PI - 0.15, u * 110); leaf(x, y, 0.15, u * 110); [[0, -8], [-15, 9], [15, 9]].forEach(p => circle(c, x + p[0] * u, y + p[1] * u, u * 13, '#8c2f22')); }
    },
    hearts(c, W, H, u, t, R) { for (let i = 0; i < 22; i++) { const x = i % 2 ? R() * W * 0.25 : W * (0.75 + R() * 0.25); heart(c, x, R() * H * 0.8, u * (7 + R() * 20), `rgba(255,190,204,${0.2 + R() * 0.5})`); } },
    lights(c, W, H, u) { wire(c, W, u); bulbs(W, H, u).forEach(b => circle(c, b.x, b.y, u * 9, b.color)); },
    garland(c, W, H, u, t, R) {
      for (let x = 0; x <= W; x += u * 16) { const y = u * 25 + Math.abs(Math.sin(x / W * Math.PI * 3)) * u * 60;
        for (let i = 0; i < 5; i++) { c.strokeStyle = i % 2 ? '#1f6a48' : '#174d3a'; c.lineWidth = u * 5; c.beginPath(); c.moveTo(x, y); c.lineTo(x + (R() - 0.5) * u * 50, y + (R() - 0.3) * u * 50); c.stroke(); } }
      for (let i = 1; i < 6; i++) circle(c, W * i / 6, u * 25 + Math.abs(Math.sin(i / 6 * Math.PI * 3)) * u * 60, u * 15, i % 2 ? '#f0cd7a' : '#d63a48');
    },
    fireflies(c, W, H, u, t, R) { for (let i = 0; i < 28; i++) { const x = R() * W, y = H * (0.35 + R() * 0.6); glow(c, x, y, u * 22, 'rgba(255,225,130,.6)'); circle(c, x, y, u * 3, '#fff3b0'); } },
    snowman(c, W, H, u) {
      const x = W * 0.8, y = H * 0.93, s = u * 55;
      circle(c, x, y - s * 0.8, s, '#fdfdff'); circle(c, x, y - s * 2.1, s * 0.68, '#fdfdff');
      circle(c, x - s * 0.22, y - s * 2.25, s * 0.09, '#222'); circle(c, x + s * 0.22, y - s * 2.25, s * 0.09, '#222');
      poly(c, [[x, y - s * 2.12], [x + s * 0.55, y - s * 2], [x, y - s * 1.96]], '#f08a24');
      c.fillStyle = '#b42335'; c.fillRect(x - s * 0.6, y - s * 1.62, s * 1.2, s * 0.24); c.fillRect(x + s * 0.18, y - s * 1.5, s * 0.24, s * 0.6);
      c.fillStyle = '#174d3a'; c.fillRect(x - s * 0.4, y - s * 3.25, s * 0.8, s * 0.55); c.fillRect(x - s * 0.62, y - s * 2.76, s * 1.24, s * 0.13);
      [0.7, 1.05].forEach(k => circle(c, x, y - s * k, s * 0.08, '#333'));
    },
    gifts(c, W, H, u) {
      [[0.08, 80, '#b42335', '#f0cd7a'], [0.19, 58, '#174d3a', '#ffffff'], [0.62, 46, '#2f6fbe', '#ffe45c']].forEach(([f, k, a, b]) => {
        const s = u * k, x = W * f, y = H * 0.965 - s; c.fillStyle = a; c.fillRect(x, y, s, s); c.fillStyle = b; c.fillRect(x + s * 0.42, y, s * 0.16, s); c.fillRect(x, y + s * 0.3, s, s * 0.14);
        circle(c, x + s * 0.38, y - s * 0.07, s * 0.11, b); circle(c, x + s * 0.62, y - s * 0.07, s * 0.11, b); });
    },
    letterbox(c, W, H) { c.fillStyle = '#05070b'; c.fillRect(0, 0, W, H * 0.045); c.fillRect(0, H * 0.955, W, H * 0.045); },
  };
  const SCENERY = new Set(['hills', 'goldhills', 'mountains', 'onetree']); // kept when decorations are off

  function wire(c, W, u) { c.strokeStyle = '#2c3b30'; c.lineWidth = u * 2.5; c.beginPath(); for (let x = 0; x <= W; x += 4) { const y = u * 20 + Math.abs(Math.sin(x / W * Math.PI * 4)) * u * 36; x ? c.lineTo(x, y) : c.moveTo(x, y); } c.stroke(); }
  function bulbs(W, H, u) { const out = []; for (let i = 0; i < 17; i++) { const x = W * (i + 0.5) / 17; out.push({ x, y: u * 30 + Math.abs(Math.sin(x / W * Math.PI * 4)) * u * 36, color: ['#ff5964', '#ffd23f', '#4ade80', '#5ab8ff'][i % 4] }); } return out; }

  // Scale unit: artwork is designed around a 720px-wide portrait card.
  function unit(W, H) { return Math.min(W / 720, H / 900); }

  function background(c, W, H, theme, opt) {
    const t = theme.config, u = unit(W, H);
    const g = c.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, opt.background || t.sky[0]); g.addColorStop(1, t.sky[1]);
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    const light = opt.decorations !== false;
    if (light) { // soft coloured light behind the artwork
      c.globalAlpha = 0.2; glow(c, W * 0.5, H * 0.3, W * 0.85, t.accent); c.globalAlpha = 1;
      const R = rng(theme.id + 'bokeh');
      for (let i = 0; i < 26; i++) { const x = R() * W, y = R() * H, r = u * (8 + R() * 34);
        c.globalAlpha = 0.05 + R() * 0.1; glow(c, x, y, r, '#fff'); }
      c.globalAlpha = 1;
    }
    for (const name of t.layers) if (opt.decorations !== false || SCENERY.has(name)) LAYERS[name](c, W, H, u, t, rng(theme.id + name));
    if (light) { // gentle vignette draws the eye to the words
      const v = c.createRadialGradient(W / 2, H * 0.45, W * 0.35, W / 2, H / 2, H * 0.75);
      v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(0,0,0,.28)'); c.fillStyle = v; c.fillRect(0, 0, W, H);
    }
  }

  function wrap(c, text, max) {
    const lines = [];
    for (const para of text.split('\n')) {
      let line = '';
      for (let word of para.split(' ')) {
        const next = line ? line + ' ' + word : word;
        if (c.measureText(next).width <= max) { line = next; continue; }
        if (line) lines.push(line);
        while (c.measureText(word).width > max && word.length > 1) { // very long unbroken words
          const chars = Array.from(word); let n = chars.length;
          while (n > 1 && c.measureText(chars.slice(0, n).join('')).width > max) n--;
          lines.push(chars.slice(0, n).join('')); word = chars.slice(n).join('');
        }
        line = word;
      }
      lines.push(line);
    }
    return lines;
  }

  function text(c, W, H, theme, data, fonts) {
    const t = theme.config, o = data.customisation || {};
    const family = `"${fonts[o.font || t.font].family}", "Noto Sans Malayalam", serif`;
    const ink = o.color || t.ink, accent = o.color || t.accent;
    let scale = unit(W, H) * (o.size || 1) * 1.08;
    const maxW = Math.min(W * 0.8, H * 0.8);
    const blocks = [
      [data.recipient_name ? `Dear ${data.recipient_name},` : '', 40, accent],
      ['Merry Christmas', o.font ? 72 : 96, ink, true],
      [data.message || '', 38, ink],
      [data.sender_name ? `With love, ${data.sender_name}` : '', 32, accent],
    ].filter(b => b[0]);
    let rows, total;
    for (let tries = 0; tries < 14; tries++) { // shrink until it fits
      rows = []; total = 0;
      for (const [str, size, color, head] of blocks) {
        const px = size * scale, face = head && !o.font ? `"Great Vibes", ${family}` : family; c.font = `${px}px ${face}`;
        for (const line of wrap(c, str, maxW)) { rows.push({ line, px, color, head, face, y: total }); total += px * 1.25; }
        total += 22 * scale;
      }
      if (total <= H * 0.64) break;
      scale *= 0.92;
    }
    const pos = o.position || 'middle';
    const top = pos === 'top' ? H * 0.13 : pos === 'bottom' ? H * 0.89 - total : Math.max(H * 0.1, (H - total) / 2 - H * 0.07);
    const align = o.align || 'center';
    const x = align === 'left' ? (W - maxW) / 2 : align === 'right' ? (W + maxW) / 2 : W / 2;
    // soft shade behind the words keeps them readable over any artwork
    const lum = parseInt(ink.slice(1, 3), 16) * 0.3 + parseInt(ink.slice(3, 5), 16) * 0.6 + parseInt(ink.slice(5, 7), 16) * 0.1;
    const shade = lum > 140 ? '0,0,0' : '255,255,255';
    c.save(); c.translate(W / 2, top + total / 2); c.scale(maxW * 0.8, total * 0.75);
    const g = c.createRadialGradient(0, 0, 0, 0, 0, 1); g.addColorStop(0, `rgba(${shade},.38)`); g.addColorStop(0.65, `rgba(${shade},.22)`); g.addColorStop(1, `rgba(${shade},0)`);
    c.fillStyle = g; c.fillRect(-1, -1, 2, 2); c.restore();
    c.textAlign = align; c.textBaseline = 'top';
    c.shadowColor = `rgba(${shade},.55)`; c.shadowBlur = 8 * scale;
    for (const r of rows) {
      c.font = `${r.px}px ${r.face}`; c.fillStyle = r.color;
      if (r.head && !o.color) { // metallic foil headline: gold on dark cards, the accent colour on light ones
        const foil = c.createLinearGradient(x - maxW / 2, top + r.y, x + maxW / 2, top + r.y + r.px);
        (lum > 140 ? ['#f6d27a', '#fffbe6', '#e7b84f', '#fff1bd'] : [t.accent, ink, t.accent, ink]).forEach((col, i) => foil.addColorStop(i / 3, col));
        c.fillStyle = foil;
      }
      c.fillText(r.line, x, top + r.y);
    }
    c.shadowBlur = 0;
  }

  // our own simple silhouette: two reindeer pulling a sleigh
  function sleigh(c, x, y, s, color) {
    c.save(); c.translate(x, y); c.scale(s, s); c.fillStyle = color; c.strokeStyle = color; c.lineWidth = 2.2; c.lineCap = 'round';
    const line = pts => { c.beginPath(); pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.stroke(); };
    for (const dx of [38, 76]) {
      c.beginPath(); c.ellipse(dx, 0, 11, 5.5, 0, 0, TAU); c.fill(); circle(c, dx + 14, -8, 4, color);
      line([[dx + 8, -2], [dx + 13, -7]]); line([[dx + 13, -11], [dx + 10, -19], [dx + 6, -18]]); line([[dx + 10, -19], [dx + 14, -23]]);
      line([[dx - 7, 3], [dx - 14, 13]]); line([[dx + 7, 3], [dx + 16, 11]]);
    }
    line([[6, -2], [90, -6]]);
    c.beginPath(); c.moveTo(-30, -6); c.quadraticCurveTo(-26, 12, 0, 8); c.lineTo(10, -4); c.lineTo(-8, -2); c.closePath(); c.fill();
    circle(c, -12, -12, 7, color); circle(c, -10, -21, 4.5, color); circle(c, -26, -10, 8, color);
    line([[-32, 14], [6, 14], [12, 8]]);
    c.restore();
  }

  // ---- live scene: cached background + lightweight animated particles (~30 fps) ----
  function Scene(canvas, fonts) {
    const c = canvas.getContext('2d'), bg = document.createElement('canvas'), fg = document.createElement('canvas');
    let theme, data, parts = [], W = 0, H = 0, raf = 0, last = 0, born = performance.now();
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    const lowPower = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 2;
    const still = () => media.matches || data.customisation.reduced_motion;

    function rebuild() {
      const box = canvas.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      W = Math.max(2, Math.round(box.width * dpr)); H = Math.max(2, Math.round(box.height * dpr));
      for (const k of [canvas, bg, fg]) { k.width = W; k.height = H; }
      background(bg.getContext('2d'), W, H, theme, data.customisation);
      text(fg.getContext('2d'), W, H, theme, data, fonts);
      const fx = data.customisation.effects || [], R = Math.random, u = unit(W, H), k = lowPower ? 0.5 : 1;
      parts = [];
      const add = (type, n, f) => { for (let i = 0; i < n * k; i++) parts.push({ type, x: R(), y: R(), p: R() * TAU, ...f() }); };
      if (fx.includes('snow')) add('snow', 90, () => ({ r: u * (1.5 + R() * 4), v: 0.04 + R() * 0.07 }));
      if (fx.includes('gentle')) add('snow', 30, () => ({ r: u * (2 + R() * 3), v: 0.015 + R() * 0.02 }));
      if (fx.includes('stars')) add('twinkle', 40, () => ({ r: u * (3 + R() * 6), y: R() * 0.55 }));
      if (fx.includes('sparkle')) add('spark', 45, () => ({ r: u * (2 + R() * 5), v: 0.01 + R() * 0.03 }));
    }

    function frame(now) {
      const s = now / 1000, u = unit(W, H), fx = data.customisation.effects || [], quiet = still();
      c.globalAlpha = 1; c.drawImage(bg, 0, 0);
      if (fx.includes('lights')) { wire(c, W, u); bulbs(W, H, u).forEach((b, i) => { c.globalAlpha = quiet ? 1 : 0.55 + 0.45 * Math.sin(s * 3 + i * 1.7); glow(c, b.x, b.y, u * 30, b.color); circle(c, b.x, b.y, u * 8, b.color); }); }
      if (fx.includes('treelights')) { // a lit tree in the corner
        const x = W * 0.9, y = H * 0.95, h = u * 230; c.globalAlpha = 1; pine(c, x, y, h, '#174d3a'); star(c, x, y - h, u * 15, '#ffe08a');
        [[0, .75], [-.07, .57], [.08, .52], [-.13, .36], [.02, .38], [.14, .3], [-.18, .18], [-.02, .2], [.18, .16]].forEach((p, i) => {
          c.globalAlpha = quiet ? 1 : 0.5 + 0.5 * Math.sin(s * 4 + i * 2.1); const col = ['#ff5964', '#ffd23f', '#5ab8ff'][i % 3];
          glow(c, x + p[0] * h, y - p[1] * h, u * 18, col); circle(c, x + p[0] * h, y - p[1] * h, u * 5, col); });
      }
      for (const p of parts) {
        const t = quiet ? 0 : s;
        if (p.type === 'snow') { c.globalAlpha = 0.85; circle(c, (p.x + Math.sin(t * 0.7 + p.p) * 0.015) * W, ((p.y + t * p.v) % 1) * H, p.r, '#fff'); }
        else if (p.type === 'twinkle') { c.globalAlpha = 0.3 + 0.7 * Math.abs(Math.sin(t * 1.5 + p.p)); star(c, p.x * W, p.y * H, p.r, '#fff6c8'); }
        else { c.globalAlpha = 0.15 + 0.75 * Math.abs(Math.sin(t * 2 + p.p)); star(c, p.x * W, ((p.y - t * p.v) % 1 + 1) % 1 * H, p.r, '#ffe39a'); }
      }
      const night = parseInt(theme.config.sky[0].slice(1, 3), 16) < 120;
      if (!quiet && night && data.customisation.decorations !== false) {
        const fly = (s % 14) / 8; // Santa crosses the sky every 14 seconds
        if (fly < 1) {
          const sx = -W * 0.3 + fly * W * 1.6, sy = H * (0.13 - 0.05 * Math.sin(fly * Math.PI));
          for (let i = 1; i < 14; i++) { c.globalAlpha = 0.7 - i * 0.05; star(c, sx - u * (45 + i * 16), sy + Math.sin(i + s * 6) * u * 7, u * 5, '#ffe39a'); }
          c.globalAlpha = 0.9; sleigh(c, sx, sy, u * 1.25, '#f6e7c1');
        }
        const shot = (s % 5.5) / 0.9;
        if (shot < 1) { const x = W * (0.9 - shot * 0.55), y = H * (0.06 + shot * 0.2);
          const trail = c.createLinearGradient(x, y, x + u * 90, y - u * 32); trail.addColorStop(0, '#fff'); trail.addColorStop(1, 'rgba(255,255,255,0)');
          c.globalAlpha = 1 - shot; c.strokeStyle = trail; c.lineWidth = u * 3; c.beginPath(); c.moveTo(x, y); c.lineTo(x + u * 90, y - u * 32); c.stroke(); }
      }
      const age = (now - born) / 1600;
      if (!quiet && api.revealing && age < 1) {
        for (let i = 0; i < 70; i++) { const a = i * 2.4, d = (1 - Math.pow(1 - age, 3)) * W * (0.2 + (i % 9) / 14);
          c.globalAlpha = 1 - age; star(c, W / 2 + Math.cos(a) * d, H * 0.4 + Math.sin(a) * d + age * age * H * 0.12, u * (5 + i % 5 * 2), ['#ffd86b', '#fff', '#ff6b7d', '#7fe3b0'][i % 4]); }
      }
      c.globalAlpha = !quiet && data.customisation.fade && api.revealing ? Math.min(1, (now - born) / 1800) : 1;
      c.drawImage(fg, 0, 0); c.globalAlpha = 1;
    }

    function loop(now) { raf = requestAnimationFrame(loop); if (now - last < 32) return; last = now; if (!document.hidden) frame(now); }
    function run() { cancelAnimationFrame(raf); frame(performance.now()); if (!still()) raf = requestAnimationFrame(loop); }

    const api = {
      revealing: false,
      set(th, d) {
        theme = th; data = d; rebuild(); run();
        const fam = fonts[d.customisation.font || th.config.font].family;
        // redraw once the web font arrives; the fallback font is shown until then
        if (document.fonts) Promise.all([document.fonts.load(`40px "${fam}"`), document.fonts.load('40px "Great Vibes"')]).then(() => { if (data === d) { rebuild(); run(); } }, () => {});
      },
      resize() { if (theme) { rebuild(); run(); } },
      reveal() { born = performance.now(); this.revealing = true; },
    };
    window.addEventListener('resize', () => api.resize());
    return api;
  }

  async function exportImage(theme, data, fonts) {
    const fam = fonts[data.customisation.font || theme.config.font].family;
    try { await document.fonts.load(`40px "${fam}"`); await document.fonts.load('40px "Great Vibes"'); } catch (e) { /* fallback font */ }
    const k = document.createElement('canvas'); k.width = 1080; k.height = 1350;
    const c = k.getContext('2d');
    background(c, 1080, 1350, theme, data.customisation); text(c, 1080, 1350, theme, data, fonts);
    return new Promise(res => k.toBlob(res, 'image/png'));
  }

  function thumbs(root, themes, sample, fonts) {
    const draw = el => {
      const theme = themes.find(t => t.id === el.dataset.thumb); if (!theme) return;
      el.width = 360; el.height = 450; const c = el.getContext('2d');
      background(c, 360, 450, theme, { decorations: true });
      if (el.dataset.sample !== undefined) {
        const d = sample[+el.dataset.sample] || sample[0];
        const paint = () => { background(c, 360, 450, theme, {}); text(c, 360, 450, theme, d, fonts); };
        paint(); document.fonts && Promise.all([document.fonts.load(`40px "${fonts[theme.config.font].family}"`), document.fonts.load('40px "Great Vibes"')]).then(paint, () => {});
      }
    };
    const els = root.querySelectorAll('canvas[data-thumb]');
    if (!('IntersectionObserver' in window)) return els.forEach(draw);
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); draw(e.target); } }), { rootMargin: '200px' });
    els.forEach(e => io.observe(e));
  }

  // ---- Jingle Bells track; browsers only allow it to start from a tap ----
  const Music = (function () {
    let audio;
    return {
      playing: false,
      play() {
        if (!audio) { audio = new Audio('/static/audio/jingle-bells.mp3'); audio.loop = true; }
        const p = audio.play();
        if (p) p.catch(() => { this.playing = false; });
        this.playing = true; return true;
      },
      stop() { if (audio) audio.pause(); this.playing = false; },
    };
  })();

  window.Xmas = { Scene, exportImage, thumbs, Music };
})();
