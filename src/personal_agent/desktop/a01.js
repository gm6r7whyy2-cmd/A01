let selectedProject = '',
  projectOutput = '',
  projectRunning = false;
function projectPage() {
  const rows = snap()?.projects || [],
    p = rows.find((row) => row.id === selectedProject) || {};
  const list = rows
    .map(
      (r) =>
        `<button type="button" data-project="${esc(r.id)}" class="project-item ${p.id === r.id ? 'picked' : ''}">${icon('layers')}<span><strong>${esc(r.name)}</strong><small>${esc(r.path)}</small></span></button>`,
    )
    .join('');
  return `<div class="project-grid"><aside class="panel"><header class="panel-head"><h2>Papkalar</h2><button type="button" class="button small" data-os="new" title="Loyiha qo‘shish" aria-label="Loyiha qo‘shish">${icon('plus')}</button></header><div class="panel-body">${list || '<p class="subtle-note">Saqlangan loyiha yo‘q.</p>'}</div></aside><div>
  ${p.id ? '<button type="button" class="button" data-os="edit">Loyihani tahrirlash</button>' : '<p class="panel panel-body">Loyihani tanlang yoki + tugmasini bosing.</p>'}
  ${p.id ? `<form class="panel panel-body os-form" id="project-work"><h2>Loyiha bilan ishlash</h2><label>Topshiriq<textarea name="text" required maxlength="8000"></textarea></label><div class="actions"><button class="button primary" ${projectRunning ? 'disabled' : ''}>${projectRunning ? 'Bajarilmoqda…' : 'Agentga yuborish'}</button><button type="button" class="button" data-os="claude-project">Claude Code’da ochish</button></div><pre class="os-answer" role="status">${esc(projectOutput)}</pre></form>` : ''}</div></div>`;
}
function projectForm(p = {}) {
  return `<form class="panel panel-body os-form" id="project-config"><h2>${esc(p.name || 'Yangi loyiha')}</h2>
  <label>${state.env === 'server' ? 'Serverdagi papka' : 'Papka manzili'}<div class="os-path"><input name="path" required value="${esc(p.path || '')}" placeholder="${state.env === 'server' ? '/home/ubuntu/loyiha' : 'Loyiha papkasining to‘liq manzili'}">${state.env === 'local' ? '<button class="button" data-os="pick" type="button">Tanlash</button>' : ''}</div></label>
  <label>Loyiha konteksti<textarea name="context" maxlength="16000" placeholder="Loyiha nima uchun yaratilgan?">${esc(p.context || '')}</textarea></label>
  <label>Agent uchun ko‘rsatmalar<textarea name="instructions" maxlength="16000" placeholder="Qaysi fayl va qoidalarga amal qilish kerak?">${esc(p.instructions || '')}</textarea></label>
  <button class="button primary">Loyihani saqlash</button></form>`;
}
const desktopConnections = {
  ai: ['AI hisobi', 'Suhbat va topshiriqlar'],
  voice: ['Ovoz', 'Jonli suhbat va ovozli xabarlar'],
  permissions: ['Kompyuter ruxsatlari', 'Mikrofon, ekran va boshqaruv'],
  telegram: ['Telegram akkaunt', 'Xabarlar va qo‘ng‘iroqlar'],
  bot: ['Telegram bot', 'Bot orqali topshiriqlar'],
  accounts: ['Google', 'Gmail, Calendar va Sheets'],
  instagram: ['Instagram studiyasi', 'Nashr, izohlar, tahlil va montaj'],
  server: ['Server', 'Kompyuter o‘chiq bo‘lsa ham yordamchi ishlaydi'],
};
const coreConnections = ['ai', 'voice', 'permissions', 'telegram', 'bot', 'instagram'];

function setupStateMarker(name) {
  return `<span class="setup-connection-state" data-state="loading">
    <span class="setup-state-mark" aria-hidden="true">
      <span data-icon="ready">${icon('check')}</span>
      <span data-icon="attention">${icon('alert')}</span>
      <span data-icon="loading">${icon('clock')}</span>
    </span>
    <span data-setup-state="${name}">Tekshirilmoqda</span>
  </span>`;
}

function desktopConnectionRows(names, shortcut = false) {
  const route = shortcut ? 'data-desktop-connection' : 'data-setup-view';
  return `<ul class="setup-connections${shortcut ? ' setup-connections-compact' : ''}">${names.map(name => {
    const [title, description] = desktopConnections[name];
    return `<li><button type="button" class="setup-connection" ${route}="${name}">
      <span class="setup-connection-copy"><strong>${title}</strong>
        ${shortcut ? '' : '<small>' + description + '</small>'}<small data-setup-detail></small>
      </span>${setupStateMarker(name)}<span class="setup-connection-arrow">${icon('chevron')}</span>
    </button></li>`;
  }).join('')}</ul>`;
}

