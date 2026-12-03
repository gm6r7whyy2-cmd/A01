let selectedProject = '',
  projectOutput = '',
  projectRunning = false;
function projectPage() {
  if (state.env !== 'local')
    return '<section class="panel panel-body">Loyihalar uchun Shu kompyuter muhitini tanlang.</section>';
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
  <label>Papka manzili<div class="os-path"><input name="path" required value="${esc(p.path || '')}" placeholder="Loyiha papkasining to‘liq manzili"><button class="button" data-os="pick" type="button">Tanlash</button></div></label>
  <label>Loyiha konteksti<textarea name="context" maxlength="16000" placeholder="Loyiha nima uchun yaratilgan?">${esc(p.context || '')}</textarea></label>
  <label>Agent uchun ko‘rsatmalar<textarea name="instructions" maxlength="16000" placeholder="Qaysi fayl va qoidalarga amal qilish kerak?">${esc(p.instructions || '')}</textarea></label>
  <button class="button primary">Loyihani saqlash</button></form>`;
}
function agentSettings() {
  if (state.env !== 'local')
    return '<div class="os-links"><a href="#calls">Telegram qo‘ng‘iroqlari</a><a href="#logs">Faoliyat jurnali</a><a href="#calendar">Kalendar</a></div>';
  const phase = {
    off: 'Ulanmagan',
    starting: 'Komponentlar tayyorlanmoqda',
    indexing: 'Bilimlar indekslanmoqda',
    ready: 'Tayyor',
    retry: 'Ulanish qayta tekshiriladi',
  };
  const h = snap()?.hindsight || {};
  return `<div class="os-settings"><section class="panel panel-body"><h2>AI hisobi</h2><p>ChatGPT obunasi, Claude API yoki OpenRouter orqali agentni ulang. Claude obunasi rasmiy Claude Code oynasida ishlaydi.</p><div class="actions"><button class="button primary" data-os="provider">AI hisobini almashtirish</button><button class="button" data-os="claude">Claude Code</button></div></section>
  <section class="panel panel-body"><h2>Hindsight xotirasi</h2><p>${esc(phase[h.phase] || 'Tekshirilmoqda')} · ${Number(h.indexed || 0)} ta manba indekslangan</p><button class="button" data-os="hindsight">Indeksni yangilash</button></section>
  <section class="panel panel-body"><h2>Telegram</h2><div class="actions"><button class="button" data-os="telegram-account">Telegram akkauntini ulash</button><button class="button" data-os="telegram-bot">Telegram botini ulash</button></div></section>
  <section class="panel panel-body"><h2>Android va iPhone</h2><div class="actions"><button class="button" data-os="phone">QR orqali ulash</button><button class="button" data-os="unlink">Telefonlarni uzish</button></div></section>
  <section class="panel panel-body"><h2>Rasm orqali qidiruv</h2><form id="vision-settings" class="os-form"><label>Google Cloud Vision API kaliti<input name="key" type="password" required autocomplete="off"></label><button type="submit" class="button">Kalitni saqlash</button><p role="status"></p></form></section></div>
  <div class="os-links"><a href="#calls">Telegram qo‘ng‘iroqlari</a><a href="#logs">Faoliyat jurnali</a><a href="#calendar">Kalendar</a></div>`;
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
