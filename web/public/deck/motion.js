/* =========================================================
   Motion: the presenter drives every beat (same rules as the PMC deck).
   Entering a slide plays its entry: the chat message arrives, Trip Bot types,
   the headline rises. Each further click plays the slide's next beat; once its
   beats are done, the next click moves on. Going back inside a slide rebuilds
   it at the previous beat, instantly. Going back a slide shows it complete.

   Beats per slide (data-fx → DEFS below; slides without one reveal [data-beat] in order)
     01  open      the dot at the end of the subtitle floods the screen (on the click that leaves)
     03  problem   1 the chat floods, the count runs to 400 · 2 Neil adds Trip Bot
     04  —         1–5 one row each
     05  receipt   1 the receipt is read · 2 logged and split · 3 same rules
     06  website   opens on the plan · 1 settle up · 2 budgets · 3 start a trip
     07  agent     1 words → a tool · 2 the tool runs, the reply goes back · 3 the guard refuses
     08  pipeline  1–5 the dot runs to each step
     09  database  1 each split row becomes a bar · 2 they cancel to zero
     10  settle    1 balances · 2 the old way · 3–5 one payment each
     11  tests     1–4 one number each
     12  —         1–4 one row each
     13  next      1–3 the dot runs to each milestone · 4 measure / need / build
     14  demo      1 the video plays
   No copy lives here.
   ========================================================= */
