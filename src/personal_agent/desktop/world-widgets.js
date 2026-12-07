(() => {
  const studio = document.querySelector('#studio');
  const grid = document.querySelector('#world-widget-grid');
  const dialog = document.querySelector('#world-widget-dialog');
  const form = document.querySelector('#world-widget-form');
  const setupStatus = document.querySelector('#world-widget-form-status');
  const panelStatus = document.querySelector('#world-widget-status');
  const layout = document.querySelector('#world-widget-layout');
  const visibility = document.querySelector('#world-widget-visibility');
  const remove = document.querySelector('#world-widget-remove');
  const add = document.querySelector('#world-widget-add');
  const liveKinds = new Set(['feed', 'json', 'web', 'instagram']);
  const sections = {news: studio.querySelector('.os-news'), world: studio.querySelector('.live-stage')};
  const cards = new Map();
  const hints = {
    link: 'Panel brauzerda ochiladi. Hisobga o‘sha saytning o‘zida kiring.',
    embed: 'Sayt ichki ko‘rinishga ruxsat bersa shu kartada ochiladi. Shaxsiy panel uchun brauzerdan ham foydalanishingiz mumkin.',
    web: 'Server qaytaradigan ochiq sahifadan h1, #total yoki .price kabi elementdagi matnni oling.',
    feed: 'Saytning ochiq RSS yoki Atom manzilini kiriting.',
    json: 'Ochiq JSON havolasini kiriting. Alohida qiymat uchun data.total kabi maydon yozing.',
    instagram: 'A01’ga ulangan professional Instagram hisobidan profil va tahlil ko‘rsatkichlari olinadi.',
  };
  let activeEdit = null;
  let lastLoad = 0;
  let loading = false;
  let saving = false;
  let started = false;
  let generation = 0;
  const call = (op, data) => rpc('world-widgets-' + op, data);

  function status(element, text = '') {
    element.textContent = text;
    element.hidden = !text;
  }

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function button(text, action) {
    const node = element('button', text, 'atlas-action');
    node.type = 'button';
    node.addEventListener('click', action);
    return node;
  }

  function open(url) {
    call('open', {url}).catch(error => status(panelStatus, error.message));
  }

  function formOptions() {
    const kind = form.elements.kind.value;
    form.elements.url.required = kind !== 'instagram';
    document.querySelector('#world-widget-url-field').hidden = kind === 'instagram';
    document.querySelector('#world-widget-json-field').hidden = !['json', 'web'].includes(kind);
    document.querySelector('#world-widget-field-label').textContent = kind === 'web' ? 'Sahifa elementi' : 'JSON maydoni';
    form.elements.field.placeholder = kind === 'web' ? '.price' : 'data.total';
    form.elements.field.required = kind === 'web';
    document.querySelector('#world-widget-interval-field').hidden = !liveKinds.has(kind);
    document.querySelector('#world-widget-help').textContent = hints[kind];
  }

  function edit(row) {
    activeEdit = row?.id || null;
    form.reset();
    if (row) for (const name of ['kind', 'title', 'url', 'field', 'size', 'interval']) {
      if (row[name] !== undefined) form.elements[name].value = row[name];
    }
    remove.hidden = !activeEdit;
    document.querySelector('#world-widget-form-title').textContent = row ? 'Vidjetni tahrirlash' : 'Vidjet qo‘shish';
    status(setupStatus);
    formOptions();
    dialog.showModal();
    form.elements.title.focus();
  }

  function showRows(target, rows) {
    target.replaceChildren();
    if (!rows.length) {
      target.append(element('p', 'Manba hozircha ma’lumot qaytarmadi.'));
      return;
    }
    const table = element('ul', '', 'world-widget-values');
    for (const row of rows) {
      const item = element('li');
      if (row.url) item.append(button(row.label, () => open(row.url)));
      else item.append(element('span', row.label));
      if (row.value !== undefined) item.append(element('strong', row.value === null ? 'Mavjud emas' : String(row.value)));
      table.append(item);
    }
    target.append(table);
  }

  async function refresh(card, force = false) {
    if (card.loading || (!force && Date.now() < card.due)) return;
    card.loading = true;
    card.due = Date.now() + card.row.interval * 1000;
    if (!card.fetched) status(card.note, 'Yuklanmoqda…');
    try {
      const result = await call('read', {id: card.row.id});
      if (cards.get(card.row.id) !== card) return;
      showRows(card.body, result.rows);
      card.fetched = result.fetched_at;
      status(card.note, 'Yangilangan vaqt  ' + formatTime(new Date(card.fetched * 1000)));
    } catch (error) {
      status(card.note, error.message + (card.fetched ? ' Oxirgi olingan ma’lumot ko‘rsatilmoqda.' : ''));
    } finally {
      card.loading = false;
    }
  }

  function makeCard(row) {
    const node = element('article', '', 'instrument world-widget-card');
    node.dataset.size = row.size;
    const head = element('header', '', 'world-widget-card-head');
    head.append(element('h3', row.title));
    const tools = element('div', '', 'world-widget-actions');
    const up = button('Yuqoriga', () => update('move', {id: row.id, direction: 'up'}));
    const down = button('Pastga', () => update('move', {id: row.id, direction: 'down'}));
    tools.append(up, down, button('Tahrirlash', () => edit(row)));
    head.append(tools);
    const body = element('div', '', 'world-widget-body');
    const note = element('small', '', 'world-widget-note');
    const card = {row, node, body, note, up, down, due: 0};
    if (row.kind === 'embed') {
      const frame = element('iframe');
      frame.title = row.title;
      frame.loading = 'lazy';
      frame.referrerPolicy = 'no-referrer';
      frame.setAttribute('sandbox', '');
      frame.src = row.url;
      body.append(frame);
    }
    if (row.url) tools.append(button('Brauzerda ochish', () => open(row.url)));
    if (liveKinds.has(row.kind)) tools.append(button('Yangilash', () => refresh(card, true)));
    node.append(head, body, note);
    return card;
  }

  function render(result) {
    for (const [key, section] of Object.entries(sections)) {
      const visible = !result.hidden.includes(key);
      section.classList.toggle('world-section-hidden', !visible);
      visibility.querySelector('[data-world-section="' + key + '"]').checked = visible;
    }
    const valid = new Set(result.widgets.map(row => row.id));
    for (const [key, card] of cards) {
      if (!valid.has(key)) {
        card.node.remove();
        cards.delete(key);
      }
    }
    result.widgets.forEach((row, index) => {
      let card = cards.get(row.id);
      if (!card || JSON.stringify(row) !== JSON.stringify(card.row)) {
        card?.node.remove();
        card = makeCard(row);
        cards.set(row.id, card);
      }
      card.up.disabled = index === 0;
      card.down.disabled = index === result.widgets.length - 1;
      if (grid.children[index] !== card.node) grid.insertBefore(card.node, grid.children[index] || null);
    });
  }

  async function update(operation, data) {
    const requested = generation;
    try {
      const result = await call(operation, data);
      if (generation !== requested) return false;
      render(result);
      status(panelStatus);
      return true;
    } catch (error) {
      status(dialog.open ? setupStatus : panelStatus, error.message);
      return false;
    }
  }

  async function tick(force = false) {
    if (studio.hidden || document.hidden || loading) return;
    loading = true;
    const requested = generation;
    try {
      if (force || Date.now() > lastLoad + 15000) {
        const result = await call('list');
        if (generation !== requested) return;
        render(result);
        lastLoad = Date.now();
        status(panelStatus);
      }
      const due = [...cards.values()].filter(card => liveKinds.has(card.row.kind) && Date.now() >= card.due);
      await Promise.all(due.slice(0, 4).map(card => refresh(card)));
    } catch (error) {
      status(panelStatus, error.message);
    } finally {
      loading = false;
      if (generation !== requested) tick(true);
    }
  }

  layout.addEventListener('click', () => {
    visibility.hidden = !visibility.hidden;
    layout.setAttribute('aria-expanded', String(!visibility.hidden));
  });
  visibility.addEventListener('change', async event => {
    const input = event.target;
    if (!input.dataset.worldSection) return;
    if (!await update('visibility', {id: input.dataset.worldSection, visible: input.checked})) input.checked = !input.checked;
  });
  form.elements.kind.addEventListener('change', formOptions);
  add.addEventListener('click', () => edit());
  document.querySelector('#world-widget-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => add.focus());
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (saving) return;
    saving = true;
    const data = Object.fromEntries(new FormData(form));
    data.interval = Number(data.interval);
    if (activeEdit) data.id = activeEdit;
    try {
      if (await update('save', data)) {
        dialog.close();
        tick(true);
      }
    } finally { saving = false; }
  });
  remove.addEventListener('click', async () => {
    if (!saving && await update('remove', {id: activeEdit})) dialog.close();
  });

  function start() {
    if (started) return;
    started = true;
    tick(true);
    new MutationObserver(() => tick(true)).observe(studio, {attributes: true, attributeFilter: ['hidden']});
    document.addEventListener('visibilitychange', () => tick(true));
    addEventListener('a01-environment-change', () => {
      generation++;
      for (const card of cards.values()) card.node.remove();
      cards.clear();
      lastLoad = 0;
      tick(true);
    });
    setInterval(tick, 5000);
  }
  addEventListener('pywebviewready', start);
  if (window.pywebview?.api) start();
})();
