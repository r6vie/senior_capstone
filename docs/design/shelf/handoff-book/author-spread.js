(() => {
  const V = window.__V;
  const esc = s => s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
  const TICK = '<svg viewBox="0 0 13 13" aria-hidden="true"><circle cx="6.5" cy="6.5" r="6.5" fill="var(--ink)"/><path d="M3.6 6.7 5.7 8.7 9.5 4.5" fill="none" stroke="var(--white)" stroke-width="1.7"/></svg>';
  window.__go = () => {
    const L = document.querySelector('.br-left.br-static'), R = document.querySelector('.br-right.br-static');
    if (!L || !R) return false;
    const artSrc = V.art || L.querySelector('.br-page-art').src;
    [...L.children].forEach(c => { if (!c.classList.contains('br-page-art') && !c.classList.contains('br-head')) c.remove(); });
    const head = L.querySelector('.br-head'); [...head.children].forEach(c => { if (!c.classList.contains('br-close')) c.remove(); });
    L.style.setProperty('--bk-ink', V.ink); L.style.setProperty('--w1', V.wash[0]); L.style.setProperty('--w2', V.wash[1]); L.style.setProperty('--warm', V.warm || '#e0925f');
    const cw = `<p class="au-cwru">${V.verified ? TICK : ''}<span>${esc(V.short)}</span></p>`;
    const chips = !V.topics.length ? '' : `<div class="au-ask"><h3>Ask me about</h3><ul class="au-chips">${V.topics.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>`;
    const chipsEd = `<div class="au-ask"><h3>Ask me about</h3><ul class="au-chips au-chips-ed">${V.topics.map(t => `<li>${esc(t)}<button type="button" aria-label="Remove ${esc(t)}"><svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" stroke-width="2"/></svg></button></li>`).join('')}${V.adding ? `<li class="au-adding"><span>${esc(V.adding)}</span><span class="au-caret"></span></li>` : V.topics.length < 4 ? '<li class="au-add"><button type="button">+ Add a topic</button></li>' : ''}</ul></div>`;
    const [first, ...rest] = V.name.split(' ');
    let h = '';
    if (V.dir === 'q') h = `<div class="au au-q"><span class="au-qm" aria-hidden="true">“</span><blockquote class="au-quote">${esc(V.quote)}</blockquote>
      <div class="au-by"><h2 class="au-name">${esc(V.name)}</h2>${cw}</div><p class="au-bio">${esc(V.bio)}</p>${chips}</div>`;
    if (V.dir === 't') h = `<div class="au au-t"><h2 class="au-big" data-t="${esc(first)}&#10;${esc(rest.join(' '))}"><span>${esc(first)}</span><span>${esc(rest.join(' '))}</span></h2>${cw}
      <p class="au-dots" aria-hidden="true"><i></i><i></i><i></i></p><p class="au-bio au-drop">${esc(V.bio)}</p>${chips}</div>`;
    const ST = {loading: '<p class="au-state">Opening the book…</p>', error: '<p class="au-state">Couldn’t open this book.</p><button type="button" class="button button-secondary au-retry">Try again</button>', missing: '<p class="au-state">This book isn’t on the shelf anymore.</p>'}[V.state];
    if (V.dir === 'e' && ST) h = `<div class="au au-e"><div class="au-plate pv-3 au-st">${ST}</div></div>`;
    else if (V.dir === 'e') h = `<div class="au-end" aria-hidden="true"></div><div class="au au-e"><div class="au-plate pv-${V.pv || 1}"><p class="au-of">The author</p><h2 class="au-name${V.name.length > 22 ? ' au-name-long' : ''}">${esc(V.name)}</h2>${cw}
      <i class="au-rule"></i>${V.editing ? `<div class="au-field${V.focus === 'bio' ? ' is-focus' : ''}"><p class="au-bio">${esc(V.bio)}${V.focus === 'bio' ? '<span class="au-caret"></span>' : ''}</p>${V.count ? `<span class="au-count">${V.bio.length} / 300</span>` : ''}</div>${chipsEd}` : `<p class="au-bio${V.bio.length > 400 ? ' au-long' : ''}">${esc(V.bio)}</p>${chips}`}</div>${V.state ? '' : V.example ? '<p class="au-example">Example book</p>' : V.mine ? '<div class="au-cta"><a class="button button-secondary">My book</a></div>' : ''}${(V.state || V.example || V.mine) ? '' : ''}${(V.ctaLeft && !V.state && !V.example && !V.mine) ? (V.unclaimed ? `<div class="au-cta"><button type="button" class="wlb" aria-pressed="${V.onList?"true":"false"}"><svg viewBox="0 0 24 24" fill="${V.onList?"currentColor":"none"}" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z"/></svg>Wishlist</button></div><p class="au-src">Written from ${esc(V.name.split(" ")[0])}’s 2024 interview with the <u>Veale Institute</u>.</p>` : `<div class="au-cta"><button type="button" class="button button-primary">${V.cta || "Ask to check out"}</button><button type="button" class="sqb" aria-label="Wishlist" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z"/></svg></button></div>`) : ''}</div>`;
    L.insertAdjacentHTML('beforeend', h);
    if (V.dot) { // halftone dots drawn per position: size and colour come from the shape function
      const pl = L.querySelector('.au-plate'); pl.classList.add('has-dots', 'dot-' + V.dot);
      const W = pl.clientWidth, H = pl.clientHeight, S = 7, rmax = 2.1;
      const hex = h => [1,3,5].map(i => parseInt(h.slice(i, i+2), 16));
      const A = hex(V.warm || '#e0925f'), B = hex(V.ink);
      const sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
      const F = {
        foot: (x, y) => [sm(H - 150, H - 10, y), sm(H - 110, H, y)],
        hills: (x, y) => { const e1 = H - 116 + 18 * Math.sin(x / 74 + .6), e2 = H - 58 + 13 * Math.sin(x / 46 + 2.4); const f1 = .8 * sm(e1 - 4, e1 + 46, y), f2 = sm(e2 - 3, e2 + 24, y); return [Math.max(f1, f2), sm(e2 - 6, e2 + 6, y)]; },
        sunrise: (x, y) => { const d = Math.hypot(x - W / 2, y - H - 170); return [1 - sm(250, 350, d), sm(220, 350, d)]; },
        sky: (x, y) => [1 - sm(4, 62, y), 1 - sm(6, 50, y)],
        corners: (x, y) => { const a = Math.hypot(x, H - y), b = Math.hypot(W - x, y); const f = Math.max(1 - sm(30, 200, a), 1 - sm(30, 170, b)); return [f, a < b ? sm(200, 40, a) : 0.15]; },
        sides: (x, y) => { const e = Math.min(x, W - x); return [1 - sm(4, 40, e), y / H]; },
      }[V.dot];
      let c = '';
      for (let y = S / 2; y < H; y += S) for (let x = (Math.round(y / S) % 2) * S / 2 + S / 2; x < W; x += S) {
        const [f, m] = F(x, y); const r = rmax * f; if (r < 0.35) continue;
        const col = A.map((a, i) => Math.round(a + (B[i] - a) * Math.min(1, Math.max(0, m))));
        c += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(2)}" fill="rgb(${col})"/>`;
      }
      pl.insertAdjacentHTML('afterbegin', `<svg class="au-dots-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${c}</svg>`);
    }
    const tabs = R.querySelector('.br-tabs');
    tabs.innerHTML = V.state ? '' : '<button type="button" aria-current="page">Contents</button>' + V.chapters.map((_, i) => `<button type="button">${i+1}</button>`).join('');
    [...R.children].forEach(c => { if (!c.classList.contains('br-head') && !c.classList.contains('br-curl')) c.remove(); });
    R.insertAdjacentHTML('afterbegin', `<img class="bk-band" src="${artSrc}" alt="">`);
    R.insertAdjacentHTML('beforeend', `<div class="bk rv-${V.rv || 1}">${V.state ? '' : (V.editing ? `<div class="bk-tfield${V.focus === 'title' ? ' is-focus' : ''}"><h1 class="bk-title">${esc(V.title)}${V.focus === 'title' ? '<span class="au-caret"></span>' : ''}</h1></div>` : `<h1 class="bk-title${V.title.length > 40 ? ' bk-title-long' : ''}">${esc(V.title)}</h1>`)}
      ${V.state ? '' : `<ol class="bk-toc${V.chapters.length > 5 ? ' bk-many' : ''}">${V.chapters.map((c, i) => `<li><p class="tl"><strong>${esc(c[0])}</strong><b>${i+1}</b></p><span>${esc(c[1])}</span></li>`).join('')}</ol>`}
      ${(V.ctaLeft || V.own) ? '' : `<div class="bk-cta"><button type="button" class="button button-primary">${V.cta || 'Ask to check out'}</button></div>`}</div>`);
    const rb = R.getBoundingClientRect(), tb = tabs.getBoundingClientRect();
    R.style.setProperty('--bk-l', '60px'); R.style.setProperty('--bk-r', Math.round(rb.right - tb.right) + 'px');
    if (false) { // (dropped: kept the scene whole instead) the chapter list ends on the plate's outer rule, so both pages share one bottom line
      const pl = L.querySelector('.au-plate'), toc = R.querySelector('.bk-toc'), rows = [...toc.children];
      const d = pl.getBoundingClientRect().bottom + 8.5 - toc.getBoundingClientRect().bottom;
      if (d > 0) rows.forEach(li => { const cs = getComputedStyle(li); li.style.paddingTop = (parseFloat(cs.paddingTop) + d / rows.length / 2) + 'px'; li.style.paddingBottom = (parseFloat(cs.paddingBottom) + d / rows.length / 2) + 'px'; });
    }
    const cb = (R.querySelector('.bk-cta') || R.querySelector('.bk-toc') || R.querySelector('.br-head')).getBoundingClientRect(); const room = rb.bottom - cb.bottom - 4; const band = R.querySelector('.bk-band');
    if (room < 90) band.remove(); else R.style.setProperty('--foot-h', room + 'px');
    if (V.editing && R.querySelector('.bk-band')) R.insertAdjacentHTML('beforeend', `<button type="button" class="bk-design${V.designHover ? ' is-hover' : ''}" aria-label="Change the design"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M14.5 4.5l5 5L11 18l-5-5z"/><path d="M6 13c-2 0-3 1.5-3 3.5S2 20 2 20s3.5.5 5-1 1.5-3 1.5-3"/></svg>${V.designHover ? '<span class="tipx">Change the design</span>' : ''}</button>`);
    document.activeElement && document.activeElement.blur();
    return true;
  };
})();
