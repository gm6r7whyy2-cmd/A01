(() => {
  const $ = id => document.getElementById(id);
  const login = $('login');
  const workspace = $('workspace');
  const form = $('campaign');
  const notice = $('notice');
  const stateNames = {windows: 'Windows', macos: 'macOS', linux: 'Linux'};
  const time = new Intl.DateTimeFormat('uz-UZ', {dateStyle: 'medium', timeStyle: 'short'});
  let key = '';
  let revision = 0;
  $('zone').textContent = 'Brauzer vaqti  ' + Intl.DateTimeFormat().resolvedOptions().timeZone;

  function node(tag, value, className) {
    const element = document.createElement(tag);
    element.textContent = value ?? '';
    if (className) element.className = className;
    return element;
  }

  async function api(endpoint, body) {
    const options = {headers: {Authorization: 'Bearer ' + key}};
    if (body) {
      options.method = 'POST';
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }
    const response = await fetch('/admin/api/' + endpoint, options);
    if (response.status === 401) throw new Error('Kirish kalitini tekshiring.');
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'Server javob bermadi.');
    return data;
  }

  function localDate(value) {
    const date = new Date(value);
    return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }

  function edit(item) {
    form.reset();
    for (const name of ['id', 'kind', 'title', 'text', 'url', 'platform', 'min_version', 'max_version']) {
      if (item) form.elements[name].value = item[name];
    }
    form.elements.id.value = item?.id || '';
    form.elements.starts_at.value = localDate(item?.starts_at || Date.now());
    form.elements.ends_at.value = localDate(item?.ends_at || Date.now() + 7 * 86400000);
    form.elements.enabled.checked = item ? item.enabled === 1 : true;
    $('editor-title').textContent = item ? 'Xabarni tahrirlash' : 'Yangi xabar yoki reklama';
  }

  function showCampaigns(items) {
    const list = $('campaigns');
    list.replaceChildren();
    if (!items.length) list.append(node('p', 'Kampaniyalar hali yo‘q.', 'muted'));
    const now = Date.now();
    for (const item of items) {
      const card = node('article', '', 'campaign');
      const type = item.kind === 'ad' ? 'Reklama' : 'Xabar';
      let status = 'Faol';
      if (!item.enabled) status = 'O‘chiq';
      else if (Date.parse(item.starts_at) > now) status = 'Rejada';
      else if (Date.parse(item.ends_at) <= now) status = 'Yakunlangan';
      const open = node('button', 'Tahrirlash');
      open.type = 'button';
      open.onclick = () => { edit(item); form.elements.title.focus(); };
      card.append(node('h3', item.title), node('p', item.text),
                  node('p', [type, status, time.format(new Date(item.starts_at)),
                             stateNames[item.platform] || 'Barcha tizimlar'].join(' · '), 'muted'), open);
      list.append(card);
    }
  }

  function showAnalytics(data) {
    const totals = $('totals');
    totals.replaceChildren();
    for (const [field, label] of Object.entries({
      active_day: 'Oxirgi 24 soatda',
      active_month: 'Oxirgi 30 kunda',
      retained: 'Oxirgi 120 kunda',
    })) {
      const row = node('div', '', 'metric');
      row.append(node('strong', String(data.totals[field])), node('span', label));
      totals.append(row);
    }
    const body = $('versions');
    body.replaceChildren();
    for (const item of data.versions) {
      const row = node('tr');
      row.append(node('td', stateNames[item.platform]), node('td', item.version), node('td', String(item.total)));
      body.append(row);
    }
  }

  async function refresh() {
    const request = ++revision;
    const [items, data] = await Promise.all([api('campaigns'), api('analytics')]);
    if (request !== revision) return;
    showCampaigns(items.items);
    showAnalytics(data);
  }

  login.onsubmit = async event => {
    event.preventDefault();
    const submit = login.querySelector('button');
    submit.disabled = true;
    key = $('key').value;
    $('key').value = '';
    try {
      await refresh();
      notice.textContent = '';
      login.hidden = true;
      workspace.hidden = false;
      $('logout').hidden = false;
      edit();
    } catch (error) {
      key = '';
      notice.textContent = error.message;
      $('key').focus();
    } finally { submit.disabled = false; }
  };
  $('logout').onclick = () => {
    revision++;
    key = '';
    workspace.hidden = true;
    $('logout').hidden = true;
    login.hidden = false;
    notice.textContent = '';
    $('key').focus();
  };
  $('new').onclick = () => edit();
  $('refresh').onclick = () => refresh().catch(error => { notice.textContent = error.message; });
  form.onsubmit = async event => {
    event.preventDefault();
    const submit = form.querySelector('button[type=submit]');
    const data = Object.fromEntries(new FormData(form));
    submit.disabled = true;
    try {
      data.starts_at = new Date(data.starts_at).toISOString();
      data.ends_at = new Date(data.ends_at).toISOString();
      data.enabled = form.elements.enabled.checked;
      const result = await api('campaigns', data);
      form.elements.id.value = result.id;
      notice.textContent = 'Saqlandi.';
      await refresh();
    } catch (error) { notice.textContent = error.message; }
    finally { submit.disabled = false; }
  };
})();
