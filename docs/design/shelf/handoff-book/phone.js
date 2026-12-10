(() => {
  const V = window.__V;
  const esc = s => s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
  const TICK = '<svg viewBox="0 0 13 13" aria-hidden="true"><circle cx="6.5" cy="6.5" r="6.5" fill="var(--ink)"/><path d="M3.6 6.7 5.7 8.7 9.5 4.5" fill="none" stroke="var(--white)" stroke-width="1.7"/></svg>';
  window.__go = () => {
    const D = document.querySelector('.phone-reader'); if (!D) return false;
    D.style.setProperty('--bk-ink', V.ink); D.style.setProperty('--warm', V.warm || '#e0925f');
    const T = D.querySelector('.pr-page-title'), C = D.querySelector('.pr-page-contents'), H = D.querySelector('.pr-page-chapter');
    const art = T.querySelector('.pr-page-art').src;
    T.innerHTML = `<div class="au-e ph-e"><div class="au-plate pv-3"><p class="au-of">The author</p><h2 class="au-name">${esc(V.name)}</h2><p class="au-cwru">${TICK}<span>${esc(V.short)}</span></p><i class="au-rule"></i><p class="au-bio">${esc(V.bio)}</p><div class="au-ask"><h3>Ask me about</h3><ul class="au-chips">${V.topics.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div></div></div>`;
    C.innerHTML = `<img class="ph-band" src="${art}" alt=""><div class="bk rv-3 ph-bk"><h1 class="bk-title">${esc(V.title)}</h1><ol class="bk-toc">${V.chapters.map((c, i) => `<li><p class="tl"><strong>${esc(c[0])}</strong><b>${i+1}</b></p><span>${esc(c[1])}</span></li>`).join('')}</ol></div>`;
    if (H && V.texts) H.innerHTML = `<article class="ph-ch"><p class="ch-k">Chapter 1</p><h2 class="ch-title">${esc(V.chapters[0][0])}</h2>${V.texts[0].split('\n\n').map(p => `<p class="ch-p">${esc(p)}</p>`).join('')}<p class="ch-next"><span>Next</span><strong>${esc(V.chapters[1][0])}</strong><i></i><b>2</b></p></article>`;
    [T, C, H].forEach(s => s && (s.removeAttribute('inert'), s.removeAttribute('aria-hidden')));
    const L = T;
    if (V.dot) { // halftone dots drawn per position: size and colour come from the shape function
      const pl = document.querySelector('.pr-page-title .au-plate'); pl.classList.add('has-dots', 'dot-' + V.dot);
      const W = pl.clientWidth, H = pl.clientHeight, S = 7, rmax = 2.1;
      const hex = h => [1,3,5].map(i => parseInt(h.slice(i, i+2), 16));
      const A = hex(V.warm || '#e0925f'), B = hex(V.ink);
      const sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
      const F = {
        foot: (x, y) => [sm(H - 150, H - 10, y), sm(H - 110, H, y)],
        hills: (x, y) => { const e1 = H - 116 + 18 * Math.sin(x / 74 + .6), e2 = H - 58 + 13 * Math.sin(x / 46 + 2.4); const f1 = .8 * sm(e1 - 4, e1 + 46, y), f2 = sm(e2 - 3, e2 + 24, y); return [Math.max(f1, f2), sm(e2 - 6, e2 + 6, y)]; },
        sunrise: (x, y) => { const d = Math.hypot(x - W / 2, y - H - 40); return [1 - sm(250, 350, d), sm(220, 350, d)]; },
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
    D.querySelector('.pr-track').style.transform = `translate3d(${-100 * (V.page || 0)}%,0,0)`;
    D.querySelectorAll('.pr-marks i').forEach((m, i) => m.toggleAttribute('data-current', i === (V.page || 0)));
    document.activeElement && document.activeElement.blur();
    const ap=D.querySelector('.pr-ask .ask-pair'); if(ap&&!ap.querySelector('.sqb')) ap.insertAdjacentHTML('beforeend','<button type="button" class="sqb" aria-label="Wishlist"><svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.4\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M6 3h12v18l-6-5-6 5z\"/></svg></button>');
    if (V.unclaimed) { const A = D.querySelector('.pr-ask'); A.innerHTML = `<button type="button" class="wlb ph-wlb"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z"/></svg> Wishlist</button>`;
      T.querySelector('.au-plate').insertAdjacentHTML('beforeend', `<p class="au-src">Written from ${esc(V.name.split(' ')[0])}’s 2024 interview with the <u>Veale Institute</u>.</p>`); }
    if (V.scrollEnd) { const pg = D.querySelectorAll('.pr-page')[V.page || 0]; pg.scrollTop = pg.scrollHeight; }
    { const band = C.querySelector('.ph-band'), bk = C.querySelector('.ph-bk');
      if (band && bk) { const over = bk.getBoundingClientRect().bottom - band.getBoundingClientRect().top;
        const start = Math.max(0, over + 12), h = band.getBoundingClientRect().height, fadeLen = 0.42 * h;
        band.style.setProperty('--fade', `linear-gradient(to bottom,transparent 0,transparent ${start}px,#000 ${start + fadeLen}px)`); } }
    if (V.own) { D.querySelector('.pr-ask').remove();
      const cl = D.querySelector('.pr-close'); cl.outerHTML = V.editing ? '<button type="button" class="button button-secondary pr-edit is-on">Done</button>' : '<button type="button" class="button button-secondary pr-edit"><svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor"><path d="M3 17l1-4L14 3l3 3L7 16l-4 1z" stroke-width="2" stroke-linejoin="round"/><path d="M12 5l3 3" stroke-width="2"/></svg> Edit</button>';
      if (V.editing) {
        const bio = T.querySelector('.au-bio'); bio.outerHTML = `<div class="au-field${V.focus === 'bio' ? ' is-focus' : ''}"><p class="au-bio">${esc(V.bio)}${V.focus === 'bio' ? '<span class="au-caret"></span>' : ''}</p></div>`;
        const ul = T.querySelector('.au-chips'); if (ul) { ul.classList.add('au-chips-ed'); ul.querySelectorAll('li').forEach(li => li.insertAdjacentHTML('beforeend', '<button type="button"><svg viewBox="0 0 12 12" width="10" height="10" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" stroke-width="2"/></svg></button>')); if (V.topics.length < 4) ul.insertAdjacentHTML('beforeend', '<li class="au-add"><button type="button">+ Add a topic</button></li>'); }
        const bt = C.querySelector('.bk-title'); bt.outerHTML = `<div class="bk-tfield"><h1 class="bk-title">${esc(V.title)}</h1></div>`;
        if (H) { const ch = V.chapters[0]; H.querySelector('.ph-ch').innerHTML = `<p class="ch-k">Chapter 1</p><div class="bk-tfield ch-tfield"><h2 class="ch-title">${esc(ch[0])}</h2></div><div class="ch-field${V.focus === 'text' ? ' is-focus' : ''}">${V.texts[0].split('\n\n').map(p => `<p class="ch-p">${esc(p)}</p>`).join('')}</div><div class="ch-rm"><button type="button" class="button button-quiet">Remove this chapter</button></div>`; }
      } }
    return true;
  };
})();