window.Motion = (() => {
  const hasG = !!window.gsap;
  if (hasG) gsap.config({ nullTargetWarn: false });
  let tl = null;
  const cur = { slide: null, def: null, k: 0 };

  const $ = (s, r = document) => [...r.querySelectorAll(s)];
  const one = (s, r = document) => r.querySelector(s);
  const stage = () => document.getElementById('stage');
  const set = (t, p) => hasG && gsap.set(t, p);
  const lines = s => $('.ln>span', s);
  const fx = s => $('.fx', s);
  const beat = (s, k) => $(k == null ? '[data-beat]' : `[data-beat="${k}"]`, s);
  const money = v => `$${v.toFixed(2)}`;
  const int = v => Math.round(v).toLocaleString('en-US');

  function show(slide) {
    $('.slide').forEach(x => x.classList.toggle('is-active', x === slide));
    stage().classList.toggle('cream', slide.classList.contains('cream'));
    document.getElementById('foot').classList.toggle('off', slide.dataset.foot === 'off');
  }

  /* entry: the question arrives, Trip Bot types, the headline lines rise, the rest settles */
  function textIn(slide, at, t, quick) {
    const ask = $(':scope > .ask, .vid-ph .ask', slide), typing = $('.typing', slide);
    let h = at;
    t.set(lines(slide), { yPercent: 108, opacity: 1, y: 0 }, at);
    if (ask.length) {
      t.fromTo(ask, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: .4, ease: 'power3.out' }, at);
      h = at + .25;
      if (typing.length && !quick) {
        t.fromTo(typing, { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: .25 }, at + .3)
         .to(typing, { opacity: 0, duration: .18 }, at + .95);
        h = at + 1.0;
      }
    }
    t.to(lines(slide), { yPercent: 0, duration: .7, ease: 'power4.out', stagger: .07 }, h)
     .fromTo(fx(slide), { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: .45, ease: 'power2.out', stagger: .05 }, h + .2);
  }
  function textOut(prev, at, t) {
    t.to(prev, { opacity: 0, duration: .28, ease: 'power2.in' }, at)
     .set(prev, { opacity: 1 }, at + .34);
  }
  /* a beat's elements arrive */
  const reveal = (slide, k, t, at = 0) =>
    t.fromTo(beat(slide, k), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5, ease: 'power3.out', stagger: .08 }, at);
  /* a number counts up into place */
  function count(el, to, t, at, dur = 1.1, fmt = int) {
    const o = { v: 0 };
    t.call(() => { el.textContent = fmt(0); }, null, at)
     .to(o, { v: to, duration: dur, ease: 'power2.out', onUpdate: () => { el.textContent = fmt(o.v); }, onComplete: () => { el.textContent = fmt(to); } }, at);
  }

  /* the dashed path with a travelling dot (pipeline, roadmap) */
  function path(xs, opts = {}) {
    const light = (s, i, t, at) => {
      t.call(() => one(`.pn[data-i="${i}"]`, s).classList.add('on'), null, at)
       .to($(`.pl-l[data-i="${i}"] .pl-t`, s), { opacity: 1, duration: .35 }, at)
       .fromTo($(`.pl-l[data-i="${i}"] .pl-more`, s), { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .45, ease: 'power3.out' }, at + .05);
    };
    const def = {
      prep(s) {
        $('.pn', s).forEach(n => n.classList.remove('on'));
        set($('.pl-t', s), { opacity: .35 });
        set($('.pl-more', s), { opacity: 0, y: 0 });
        set(one('.clip', s), { attr: { width: 0 } });
        set(one('.comet', s), { attr: { cx: xs[0] }, opacity: 0 });
        if (opts.reply) set(one(opts.reply, s), { opacity: 0, y: 0 });
        if (opts.startLit) {
          one('.pn[data-i="0"]', s).classList.add('on');
          set($('.pl-l[data-i="0"] .pl-t', s), { opacity: 1 });
          set($('.pl-l[data-i="0"] .pl-more', s), { opacity: 1 });
        }
      },
      final(s) {
        $('.pn', s).forEach(n => n.classList.add('on'));
        set($('.pl-t, .pl-more', s), { opacity: 1, y: 0 });
        set(one('.clip', s), { attr: { width: xs[xs.length - 1] - xs[0] } });
        set(one('.comet', s), { opacity: 0 });
        if (opts.reply) set(one(opts.reply, s), { opacity: 1, y: 0 });
      },
      beats: []
    };
    const first = opts.startLit ? 1 : 0;
    for (let i = first; i < xs.length; i++) {
      def.beats.push((s, t) => {
        const comet = one('.comet', s), d = i === 0 ? 0 : .7;
        t.set(comet, { opacity: 1 }, 0);
        if (i > 0) {
          t.to(one('.clip', s), { attr: { width: xs[i] - xs[0] }, duration: d, ease: 'power2.inOut' }, 0)
           .to(comet, { attr: { cx: xs[i] }, duration: d, ease: 'power2.inOut' }, 0);
        }
        light(s, i, t, d);
        t.to(comet, { opacity: 0, duration: .2 }, d + .05);
        if (opts.reply && i === xs.length - 1)
          t.fromTo(one(opts.reply, s), { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: .5, ease: 'power3.out' }, d + .35);
      });
    }
    if (opts.extra) def.beats.push(opts.extra);
    return def;
  }

  /* =========================================================
     Slide beat scripts
     prep(slide): the state before the first click (instant)
     beats[i](slide, t): what click i+1 plays
     final(slide): the complete state (back / jump / print)
     ========================================================= */
  const DEFS = {
    /* ---------- 03 · the chat floods, then Trip Bot joins ---------- */
    problem: {
      prep(s) {
        set($('.m', s), { opacity: 1 });
        set($('.gh', s), { height: 0, opacity: 0, paddingTop: 0 });
        set($('.p3-n, .p3-line', s), { opacity: 0, y: 0 });
        set(one('.joined', s), { opacity: 0 });
        one('.p3-num', s).textContent = '4';
      },
      final(s) {
        set($('.gh', s), { height: 'auto', opacity: 1, clearProps: 'paddingTop' });
        set($('.m:not(.g2)', s), { opacity: .35 });
        set($('.p3-n, .p3-line, .joined', s), { opacity: 1, y: 0 });
        one('.p3-num', s).textContent = '400';
      },
      beats: [
        (s, t) => {
          const g = $('.g1', s);
          t.fromTo(one('.p3-n', s), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .4 }, 0);
          count(one('.p3-num', s), 400, t, 0, 1.6, v => int(4 + (v / 400) * 396));
          g.forEach((m, i) => {
            t.to(m, { height: 'auto', paddingTop: 16, duration: .22, ease: 'power2.out' }, .05 + i * .11)
             .to(m, { opacity: 1, duration: .2 }, .1 + i * .11);
          });
          t.fromTo(one('.p3-line', s), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5, ease: 'power3.out' }, 1.7);
        },
        (s, t) => {
          const [sys, bot] = $('.g2', s);
          t.to($('.m:not(.g2)', s), { opacity: .35, duration: .4 }, 0)
           .to(sys, { height: 'auto', paddingTop: 26, opacity: 1, duration: .35, ease: 'power2.out' }, .1)
           .to(one('.joined', s), { opacity: 1, duration: .4 }, .3)
           .to(bot, { height: 'auto', paddingTop: 16, duration: .4, ease: 'power3.out' }, .55)
           .to(bot, { opacity: 1, duration: .3 }, .65);
        }
      ]
    },

    /* ---------- 05 · the receipt is read, logged, split ---------- */
    receipt: {
      prep(s) {
        set($('.rc .hl', s), { opacity: 0, scale: 1 });
        set(one('.rc .scan', s), { opacity: 0, top: '0%' });
      },
      final(s) {
        set($('.rc .hl', s), { opacity: 1, scale: 1 });
        set(one('.rc .scan', s), { opacity: 0 });
      },
      beats: [
        (s, t) => {
          const scan = one('.rc .scan', s), hl = $('.rc .hl', s);
          t.set(scan, { opacity: 1, top: '0%' }, 0)
           .to(scan, { top: '100%', duration: 1.6, ease: 'none' }, 0)
           .to(scan, { opacity: 0, duration: .2 }, 1.6);
          // each highlight lands as the scan line passes its row
          [.06, .62, .67, .72, .77].forEach((p, i) =>
            t.fromTo(hl[i], { opacity: 0, scale: 1.08 }, { opacity: 1, scale: 1, duration: .25, ease: 'power2.out' }, p * 1.6 + .05));
          t.fromTo(one('.read', s), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .45 }, .2);
          $('.read dd', s).forEach((dd, i) => count(dd, +dd.dataset.to, t, 1.0 + i * .12, .8, money));
        },
        (s, t) => {
          reveal(s, 2, t, 0);
          t.fromTo($('.each li', s), { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .4, stagger: .08 }, .35);
        },
        (s, t) => reveal(s, 3, t)
      ]
    },

    /* ---------- 06 · the trip page, one tab at a time ---------- */
    website: {
      tab(s, i, t) {
        const panes = $('.pane', s), wf = $('.wf-i', s), tabs = $('.web-side li[data-i]', s);
        const on = el => +el.dataset.i === i;
        if (!t) {
          tabs.forEach(el => el.classList.toggle('on', on(el)));
          set(panes, { opacity: 0, y: 0 }); set(wf, { opacity: 0, y: 0 });
          set([panes[i], wf[i]], { opacity: 1 });
          return;
        }
        t.to([...panes, ...wf].filter(el => !on(el)), { opacity: 0, y: -8, duration: .22 }, 0)
         .call(() => tabs.forEach(el => el.classList.toggle('on', on(el))), null, .1)
         .fromTo([panes[i], wf[i]], { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: .45, ease: 'power3.out', stagger: .08 }, .24);
      },
      prep(s) { DEFS.website.tab(s, 0); },
      final(s) { DEFS.website.tab(s, 3); },
      beats: [1, 2, 3].map(i => (s, t) => DEFS.website.tab(s, i, t))
    },

    /* ---------- 07 · one message through the agent ---------- */
    agent: {
      CX: [250, 605, 960, 1315, 1670],
      lit(s, n, t, at, cls = 'lit', hold = .55) {
        const box = one(`.ag-n[data-n="${n}"]`, s);
        t.call(() => box.classList.add(cls), null, at).call(() => box.classList.remove(cls), null, at + hold);
      },
      prep(s) {
        set($('.chip', s), { opacity: 0, x: 0, xPercent: -50, scale: 1 });
        set($('.loop', s), { strokeDashoffset: 1 });
        set($('.loop-h, .refuse', s), { opacity: 0 });
        $('.ag-n', s).forEach(b => b.classList.remove('lit', 'no'));
      },
      final(s) {
        const C = DEFS.agent.CX;
        DEFS.agent.prep(s);
        set(one('.c1c', s), { opacity: 1, x: C[4] });
        set($('.loop', s), { strokeDashoffset: 0 });
        set($('.loop-h, .refuse', s), { opacity: 1 });
      },
      beats: [
        // 1 · the words go in, a tool comes out
        (s, t) => {
          const C = DEFS.agent.CX, a = one('.c1a', s), b = one('.c1b', s);
          t.set(a, { x: C[0], opacity: 0 }, 0)
           .to(a, { opacity: 1, duration: .3 }, 0)
           .to(a, { x: C[1], duration: .7, ease: 'power2.inOut' }, .45)
           .to(a, { opacity: 0, scale: .9, duration: .2 }, 1.1);
          DEFS.agent.lit(s, 1, t, 1.05, 'lit', .7);
          t.set(b, { x: C[1] }, 1.2)
           .fromTo(b, { opacity: 0, scale: .85 }, { opacity: 1, scale: 1, duration: .35, ease: 'back.out(2.5)' }, 1.25);
          reveal(s, 1, t, 1.5);
        },
        // 2 · the checks pass, the tool runs, the reply goes back
        (s, t) => {
          const C = DEFS.agent.CX, b = one('.c1b', s), c = one('.c1c', s);
          t.to(b, { x: C[2], duration: .5, ease: 'power2.inOut' }, 0);
          DEFS.agent.lit(s, 2, t, .45);
          t.to(b, { x: C[3], duration: .5, ease: 'power2.inOut' }, .65);
          DEFS.agent.lit(s, 3, t, 1.1);
          t.to(b, { opacity: 0, duration: .2 }, 1.25)
           .set(c, { x: C[4] }, 1.3)
           .fromTo(c, { opacity: 0, scale: .85 }, { opacity: 1, scale: 1, duration: .35, ease: 'back.out(2.5)' }, 1.35);
          DEFS.agent.lit(s, 4, t, 1.35, 'lit', .6);
          reveal(s, 2, t, 1.6);
        },
        // 3 · "ignore your rules" hits the guard and loops back
        (s, t) => {
          const C = DEFS.agent.CX, a = one('.c2a', s), c = one('.c1c', s);
          t.to(c, { opacity: .3, duration: .3 }, 0)
           .set(a, { x: C[0], opacity: 0 }, 0)
           .to(a, { opacity: 1, duration: .3 }, 0)
           .to(a, { x: C[2], duration: 1.0, ease: 'power2.inOut' }, .4);
          DEFS.agent.lit(s, 1, t, .75, 'lit', .4);
          t.call(() => one('.ag-n[data-n="2"]', s).classList.add('no'), null, 1.35)
           .to(a, { x: C[2] - 14, duration: .06, yoyo: true, repeat: 3 }, 1.4)
           .to(a, { opacity: 0, duration: .25 }, 1.7)
           .to($('.loop', s), { strokeDashoffset: 0, duration: .8, ease: 'power2.inOut' }, 1.75)
           .to($('.loop-h', s), { opacity: 1, duration: .2 }, 2.5)
           .fromTo(one('.refuse', s), { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: .4 }, 2.2);
          reveal(s, 3, t, 2.5);
        }
      ]
    },

    /* ---------- 08 · after you hit send ---------- */
    pipeline: path([240, 600, 960, 1320, 1680], { reply: '.pl-reply' }),

    /* ---------- 09 · four rows that sum to zero ---------- */
    database: {
      X: [1110, 1270, 1430],
      prep(s) {
        set($('.dbar.neg', s), { scaleY: 0, x: 0, y: 0, opacity: 1 });
        set($('.dbar.pos', s), { scaleY: 0, opacity: 1 });
        set($('.dbar.pos i', s), { opacity: 1 });
        set($('.dv', s), { opacity: 0 });
        set(one('.eq', s), { opacity: 0, y: 0 });
        $('.t2 tr', s).forEach(r => r.classList.remove('hot'));
        one('.zline', s).classList.remove('hit');
      },
      final(s) {
        DEFS.database.prep(s);
        // after the cancel: Shriya's +9,000 and the three −3,000s sit on top of each other, faint
        const X = DEFS.database.X;
        [0, 1, 2].forEach(p => set(one(`.dbar.neg[data-p="${p}"]`, s), { scaleY: 1, x: 1590 - X[p], y: -(242 - p * 80), opacity: .15 }));
        set(one('.dbar.pos', s), { scaleY: 1 });
        set($('.dbar.pos i', s), { opacity: .15 });
        set(one('.eq', s), { opacity: 1 });
        one('.zline', s).classList.add('hit');
      },
      beats: [
        (s, t) => {
          [0, 1, 2, 3].forEach(p => {
            const at = p * .3, row = one(`.t2 tr[data-p="${p}"]`, s);
            t.call(() => row.classList.add('hot'), null, at)
             .to(one(`.dbar[data-p="${p}"]`, s), { scaleY: 1, duration: .5, ease: 'power3.out' }, at)
             .fromTo(one(`.dv[data-p="${p}"]`, s), { opacity: 0 }, { opacity: 1, duration: .3 }, at + .3)
             .call(() => row.classList.remove('hot'), null, at + .5);
          });
        },
        (s, t) => {
          const segs = $('.dbar.pos i', s), X = DEFS.database.X;
          t.to($('.dv', s), { opacity: 0, duration: .25 }, 0);
          [0, 1, 2].forEach(p => {
            const at = .2 + p * .55, bar = one(`.dbar.neg[data-p="${p}"]`, s);
            // the −3,000 flips up onto the top block of Shriya's +9,000; both disappear
            t.to(bar, { x: 1590 - X[p], y: -(242 - p * 80), duration: .45, ease: 'power2.inOut' }, at)
             .to([bar, segs[p]], { opacity: .15, duration: .25 }, at + .45);
          });
          t.call(() => one('.zline', s).classList.add('hit'), null, 1.9)
           .fromTo(one('.eq', s), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5, ease: 'power3.out' }, 1.9);
        }
      ]
    },

    /* ---------- 10 · who owes who ---------- */
    settle: {
      bars: s => Object.fromEntries($('.ab', s).map(r => [r.dataset.p, r])),
      to(row, v, t, at) {
        const a = +row.dataset.a, n = one('.n', row), lab = one('.ab-lab', row);
        const from = +n.textContent;
        t.to(one('.ab-bar', row), { scaleX: v / a, duration: .6, ease: 'power2.inOut' }, at);
        count(n, 1, t, at, .6, k => String(Math.round(from + (v - from) * k)));
        if (v === 0) t.call(() => lab.classList.add('zero'), null, at + .6);
      },
      prep(s) {
        set($('.ab-bar', s), { scaleX: 0 });
        set($('.ab-ghost, .ab-lab', s), { opacity: 0 });
        $('.ab', s).forEach(r => { one('.n', r).textContent = r.dataset.a; one('.ab-lab', r).classList.remove('zero'); });
        set(one('.bf', s), { opacity: 0, y: 0 });
        set(one('.nw', s), { opacity: 0, y: 0 });
        set($('.nw h3', s), { opacity: 0 });
        set(one('.bf .tot', s), { opacity: 0 });
        $('.sq', s).forEach(q => q.classList.remove('x', 'ok'));
      },
      final(s) {
        DEFS.settle.prep(s);
        set($('.ab-ghost, .ab-lab', s), { opacity: 1 });
        $('.ab', s).forEach(r => { one('.n', r).textContent = '0'; one('.ab-lab', r).classList.add('zero'); });
        set($('.nw, .nw h3', s), { opacity: 1 });
      },
      beats: [
        // 1 · balances grow out from zero
        (s, t) => {
          $('.ab', s).forEach((r, i) => {
            t.fromTo(one('.ab-bar', r), { scaleX: 0 }, { scaleX: 1, duration: .6, ease: 'power3.out' }, i * .1)
             .to($('.ab-ghost, .ab-lab', r), { opacity: 1, duration: .3 }, i * .1 + .4);
          });
        },
        // 2 · the old way checks all 31 groups
        (s, t) => {
          t.fromTo(one('.bf', s), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .4 }, 0);
          $('.sq', s).forEach((q, i) => t.call(() => q.classList.add(q.hasAttribute('data-ok') ? 'ok' : 'x'), null, .4 + i * .05));
          t.fromTo(one('.bf .tot', s), { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .4 }, .4 + 31 * .05 + .1);
        },
        // 3 · exact match: Neil → Shriya
        (s, t) => {
          const B = DEFS.settle.bars(s);
          t.to(one('.bf', s), { opacity: 0, y: -10, duration: .3 }, 0)
           .set(one('.nw', s), { opacity: 1 }, .3)
           .fromTo($('.nw h3', s), { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: .4 }, .3);
          reveal(s, 3, t, .5);
          DEFS.settle.to(B.neil, 0, t, .8); DEFS.settle.to(B.shriya, 0, t, .8);
        },
        // 4 · biggest owes → biggest owed
        (s, t) => {
          const B = DEFS.settle.bars(s);
          reveal(s, 4, t, 0);
          DEFS.settle.to(B.romir, 0, t, .3); DEFS.settle.to(B.roger, 20, t, .3);
        },
        // 5 · what's left
        (s, t) => {
          const B = DEFS.settle.bars(s);
          t.fromTo(one('.pays [data-beat="5"]', s), { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, 0);
          DEFS.settle.to(B.bob, 0, t, .3); DEFS.settle.to(B.roger, 0, t, .3);
          t.fromTo(one('.done', s), { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: .5 }, 1.0);
        }
      ]
    },

    /* ---------- 11 · one number per click ---------- */
    tests: {
      prep(s) { set($('.dots i', s), { opacity: 0 }); },
      final(s) { set($('.dots i', s), { opacity: 1 }); },
      beats: [1, 2, 3, 4].map(k => (s, t) => {
        reveal(s, k, t);
        const cell = one(`.tc[data-beat="${k}"]`, s);
        $('[data-to]', cell).forEach(el => count(el, +el.dataset.to, t, .1, k === 4 ? .6 : 1.1));
        if (k === 3) t.fromTo($('.dots i', cell), { opacity: 0 }, { opacity: 1, duration: .1, stagger: .008 }, .15);
      })
    },

    /* ---------- 13 · what's next ---------- */
    next: path([300, 740, 1180, 1620], { startLit: true, extra: (s, t) => reveal(s, 4, t) }),

    /* ---------- 14 · the demo video ---------- */
    demo: {
      prep(s) { const v = one('video', s); try { v.pause(); v.currentTime = 0; } catch {} set(v, { opacity: 0 }); },
      final(s) { set(one('video', s), { opacity: 0 }); },
      beats: [(s, t) => {
        const v = one('video', s);
        t.to(v, { opacity: 1, duration: .5 }, 0).call(() => { v.play().catch(() => {}); }, null, .1);
      }]
    }
  };

  /* slides without a script reveal their [data-beat] elements in order */
  function defFor(slide) {
    const d = DEFS[slide.dataset.fx];
    if (d) return d;
    const n = Math.max(0, ...beat(slide).map(e => +e.dataset.beat));
    if (!n) return null;
    return { prep() {}, beats: Array.from({ length: n }, (_, i) => (s, t) => reveal(s, i + 1, t)) };
  }

  function generic(prev, slide, t, mode) {
    const def = defFor(slide), at = prev ? .35 : 0;
    if (prev) textOut(prev, 0, t);
    t.call(() => show(slide), null, prev ? .32 : 0);
    if (mode === 'entry') {
      t.set(beat(slide), { opacity: 0, y: 0 }, 0);
      if (def) t.call(() => def.prep(slide), null, 0);
      textIn(slide, at, t);
    } else {
      t.set(beat(slide), { opacity: 1, y: 0 }, 0);
      if (def && def.final) t.call(() => def.final(slide), null, 0);
      textIn(slide, at, t, true);
    }
    // leaving the demo stops the video
    if (prev && prev.dataset.fx === 'demo') t.call(() => { try { one('video', prev).pause(); } catch {} }, null, 0);
  }

  /* 01 → 02 · the dot that ends the subtitle becomes the background */
  function floodIntro(prev, slide, t) {
    const st = stage(), fl = document.getElementById('flood'), dot = one('.anchor', prev);
    const a = dot.getBoundingClientRect(), b = st.getBoundingClientRect(), sc = b.width / 1920;
    const r = a.width / sc / 2, x = (a.left - b.left) / sc + r, y = (a.top - b.top) / sc + r;
    const cover = (Math.hypot(960, 540) + 60) / r;
    const accent = getComputedStyle(st).getPropertyValue('--accent').trim() || '#5db2f7';
    const out = [...lines(prev), ...fx(prev)];
    t.set(fl, { width: 2 * r, height: 2 * r, x: x - r, y: y - r, scale: 1, opacity: 1, backgroundColor: accent, transformOrigin: '50% 50%' }, 0)
     .set(dot, { opacity: 0 }, 0)
     .to(out, { opacity: 0, y: -12, duration: .3, ease: 'power2.in', stagger: .02 }, 0)
     .to('#foot', { opacity: 0, duration: .25 }, 0)
     .to(fl, { x: 960 - r, duration: .8, ease: 'power2.inOut' }, .12)
     .to(fl, { keyframes: { y: [y - r, y - r - 90, 540 - r], easeEach: 'sine.inOut' }, duration: .8 }, .12)
     .to(fl, { scale: 2.4, duration: .8, ease: 'power1.in' }, .12)
     .to(fl, { scale: cover, duration: .55, ease: 'power3.in' }, .9)
     .call(() => { st.classList.add('instant'); st.classList.remove('cream'); }, null, 1.46)
     .to(fl, { backgroundColor: '#000', duration: .5, ease: 'power1.inOut' }, 1.5)
     .set(fl, { opacity: 0, scale: 0 }, 2.02)
     .call(() => st.classList.remove('instant'), null, 2.03)
     .set([...out, dot], { opacity: 1, y: 0 }, 2.03)
     .to('#foot', { opacity: 1, duration: .4 }, 2.05);
    const sub = gsap.timeline();
    generic(null, slide, sub, 'entry');
    t.add(sub, 1.6);
  }

  /* =========================================================
     Public API
     ========================================================= */
  function enter(slide, prev, dir) {
    const def = defFor(slide);
    const forward = !!prev && dir === 1;
    Object.assign(cur, { slide, def, k: forward && def ? 0 : (def ? def.beats.length : 0) });
    if (!hasG) { show(slide); return; }
    if (tl) tl.progress(1).kill();
    tl = gsap.timeline();
    if (forward && prev.dataset.fx === 'open') floodIntro(prev, slide, tl);
    else generic(prev, slide, tl, forward ? 'entry' : 'final');
  }

  function next() {
    if (!hasG || !cur.def || cur.k >= cur.def.beats.length) return false;
    if (tl) tl.progress(1).kill();
    tl = gsap.timeline();
    cur.def.beats[cur.k](cur.slide, tl);
    cur.k++;
    return true;
  }

  function back() {
    if (!hasG || !cur.def || cur.k === 0) return false;
    if (tl) tl.progress(1).kill();
    const k = cur.k - 1, slide = cur.slide;
    const t0 = gsap.timeline();
    generic(null, slide, t0, 'final');
    t0.progress(1).kill();
    set(beat(slide), { opacity: 0, y: 0 });
    cur.def.prep(slide);
    for (let i = 0; i < k; i++) { const b = gsap.timeline(); cur.def.beats[i](slide, b); b.progress(1).kill(); }
    cur.k = k;
    tl = null;
    return true;
  }

  /* print: every slide in its complete state */
  function finishAll() {
    if (tl) tl.progress(1);
    for (const sl of $('.slide')) {
      set([...lines(sl), ...fx(sl), ...$('.ask', sl), ...beat(sl)], { opacity: 1, y: 0, yPercent: 0 });
      const d = defFor(sl); if (d && d.final) d.final(sl);
    }
  }

  return {
    enter, next, back, finishAll,
    finish: () => tl && tl.progress(1),
    info: () => ({ k: cur.k, n: cur.def ? cur.def.beats.length : 0 })
  };
})();
