(() => {
  const V = window.__V;
  const esc = s => s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
  // the chapter spread: the book's contents page moves left (with the button and the scene), the chapter reads on the right
  window.__ch = () => {
    const L = document.querySelector('.br-left.br-static'), R = document.querySelector('.br-right.br-static');
    if (!L || !R) return false;
    const n = V.cur, artSrc = L.querySelector('.br-page-art') ? L.querySelector('.br-page-art').src : '';
    [...L.children].forEach(c => { if (!c.classList.contains('br-head')) c.remove(); });
    const head = L.querySelector('.br-head'); [...head.children].forEach(c => { if (!c.classList.contains('br-close')) c.remove(); });
    L.insertAdjacentHTML('afterbegin', `<img class="bk-band" src="${artSrc}" alt="">`);
    L.insertAdjacentHTML('beforeend', `<div class="bk rv-3 bk-left"><h1 class="bk-title">${esc(V.title)}</h1><p class="bk-by">${esc(V.name)}</p>
      <ol class="bk-toc">${V.chapters.map((c, i) => `<li class="${i + 1 === n ? 'cur' : ''}"><p class="tl"><strong>${esc(c[0])}</strong><b>${i+1}</b></p><span>${esc(c[1])}</span></li>`).join('')}</ol>
      ${V.own ? '' : `<div class="bk-cta"><button type="button" class="button button-primary">${V.cta || 'Ask to check out'}</button><button type="button" class="sqb" aria-label="Wishlist"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z"/></svg></button></div>`}</div>`);
    const lb = L.getBoundingClientRect(), cb = (L.querySelector('.bk-cta') || L.querySelector('.bk-toc')).getBoundingClientRect(), room = lb.bottom - cb.bottom - 4;
    const band = L.querySelector('.bk-band'); if (room < 90) band.remove(); else L.style.setProperty('--foot-h', room + 'px');
    const art = R.querySelector('article'); const ch = V.chapters[n - 1];
    art.innerHTML = V.editing ? `<p class="ch-k">Chapter ${n}</p><div class="bk-tfield ch-tfield${V.focus === 'title' ? ' is-focus' : ''}"><h2 class="ch-title">${esc(ch[0])}${V.focus === 'title' ? '<span class="au-caret"></span>' : ''}</h2></div><div class="ch-field${V.focus === 'text' ? ' is-focus' : ''}">${V.texts[n - 1].split('\n\n').map((p, k, all) => `<p class="ch-p">${esc(p)}${V.focus === 'text' && k === all.length - 1 ? '<span class="au-caret"></span>' : ''}</p>`).join('')}</div>${(V.canRemove === false || V.lost) ? '' : V.confirm ? `<div class="ch-rm"><b>Remove this chapter?</b><button type="button" class="button button-quiet">Remove</button><button type="button" class="button button-quiet">Keep it</button></div>` : `<div class="ch-rm"><button type="button" class="button button-quiet">Remove this chapter</button></div>`}${V.lost ? `<p class="message message-error ch-lost" role="alert"><span>!</span><span>That didn’t save. Try again.</span></p>` : ''}` : `<p class="ch-k">Chapter ${n}</p><h2 class="ch-title">${esc(ch[0])}</h2>${V.texts[n - 1].split('\n\n').map(p => `<p class="ch-p">${esc(p)}</p>`).join('')}
      ${n < V.chapters.length ? `<p class="ch-next"><span>Next</span><strong>${esc(V.chapters[n][0])}</strong><i></i><b>${n + 1}</b></p>` : ''}`;
    document.activeElement && document.activeElement.blur();
    return true;
  };
})();