function settingsConnections() {
  if (state.env !== 'local') return '';
  return `<section class="panel settings-panel" aria-labelledby="settings-connections">
    <header class="panel-head"><h2 id="settings-connections">Ulanishlar</h2></header>
    ${desktopConnectionRows(coreConnections, true)}
    <div class="settings-service">
      <button type="button" class="button" data-os="setup-connections">Barcha ulanishlar ${icon('arrow')}</button>
    </div>
    <details class="settings-service settings-disclosure" id="settings-extra-connections">
      <summary>Qo‘shimcha vositalar ${icon('down')}</summary>
    <div class="settings-service">
      <h3>Android va iPhone</h3>
      <div class="settings-actions">
        <button type="button" class="button" data-os="phone">QR orqali ulash</button>
        <button type="button" class="button" data-os="unlink">Telefonlarni uzish</button>
      </div>
    </div>
    <div class="settings-service">
      <h3>Hindsight xotirasi</h3>
      <p id="settings-hindsight-status" role="status"></p>
      <div class="settings-actions"><button type="button" class="button" data-os="hindsight">Indeksni yangilash</button></div>
    </div>
    <details class="settings-service settings-disclosure" id="settings-vision">
      <summary id="settings-vision-summary">Rasm orqali qidiruv ${icon('down')}</summary>
      <form id="vision-settings" class="os-form">
        <label>Google Cloud Vision API kaliti<input name="key" type="password" required autocomplete="off"></label>
        <button type="submit" class="button">Kalitni saqlash</button>
        <p role="status"></p>
      </form>
    </details>
    <div class="settings-service">
      <button type="button" class="button" data-os="claude">Claude Code’ni ochish</button>
    </div>
    </details>
  </section>`;
}

function updateHindsightStatus() {
  const status = $('#settings-hindsight-status');
  if (!status) return;
  const phase = {
    off: 'Ulanmagan', starting: 'Komponentlar tayyorlanmoqda', indexing: 'Bilimlar indekslanmoqda',
    ready: 'Tayyor', retry: 'Ulanish qayta tekshiriladi',
  };
  const h = snap()?.hindsight || {};
  const text = `${phase[h.phase] || 'Tekshirilmoqda'} · ${Number(h.indexed || 0)} ta manba indekslangan`;
  if (status.textContent !== text) status.textContent = text;
}
document.addEventListener('click', async (event) => {
  const row = event.target.closest('[data-project]'),
    b = event.target.closest('[data-os]');
  if (row && !projectRunning) {
    selectedProject = row.dataset.project;
    projectOutput = '';
    markupCache.delete($('#page'));
    $('#page').dataset.view = '';
    render();
    return;
  }
  if (!b) return;
  try {
    const op = b.dataset.os;
    if (op === 'new' || op === 'edit') {
      const row = op === 'edit' ? snap()?.projects?.find(p => p.id === selectedProject) : null;
      openWorkspace(row ? 'Loyihani tahrirlash' : 'Loyiha qo‘shish', projectForm(row || {}));
      return;
    }
    if (op === 'pick') {
      const r = await rpc('project-choose');
      if (r.path) $('#project-config [name=path]').value = r.path;
      return;
    }
    if (op === 'provider') {
      window.dispatchEvent(new Event('setup-ai-account'));
      return;
    }
    if (op === 'setup-connections') {
      window.dispatchEvent(new Event('setup-connections'));
      return;
    }
    if (op === 'claude' || op === 'claude-project') {
      const r = await rpc('claude-open', op === 'claude-project' ? { id: selectedProject } : {});
      if (r.message) toast(r.message);
      return;
    }
    if (op === 'hindsight') {
      await rpc('hindsight-enable');
      toast('Hindsight ishga tushirilmoqda.');
      return;
    }
    if (op === 'telegram-account' || op === 'telegram-bot') {
      window.dispatchEvent(new Event('setup-' + op));
      return;
    }
    if (op === 'phone' || op === 'unlink') {
      if (op === 'phone') { openPhoneSetup(); return; }
      b.disabled = true;
      if (op === 'unlink' && !await confirmAction('Telefon ulanishini uzish', 'Juftlangan telefonlar qayta QR skanerlashi kerak bo‘ladi.')) return;
      await rpc('phone-unlink');
      toast('Telefonlar uzildi.');
    }
  } catch (error) {
    toast(error.message, true);
  } finally {
    b.disabled = false;
  }
});
document.addEventListener('submit', async (event) => {
  const form = event.target;
  if (form.id === 'vision-settings') {
    event.preventDefault();
    const field = form.elements.key;
    const status = form.querySelector('[role=status]');
    try {
      await rpc('public-vision-key', {key:field.value});
      status.textContent = 'Kalit saqlandi.';
    } catch (error) { status.textContent = error.message; }
    finally { field.value = ''; }
    return;
  }
  if (!['project-config', 'project-work'].includes(form.id)) return;
  event.preventDefault();
  const values = Object.fromEntries(new FormData(form));
  const b = form.querySelector('button[type=submit],button.primary');
  if (b.disabled) return;
  b.disabled = true;
  try {
    if (form.id === 'project-config') {
      const r = await rpc('project-save', values);
      selectedProject = r.id;
      const profile = snap();
      if (profile) profile.projects = [...(profile.projects || []).filter(p => p.id !== r.id), r];
      $('#workspace-dialog').close();
      await poll();
      toast('Loyiha saqlandi.');
    } else {
      projectRunning = true;
      projectOutput = 'Agent loyiha papkasida ishlayapti…';
      form.querySelector('pre').textContent = projectOutput;
      const r = await rpc('project-work', { id: selectedProject, text: values.text });
      projectOutput = r.text || r.error || 'Javob kelmadi.';
    }
  } catch (e) {
    projectOutput = e.message;
    toast(e.message, true);
  } finally {
    projectRunning = false;
    b.disabled = false;
    $('#page').dataset.view = '';
    render();
  }
});
