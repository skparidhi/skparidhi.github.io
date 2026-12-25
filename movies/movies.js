// Reads the films out of the page's own list, then draws one cinema seat for each.
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const calm = matchMedia('(prefers-reduced-motion: reduce)');

  const films = $$('.group li').map((li, i) => ({
    i, li,
    title: $('.t', li).textContent,
    key: fold($('.t', li).textContent),
    href: $('.t', li).href,
    review: $('.rv', li)?.getAttribute('href') || '',
    year: +li.dataset.y,
    r: +li.dataset.r,
    on: true,
    light: 0, vl: 0, size: 1, vs: 0, wake: 0,
  }));
  // Search ignores accents, apostrophes and punctuation: "schindlers list", "wall-e" and "bahubali" all work.
  function fold(s) { return s.normalize('NFD').replace(/[\u0300-\u036f'’‘·]/g, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim(); }
  const stars = r => '★'.repeat(r >> 1) + (r % 2 ? '½' : '');
  const spoken = r => (r ? `${r / 2} out of 5` : 'not rated');

  /* ---------- Seats ---------- */
  const house = $('.house'), seats = $('.seats'), canvas = $('canvas', seats), ctx = canvas.getContext('2d');
  const ramp = [null, ...$$('.bars button').map(b => rgb(b.style.getPropertyValue('--c').trim()))];
  function rgb(h) { return [1, 3, 5].map(k => parseInt(h.slice(k, k + 2), 16)); }
  const NIGHT = [16, 20, 27], WHITE = [255, 252, 244];
  let W = 0, H = 0, perRow = 37, pitch = 20, current = -1, pinned = -1, pointer = null, opened = false, raf = 0, last = 0, dpr = 1;

  function layout() {
    W = seats.clientWidth;
    if (!W) return;
    perRow = W >= 860 ? 37 : W >= 560 ? 29 : 21;
    const rows = Math.ceil(films.length / perRow), aisle = 1.1, wide = W >= 560;
    const front = wide ? 0.72 : 0.84;            // you are sitting at the back, so front rows look smaller
    pitch = W / (perRow + 2 * aisle + 0.6);
    let y = pitch * (wide ? 2.6 : 1.7);
    for (let row = 0; row < rows; row++) {
      const start = row * perRow, n = Math.min(perRow, films.length - start);
      const p = pitch * (front + (1 - front) * (rows > 1 ? row / (rows - 1) : 1));
      for (let c = 0; c < n; c++) {
        const k = c + (perRow - n) / 2;          // a short last row sits in the middle
        const block = k < perRow * 0.25 ? -1 : k >= perRow * 0.75 ? 1 : 0;
        const x = (k - (perRow - 1) / 2 + block * aisle) * p, f = films[start + c];
        f.row = row; f.p = p;
        f.x = W / 2 + x;
        f.y = y - (x / (W / 2)) ** 2 * pitch * (wide ? 1.7 : 0.9);
      }
      y += p * (wide ? 1.06 : 1);
    }
    H = Math.ceil(y + pitch * 0.3);
    dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.height = H + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();                                       // resizing clears the canvas, so repaint in the same frame
    run();
  }

  // Critically damped spring, solved exactly, so it never overshoots and can be redirected mid-move.
  function spring(f, pos, vel, target, dt, response) {
    const w = 2 * Math.PI / response, d = f[pos] - target, e = Math.exp(-w * dt), t = (f[vel] + w * d) * dt;
    f[pos] = target + (d + t) * e;
    f[vel] = (f[vel] - w * t) * e;
    if (Math.abs(f[pos] - target) < 0.002 && Math.abs(f[vel]) < 0.01) { f[pos] = target; f[vel] = 0; return false; }
    return true;
  }

  function frame(now) {
    const dt = Math.min((now - last) / 1000, 1 / 30); last = now;
    let moving = false;
    for (const f of films) {
      const lit = !opened || now < f.wake ? 0 : f.on ? 1 : 0.13;
      if (opened && now < f.wake) moving = true;
      let size = 1;
      if (f.i === current) size = 1.75;
      else if (pointer && f.on && !calm.matches) size = 1 + 0.38 * Math.exp(-(((f.x - pointer.x) ** 2 + (f.y - pointer.y) ** 2) / (pitch * pitch * 2.6)));
      if (calm.matches) { f.light = lit; f.size = size; f.vl = f.vs = 0; continue; }
      if (spring(f, 'light', 'vl', lit, dt, 0.4)) moving = true;
      if (spring(f, 'size', 'vs', size, dt, 0.24)) moving = true;
    }
    draw();
    raf = moving ? requestAnimationFrame(frame) : 0;
  }
  function run() { if (!raf) { last = performance.now() - 16; raf = requestAnimationFrame(frame); } }

  function draw() {
    ctx.clearRect(0, 0, W, H);
    for (const f of films) if (f.i !== current) seat(f);
    if (current >= 0) seat(films[current]);
  }
  function seat(f) {
    const w = f.p * 0.7 * f.size, h = f.p * 0.62 * f.size, x = f.x - w / 2, y = f.y - h / 2, chosen = f.i === current;
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, [w * 0.34, w * 0.34, w * 0.14, w * 0.14]);
    if (chosen) { ctx.shadowColor = f.r ? `rgb(${ramp[f.r]})` : '#9cd0ee'; ctx.shadowBlur = f.p * 1.1; }
    if (f.r || chosen) {
      const to = chosen ? WHITE : ramp[f.r], l = chosen ? 1 : f.light;
      ctx.fillStyle = `rgb(${NIGHT.map((c, k) => Math.round(c + (to[k] - c) * l))})`;
      ctx.fill();
    } else {
      ctx.lineWidth = 1.2;
      ctx.strokeStyle = `rgb(138 147 160 / ${0.15 + 0.75 * f.light})`;
      ctx.stroke();
    }
    ctx.shadowBlur = 0;
  }

  /* ---------- Screen ---------- */
  const idle = $('.idle'), now = $('.now'), out = { title: $('.now .title'), year: $('.now .yr'), st: $('.now .st'), lb: $('.now .lb'), rv: $('.now .mine') };
  function show(i) {
    if (i === current) return;
    current = i;
    const f = films[i];
    idle.hidden = i >= 0; now.hidden = i < 0;
    if (f) {
      out.title.textContent = f.title;
      out.year.textContent = f.year;
      out.st.textContent = f.r ? stars(f.r) : 'Not rated';
      out.st.setAttribute('aria-label', spoken(f.r));
      out.lb.href = f.href;
      out.rv.hidden = !f.review;
      if (f.review) {
        out.rv.href = f.review;
        if (f.review.startsWith('/')) out.rv.removeAttribute('target'); else out.rv.target = '_blank';
      }
      house.style.setProperty('--lamp', f.r ? `rgb(${ramp[f.r]})` : '#64707f');
      seats.setAttribute('aria-valuenow', i + 1);
      seats.setAttribute('aria-valuetext', `${f.title}, ${f.year}, ${spoken(f.r)}`);
    } else {
      house.style.removeProperty('--lamp');
      seats.setAttribute('aria-valuetext', 'No film chosen');
    }
    run();
  }
  function nearest(e) {
    const b = canvas.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
    pointer = { x, y };
    let best = -1, d = (pitch * 3) ** 2;
    for (const f of films) if (f.on) { const q = (f.x - x) ** 2 + (f.y - y) ** 2; if (q < d) { d = q; best = f.i; } }
    return best;
  }
  function pick(e, keep) {
    const i = nearest(e);
    if (i >= 0) { show(i); if (keep) pinned = i; }
    run();
  }
  let before = null;
  seats.addEventListener('pointerdown', e => {
    if (e.button) return;
    before = { current, pinned };
    pick(e, true);
  });
  seats.addEventListener('pointermove', e => pick(e, e.pointerType !== 'mouse' && e.buttons > 0));
  const leave = () => { pointer = null; if (pinned >= 0) show(pinned); run(); };
  seats.addEventListener('pointerleave', leave);
  seats.addEventListener('pointercancel', () => {  // the touch turned out to be a page scroll, so undo it
    pointer = null;
    if (before) { pinned = before.pinned; show(before.current); }
    run();
  });
  seats.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const lit = films.filter(f => f.on);
    if (!lit.length) return;
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: perRow, ArrowUp: -perRow, PageDown: perRow * 3, PageUp: -perRow * 3 }[e.key];
    let to;
    if (e.key === 'Home') to = lit[0];
    else if (e.key === 'End') to = lit.at(-1);
    else if (e.key === 'Enter' && current >= 0) { out.lb.click(); return; }
    else if (step) {
      const want = current < 0 ? 0 : current + step;
      to = step > 0 ? lit.find(f => f.i >= want) || lit.at(-1) : lit.findLast(f => f.i <= want) || lit[0];
    } else return;
    e.preventDefault();
    pinned = to.i; show(to.i);
  });

  $('.surprise').addEventListener('click', () => {
    const lit = films.filter(f => f.on && f.i !== current), good = lit.filter(f => f.r >= 8);
    const from = rating === null && !query && good.length ? good : lit;
    if (!from.length) return;
    pinned = from[Math.floor(Math.random() * from.length)].i;
    show(pinned);
    $('.said').textContent = seats.getAttribute('aria-valuetext');
    const b = $('.screen').getBoundingClientRect();
    if (b.top < 0) $('.screen').scrollIntoView({ block: 'center', behavior: calm.matches ? 'auto' : 'smooth' });
  });

  /* ---------- Filters shared by the seats and the list ---------- */
  const list = $('.films'), bars = $('.bars'), dials = $$('.dial [data-r]'), search = $('.tools input');
  const count = $('.count'), clear = $('.clear'), empty = $('.empty');
  let rating = null, query = '', order = 'year';

  function apply() {
    const words = fold(query).split(' ').filter(Boolean), joined = words.join('');
    let n = 0;
    for (const f of films) {
      f.on = (rating === null || f.r === rating) && (words.every(w => f.key.includes(w) || String(f.year) === w) || f.key.replaceAll(' ', '').includes(joined));
      f.li.hidden = !f.on;
      n += f.on;
    }
    for (const g of $$('.group', list)) g.hidden = !$('li:not([hidden])', g);
    for (const b of dials) b.setAttribute('aria-pressed', +b.dataset.r === rating);
    bars.classList.toggle('on', rating !== null);
    const filtered = rating !== null || query.trim();
    count.textContent = `${n} ${n === 1 ? 'film' : 'films'}` + (rating === null ? '' : rating ? ` rated ${rating / 2}` : ' not rated yet');
    clear.hidden = !filtered;
    empty.hidden = n > 0;
    if (pinned >= 0 && !films[pinned].on) pinned = -1;
    if (current >= 0 && !films[current].on) show(pinned);
    run();
  }
  for (const b of dials) b.addEventListener('click', () => { const r = +b.dataset.r; rating = rating === r ? null : r; apply(); });
  const toTop = () => { if ($('.log').getBoundingClientRect().top < 0) $('.log').scrollIntoView(); };
  search.addEventListener('input', () => { query = search.value; apply(); toTop(); });
  clear.addEventListener('click', () => { rating = null; query = search.value = ''; apply(); count.focus({ preventScroll: true }); });

  const name = new Intl.Collator('en', { numeric: true, ignorePunctuation: true });
  const orders = {
    year: { sort: () => 0, group: f => f.year },
    rating: { sort: (a, b) => b.r - a.r, group: f => f.r },
    title: { sort: (a, b) => name.compare(a.title, b.title), group: f => (/[a-z]/.exec(fold(f.title)[0]) || ['0–9'])[0].toUpperCase() },
  };
  function arrange() {
    const { sort, group } = orders[order], groups = new Map();
    for (const f of [...films].sort(sort)) {
      const k = group(f);
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(f);
    }
    list.replaceChildren(...[...groups].map(([k, fs]) => {
      const s = document.createElement('section'), h = document.createElement('h3'), ul = document.createElement('ul');
      s.className = 'group';
      if (order === 'rating' && k) {
        const st = document.createElement('span');
        st.className = 'st'; st.textContent = stars(k); st.setAttribute('role', 'img'); st.setAttribute('aria-label', spoken(k));
        h.append(st);
      } else h.textContent = order === 'rating' ? 'Not rated' : k;
      for (const f of fs) {
        const a = $('.t', f.li);
        a.textContent = f.title;
        if (order !== 'year') { const y = document.createElement('span'); y.className = 'y'; y.textContent = f.year; a.append(' ', y); }
        ul.append(f.li);
      }
      s.append(h, ul);
      return s;
    }));
    apply();
  }
  for (const b of $$('.sort button')) b.addEventListener('click', () => {
    if (order === b.dataset.by) return;
    order = b.dataset.by;
    for (const o of $$('.sort button')) o.setAttribute('aria-pressed', o === b);
    arrange();
    toTop();
  });

  /* ---------- Start ---------- */
  new ResizeObserver(() => { if (seats.clientWidth !== W) layout(); }).observe(seats);
  (function watchZoom() {                          // stay sharp after zooming or changing monitor
    matchMedia(`(resolution: ${devicePixelRatio}dppx)`).addEventListener('change', () => { layout(); watchZoom(); }, { once: true });
  })();
  seats.setAttribute('aria-valuemax', films.length);
  layout();
  new IntersectionObserver((es, io) => {
    if (!es.some(e => e.isIntersecting)) return;
    io.disconnect();
    opened = true;
    const t = performance.now();
    for (const f of films) f.wake = calm.matches ? 0 : t + f.row * 55;   // the house lights up row by row
    run();
  }, { threshold: 0.15 }).observe(seats);
  apply();
})();
