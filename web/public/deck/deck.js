/* Navigation, scaling, notes, print.
   → / Space / PageDown / click: next beat, then next slide · ← / PageUp: back a beat, then back a slide · Home / End
   F fullscreen · N notes + timer · R reset timer · P print / PDF · number + Enter jump · #/3 in the URL opens slide 3. */
(async () => {
  const stage = document.getElementById('stage');
  const slides = [...document.querySelectorAll('.slide')];
  const total = slides.length;
  const bar = document.getElementById('bar');
  const fnum = document.getElementById('fnum');
  const notes = document.getElementById('notes');
  let cur = -1, typed = '', t0 = null, tick = null;

  const fit = () => stage.style.setProperty('--scale', Math.min(innerWidth / 1920, innerHeight / 1080));
  fit(); addEventListener('resize', fit);

  // slide 11: 114 live chats, one square each (113 passed)
  document.querySelectorAll('.dots').forEach(d => {
    d.innerHTML = '<i></i>'.repeat(113) + '<i class="miss"></i>';
  });

  // the flood measures the type, so wait for fonts
  try { await document.fonts.ready; } catch {}

  const pad = n => String(n).padStart(2, '0');
  function go(n) {
    n = Math.max(0, Math.min(total - 1, n));
    if (n === cur) return;
    const prev = cur >= 0 ? slides[cur] : null, dir = n - cur;
    cur = n;
    Motion.enter(slides[cur], prev, dir);
    fnum.textContent = `${pad(cur + 1)} / ${pad(total)}`;
    bar.style.width = `${((cur + 1) / total) * 100}%`;
    history.replaceState(null, '', `#/${cur + 1}`);
    renderNotes();
  }
  function next() { if (!Motion.next()) go(cur + 1); renderNotes(); }
  function prev() { if (!Motion.back()) go(cur - 1); renderNotes(); }

  const fmt = s => `${Math.floor(s / 60)}:${pad(Math.floor(s % 60))}`;
  function renderNotes() {
    if (!notes.classList.contains('open')) return;
    const s = slides[cur], n = s.querySelector('.notes'), i = Motion.info();
    notes.innerHTML = `<div class="meta"><span>Slide <b>${cur + 1}</b></span><span>Click <b>${i.k} / ${i.n}</b></span><span>Target <b>${s.dataset.time || '–'}</b></span><span>Elapsed <b id="el">${fmt(t0 ? (Date.now() - t0) / 1000 : 0)}</b></span><span>R resets timer</span></div>${n ? n.innerHTML : ''}`;
  }
  function toggleNotes() {
    notes.classList.toggle('open');
    t0 ??= Date.now();
    clearInterval(tick);
    if (notes.classList.contains('open')) tick = setInterval(() => { const e = document.getElementById('el'); if (e) e.textContent = fmt((Date.now() - t0) / 1000); }, 500);
    renderNotes();
  }

  addEventListener('keydown', e => {
    const k = e.key;
    if (['ArrowRight', 'PageDown', ' '].includes(k)) { e.preventDefault(); next(); }
    else if (['ArrowLeft', 'PageUp'].includes(k)) { e.preventDefault(); prev(); }
    else if (k === 'Home') go(0);
    else if (k === 'End') go(total - 1);
    else if (/^[fF]$/.test(k)) document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.();
    else if (/^[nN]$/.test(k)) toggleNotes();
    else if (/^[pP]$/.test(k)) window.print();
    else if (/^[rR]$/.test(k)) { t0 = Date.now(); renderNotes(); }
    else if (/^\d$/.test(k)) { typed += k; clearTimeout(go.t); go.t = setTimeout(() => typed = '', 1500); }
    else if (k === 'Enter' && typed) { go(+typed - 1); typed = ''; }
  });
  // click anywhere: right two-thirds = next, left third = back
  addEventListener('click', e => {
    if (e.target.closest('a,button,input,.notes-panel')) return;
    e.clientX < innerWidth / 3 ? prev() : next();
  });
  document.getElementById('navPrev').onclick = e => { e.stopPropagation(); prev(); };
  document.getElementById('navNext').onclick = e => { e.stopPropagation(); next(); };
  let tx = null;
  addEventListener('touchstart', e => tx = e.touches[0].clientX, { passive: true });
  addEventListener('touchend', e => { if (tx == null) return; const d = e.changedTouches[0].clientX - tx; if (Math.abs(d) > 50) (d < 0 ? next : prev)(); tx = null; });
  addEventListener('hashchange', () => { const m = location.hash.match(/#\/(\d+)/); if (m) go(+m[1] - 1); });

  // print: every slide complete, each with its own copy of the footer
  const foot = document.getElementById('foot');
  addEventListener('beforeprint', () => {
    Motion.finishAll();
    slides.forEach((s, i) => {
      if (s.dataset.foot === 'off') return;
      const f = foot.cloneNode(true); f.removeAttribute('id'); f.classList.add('print-only');
      f.style.position = 'absolute'; f.querySelector('.f-num').textContent = `${pad(i + 1)} / ${pad(total)}`;
      s.append(f);
    });
  });
  addEventListener('afterprint', () => document.querySelectorAll('.slide .print-only').forEach(e => e.remove()));

  const m = location.hash.match(/#\/(\d+)/);
  const params = new URLSearchParams(location.search);
  const step = params.get('step'), still = params.has('static');   // static: render aid, no motion
  if (step != null && m && +m[1] > 1) {
    // review aid: ?step=K#/N opens slide N as if arriving from N−1, then plays K clicks instantly
    cur = +m[1] - 2;
    stage.classList.toggle('cream', slides[cur].classList.contains('cream'));
    go(cur + 1);
    for (let i = 0; i < +step; i++) Motion.next();
    Motion.finish();
  } else go(m ? +m[1] - 1 : 0);
  if (still) Motion.finish();
  else setTimeout(() => stage.classList.remove('instant'), 60);
})();
