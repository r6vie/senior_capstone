// the text scrolls inside an inner area that ends after its last whole line; the box's own padding sits below it
(() => { const f = document.querySelector('.ch-field'); if (!f || f.querySelector('.ch-scroll')) return;
  const cap = parseFloat(getComputedStyle(f).maxHeight);
  const box = document.createElement('div'); box.className = 'ch-scroll';
  [...f.querySelectorAll('.ch-p')].forEach(p => box.appendChild(p)); f.prepend(box);
  f.style.setProperty('max-height', 'none', 'important');
  const top = box.getBoundingClientRect().top, limit = f.getBoundingClientRect().top + cap - 14;
  let last = 0; const r = document.createRange();
  box.querySelectorAll('.ch-p').forEach(p => { r.selectNodeContents(p); for (const q of r.getClientRects()) if (q.bottom <= limit) last = Math.max(last, q.bottom); });
  box.style.cssText = `max-height:${last - top + 4}px;overflow:hidden`; })();
