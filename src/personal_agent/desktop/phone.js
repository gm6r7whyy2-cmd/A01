(() => {
  const select = selector => document.querySelector(selector);
  const form = select('#work-form');
  const pairing = select('#pairing');
  const status = select('#status');
  const result = select('#result');
  const install = select('#install');
  const storageKey = 'a01-phone';
  const legacyStorageKey = 'agentos-phone';
  const pages = {
    chat: {title: 'Suhbat', description: 'Jarvisga savol yoki topshiriq yozing.', label: 'Xabaringiz',
      placeholder: 'Bugun nimalarga e’tibor beray?', action: 'Yuborish'},
    search: {title: 'Xotira', description: 'Kompyuteringizdagi bilimlar orasidan qidiring.', label: 'Qidiruv so‘zi',
      placeholder: 'Masalan, uchrashuv qaydlari', action: 'Qidirish'},
    news: {title: 'Yangiliklar', description: 'Manbasi bilan berilgan so‘nggi xabarlar.'},
  };
  const drafts = {chat: '', search: ''};
  const outputs = {};
  const busy = new Set();
  let tab = 'chat';
  let deferredInstall;
  let token = '';
  try { token = localStorage.getItem(storageKey) || localStorage.getItem(legacyStorageKey) || ''; } catch {}

  function connection(text, state) {
    status.textContent = text;
    status.dataset.state = state;
  }

  function storeToken(value) {
    token = value;
    try {
      localStorage.removeItem(legacyStorageKey);
      if (value) localStorage.setItem(storageKey, value);
      else localStorage.removeItem(storageKey);
    } catch {}
  }

  async function request(action, data = {}) {
    const headers = {'Content-Type': 'application/json'};
    if (token && action !== 'link') headers.Authorization = 'Bearer ' + token;
    let response;
    try {
      response = await fetch('/phone/' + action, {method: 'POST', headers, cache: 'no-store', body: JSON.stringify(data)});
    } catch {
      throw new Error('Kompyuterga ulanib bo‘lmadi. Yordamchini va internet ulanishini tekshiring.');
    }
    if (response.status === 401) {
      if (action !== 'link') storeToken('');
      throw new Error('Ulanish muddati tugagan. Kompyuterdan yangi QR kod oling.');
    }
    const payload = (response.headers.get('Content-Type') || '').includes('application/json') ? await response.json() : {};
    if (!response.ok) throw new Error(payload.text || 'So‘rov bajarilmadi. Qayta urinib ko‘ring.');
    return payload;
  }

  function element(tag, value) {
    const node = document.createElement(tag);
    node.textContent = value;
    return node;
  }

  function article(row) {
    const item = element('article', '');
    item.append(element('h3', row.title), element('p', [row.source, row.at].filter(Boolean).join(' · ')));
    if (/^https?:\/\//i.test(row.url || '')) {
      const link = element('a', 'Manbani ochish');
      link.href = row.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      item.append(link);
    }
    return item;
  }

  function renderResult() {
    const output = outputs[tab];
    result.replaceChildren();
    result.hidden = !output;
    if (!output) return;
    result.dataset.state = output.state;
    if (output.articles?.length) {
      result.append(...output.articles.map(article));
      return;
    }
    const node = element('p', output.text || 'Bugungi yangilik topilmadi.');
    node.className = 'reply';
    result.append(node);
  }

  function render() {
    const page = pages[tab];
    select('#view-title').textContent = page.title;
    select('#view-description').textContent = page.description;
    for (const button of document.querySelectorAll('[data-tab]')) {
      button.setAttribute('aria-pressed', String(button.dataset.tab === tab));
    }
    form.hidden = tab === 'news';
    if (!form.hidden) {
      select('#projects').hidden = tab !== 'chat';
      select('#text-label').textContent = page.label;
      form.elements.text.placeholder = page.placeholder;
      form.elements.text.value = drafts[tab];
      const button = form.querySelector('button');
      button.textContent = page.action;
      button.disabled = busy.has(tab);
    }
    renderResult();
  }

  async function run(action, params) {
    if (busy.has(action)) return;
    busy.add(action);
    outputs[action] = {state: 'loading', text: action === 'news' ? 'Yangiliklar yuklanmoqda…' : 'Javob tayyorlanmoqda…'};
    if (tab === action) render();
    try {
      const payload = await request(action, params);
      outputs[action] = {state: 'ready', articles: payload.articles, text: payload.text};
    } catch (error) {
      outputs[action] = {state: 'error', text: error.message};
      if (!token) showPairing(error.message);
    } finally {
      busy.delete(action);
      if (tab === action) render();
    }
  }

  function showPairing(message) {
    connection(message, 'error');
    select('#workspace').hidden = true;
    pairing.hidden = false;
  }

  async function connect(ticket = '') {
    connection('Kompyuter tekshirilmoqda…', 'loading');
    if (ticket) storeToken((await request('link', {ticket})).token);
    if (!token) throw new Error('QR kod orqali kompyuteringizni ulang.');
    const {projects} = await request('status');
    const project = form.elements.project;
    project.replaceChildren(new Option('Jarvis', ''), ...projects.map(row => new Option(row.name, row.id)));
    connection('Kompyuterga ulandi', 'ready');
    pairing.hidden = true;
    select('#workspace').hidden = false;
    render();
  }

  for (const button of document.querySelectorAll('[data-tab]')) {
    button.addEventListener('click', () => {
      tab = button.dataset.tab;
      render();
      if (tab === 'news' && outputs.news?.state !== 'ready') void run('news');
    });
  }

  form.elements.text.addEventListener('input', () => { drafts[tab] = form.elements.text.value; });
  form.addEventListener('submit', event => {
    event.preventDefault();
    const data = {text: drafts[tab].trim()};
    if (tab === 'chat') data.project = form.elements.project.value;
    if (data.text) void run(tab, data);
  });

  select('#pair-form').addEventListener('submit', async event => {
    event.preventDefault();
    const button = event.currentTarget.querySelector('button');
    button.disabled = true;
    try {
      const url = new URL(select('#pair-link').value);
      if (url.origin !== location.origin || url.pathname !== '/pair' || !url.hash.slice(1)) {
        throw new Error('Shu kompyuter uchun chiqarilgan to‘liq QR havolasini kiriting.');
      }
      await connect(url.hash.slice(1));
      select('#pair-link').value = '';
    } catch (error) { showPairing(error.message); }
    finally { button.disabled = false; }
  });

  function installState() {
    install.hidden = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  }
  installState();
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    deferredInstall = event;
  });
  window.addEventListener('appinstalled', () => { install.hidden = true; });
  install.addEventListener('click', async () => {
    if (deferredInstall) {
      const prompt = deferredInstall;
      deferredInstall = null;
      await prompt.prompt();
      return;
    }
    const guide = select('#install-guide');
    const ios = /iPhone|iPad|iPod/i.test(navigator.userAgent) ||
      (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    guide.textContent = ios
      ? 'Safari’da «Ulashish» → «Bosh ekranga qo‘shish»ni tanlang.'
      : 'Brauzer menyusidan «Ilovani o‘rnatish» yoki «Bosh ekranga qo‘shish»ni tanlang.';
    guide.hidden = !guide.hidden;
  });

  function connectFromAddress() {
    const ticket = location.hash.slice(1);
    if (ticket) history.replaceState(null, '', location.pathname);
    connect(ticket).catch(error => showPairing(error.message));
  }
  window.addEventListener('hashchange', () => {
    if (location.hash) connectFromAddress();
  });
  connectFromAddress();
  if (isSecureContext && 'serviceWorker' in navigator) {
    navigator.serviceWorker.register('/phone-sw.js').catch(() => {});
  }
})();
