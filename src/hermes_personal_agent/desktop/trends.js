(() => {
  const panel = $('#trend-radar');
  const results = $('#trend-results');
  const status = $('#trend-status');
  const scope = $('#trend-region');
  const platform = $('#trend-platform');
  const query = $('#trend-query');
  const refresh = $('#trend-refresh');
  const cache = new Map();
  const expanded = new Set();
  const stamp = new Intl.DateTimeFormat('uz-UZ', {timeZone: 'Asia/Tashkent', day: 'numeric',
    month: 'short', hour: '2-digit', minute: '2-digit', hour12: false});
  let request = 0;
  let countriesAdded = false;

  function element(tag, value, className) {
    const node = document.createElement(tag);
    if (value) node.textContent = value;
    if (className) node.className = className;
    return node;
  }

  function sourceButton(label, url) {
    const button = element('button', label, 'trend-source-link');
    button.type = 'button';
    button.addEventListener('click', async () => {
      try {
        await rpc('trend-open-source', {url});
      } catch (error) {
        toast(error.message, true);
      }
    });
    return button;
  }

  function resultRow(row) {
    const li = element('li', '', 'trend-row');
    const link = sourceButton(row.title, row.url);
    const data = [row.publisher, row.at && stamp.format(new Date(row.at))].filter(Boolean);
    const metric = row.metric || row.note;
    const copy = element('div', '', 'trend-row-copy');
    copy.append(link);
    if (data.length) copy.append(element('small', data.join(' · ')));
    if (metric) li.append(copy, element('span', metric, 'trend-metric'));
    else li.append(copy);
    return li;
  }

  function normalize(value) {
    return value.normalize('NFKC').toLowerCase().replace(/[‘’ʻʼ`]/g, "'");
  }

  function matching(group, term) {
    const current = group.kind === 'news' ? group.rows.filter(row => publishedToday(row.at)) : group.rows;
    return current.filter(row => !term || normalize([row.title, row.publisher, row.metric].filter(Boolean).join(' ')).includes(term));
  }

  function comparison(data, term) {
    const header = element('section', '', 'trend-comparison');
    header.append(element('h3', 'Oqimlar taqqoslanishi'));
    const cells = data.sections.flatMap(area => area.groups
      .filter(group => !platform.value || group.kind === platform.value)
      .map(group => ({area, group, count:matching(group,term).length})));
    const maximum = Math.max(1,...cells.map(item=>item.count));
    const bars = element('div', '', 'trend-bars');
    for (const {area,group,count} of cells) {
      const bar = element('button', '', 'trend-bar');
      bar.type = 'button';
      const fill = element('span', '', 'trend-bar-fill');
      fill.style.width = (100*count/maximum) + '%';
      const track = element('span', '', 'trend-bar-track');
      track.append(fill);
      bar.append(element('span', area.label + ' · ' + group.label), track, element('strong', String(count)));
      bar.addEventListener('click', () => {
        const target = document.getElementById('trend-group-' + area.geo + '-' + group.kind);
        target?.scrollIntoView({block:'start'});
        target?.focus({preventScroll:true});
      });
      bars.append(bar);
    }
    header.append(bars);
    return header;
  }

  function groupView(group, area, term) {
    const items = matching(group,term);
    if (term && !items.length) return null;
    const section = element('section', '', 'trend-group');
    section.id = 'trend-group-' + area.geo + '-' + group.kind;
    section.tabIndex = -1;
    const head = element('header', '', 'trend-group-head');
    head.append(element('h4', group.label));
    if (group.detail) head.append(element('small', group.detail));
    section.append(head);
    if (!items.length) {
      const info = group.sources.every(source => source.error) ? 'Manbaga ulanib bo‘lmadi.' : 'Hozircha natija kelmadi.';
      section.append(element('p', info, 'trend-empty'));
      return section;
    }
    const list = element('ul', '', 'trend-list');
    const count = term || platform.value || area.geo !== 'UZ' && area.geo !== 'world' ? items.length : 5;
    list.append(...items.slice(0, count).map(resultRow));
    section.append(list);
    if (items.length > count) {
      const key = area.geo + ':' + group.kind;
      const more = element('details', '', 'trend-more');
      more.open = expanded.has(key);
      const extra = element('ul', '', 'trend-list');
      extra.append(...items.slice(count).map(resultRow));
      more.append(element('summary', 'Yana ' + (items.length - count) + ' ta'), extra);
      more.addEventListener('toggle', () => {
        if (more.open) expanded.add(key);
        else expanded.delete(key);
      });
      section.append(more);
    }
    return section;
  }

  function externalLinks(links) {
    const section = element('section', '', 'trend-external');
    section.append(element('h3', 'Platformalardagi reytinglar'));
    const list = element('ul');
    for (const [, name, description, url] of links) {
      const item = element('li');
      item.append(sourceButton(name, url), element('small', description + ' · Brauzerda ochiladi'));
      list.append(item);
    }
    section.append(list);
    return section;
  }

  function showSources(data) {
    const list = $('#trend-source-list');
    const sources = data.sections.flatMap(area => area.groups.flatMap(group => group.sources));
    list.replaceChildren(...sources.map(source => {
      const state = source.error ? (source.at ? 'Saqlangan natija' : 'Ulanmadi') : 'Yuklandi';
      const item = element('li');
      item.append(source.url ? sourceButton(source.label, source.url) : element('strong', source.label));
      item.append(element('small', state + (source.at ? ' · ' + stamp.format(new Date(source.at)) : '')));
      return item;
    }));
    return sources;
  }

  function display(data) {
    const term = normalize(query.value.trim());
    const columns = element('div', '', 'trend-columns');
    for (const area of data.sections) {
      const groups = area.groups.filter(group => !platform.value || group.kind === platform.value)
        .map(group => groupView(group, area, term)).filter(Boolean);
      if (!groups.length) continue;
      const column = element('section', '', 'trend-area');
      column.append(element('h3', area.label), ...groups);
      columns.append(column);
    }
    const links = data.links.filter(([kind, name, description]) =>
      (!platform.value || platform.value === kind) && (!term || normalize(name + ' ' + description).includes(term)));
    const content = [];
    if (columns.childElementCount) content.push(comparison(data, term), columns);
    if (!columns.childElementCount && term) content.push(element('p', 'Qidiruvga mos trend topilmadi.', 'trend-empty'));
    if (links.length) content.push(externalLinks(links));
    if (!content.length) content.push(element('p', 'Bu hudud va platforma bo‘yicha oqim mavjud emas.', 'trend-empty'));
    results.replaceChildren(...content);
    const sources = showSources(data);
    const successes = sources.filter(source => !source.error);
    const failures = sources.length - successes.length;
    const updated = successes.map(source => source.at).filter(Boolean).sort().at(-1);
    status.textContent = updated
      ? 'Tekshirildi · ' + stamp.format(new Date(updated)) + (failures ? ' · ' + failures + ' ta manba vaqtincha javob bermadi' : '')
      : 'Manbalar javob bermadi. Yangilab ko‘ring.';
  }

  function visible() {
    return !panel.hidden && state.page === 'live' && !document.hidden && !document.body.classList.contains('floating');
  }

  async function load(force = false) {
    if (!visible()) return;
    const generation = ++request;
    const selected = scope.value;
    const previous = cache.get(selected);
    if (!previous) results.replaceChildren(element('div', '', 'trend-skeleton'));
    else display(previous);
    refresh.disabled = true;
    status.textContent = 'Manbalar tekshirilmoqda…';
    results.setAttribute('aria-busy', 'true');
    try {
      const data = await rpc('trend-radar', {scope: selected, refresh: force});
      if (generation !== request) return;
      if (!countriesAdded) {
        const other = element('optgroup');
        other.label = 'Boshqa mamlakatlar';
        for (const [code, label] of data.regions) if (code !== 'UZ') other.append(new Option(label, code));
        scope.append(other);
        countriesAdded = true;
      }
      cache.set(selected, data);
      display(data);
    } catch (error) {
      if (generation !== request) return;
      status.textContent = error.message;
      if (!previous) results.replaceChildren(element('p', 'Trend radarni yangilab ko‘ring.', 'trend-empty'));
    } finally {
      if (generation === request) {
        refresh.disabled = false;
        results.setAttribute('aria-busy', 'false');
      }
    }
  }

  function useFilter() {
    const data = cache.get(scope.value);
    if (data) display(data);
  }

  scope.addEventListener('change', () => {
    results.scrollTop = 0;
    load();
  });
  platform.addEventListener('change', useFilter);
  query.addEventListener('input', useFilter);
  refresh.addEventListener('click', () => load(true));
  window.addEventListener('atlas-mode', event => {
    panel.hidden = event.detail !== 'trends';
    if (!panel.hidden) load();
  });
  let newsDay = tashkentDay.format(Date.now());
  let nextUpdate = Date.now() + 300000;
  setInterval(() => {
    if (!visible()) return;
    const now = Date.now();
    const today = tashkentDay.format(now);
    if (today !== newsDay) {
      newsDay = today;
      useFilter();
      nextUpdate = 0;
    }
    if (!refresh.disabled && now >= nextUpdate) {
      nextUpdate = now + 300000;
      load();
    }
  }, 1000);
})();
