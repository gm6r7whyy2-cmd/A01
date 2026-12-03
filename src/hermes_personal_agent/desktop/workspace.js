const workspaceDialog = $('#workspace-dialog');
const workspaceBody = $('#workspace-dialog-body');
let workbench = null;

function openWorkspace(title, html) {
  $('#workspace-dialog-title').textContent = title;
  workspaceBody.innerHTML = html;
  if (!workspaceDialog.open) workspaceDialog.showModal();
}
workspaceDialog.querySelector('[data-close-workspace]').onclick = () => workspaceDialog.close();
workspaceDialog.addEventListener('close', () => {
  if (!workspaceDialog.open) { workspaceBody.replaceChildren(); activePanel=''; ++catalogRequest; }
});

const connectionDialog = $('#agent-connection-dialog');
$('#agent-connections').onclick = () => connectionDialog.showModal();
$('#agent-connections-close').onclick = () => connectionDialog.close();

function openPhoneSetup() {
  openWorkspace('Android va iPhone', '<div class="phone-pair">' +
    '<p>QR kodni telefon kamerasi bilan skanerlang. AgentOS ochilgach, <strong>Bosh ekranga qo‘shish</strong> tugmasidan foydalaning.</p>' +
    '<p>QR kod bir marta ishlaydi va 5 daqiqa amal qiladi.</p>' +
    '<img alt="Android yoki iPhone ulash uchun QR kod" hidden>' +
    '<div class="actions"><button type="button" class="button primary" data-generate-qr>QR kod yaratish</button>' +
    '<button type="button" class="button" data-copy-phone hidden>Havolani nusxalash</button></div>' +
    '<input type="url" aria-label="Ulanish havolasi" readonly hidden><p role="status"></p></div>');
}
async function generatePhoneQR(button) {
  button.disabled = true;
  const status = workspaceBody.querySelector('[role=status]');
  status.textContent = 'HTTPS ulanishi tayyorlanmoqda…';
  try {
    const result = await rpc('phone-pair');
    if (!button.isConnected || !workspaceDialog.open) return;
    const image = workspaceBody.querySelector('.phone-pair img');
    image.src = 'data:image/png;base64,' + result.qr;
    image.hidden = false;
    const copy = workspaceBody.querySelector('[data-copy-phone]');
    const field = workspaceBody.querySelector('.phone-pair input');
    field.value = result.url;
    field.hidden = true;
    copy.hidden = !result.url;
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(field.value);
        status.textContent = 'Ulanish havolasi nusxalandi.';
      } catch {
        field.hidden = false;
        field.select();
        status.textContent = 'Belgilangan havolani nusxalang.';
      }
    };
    button.textContent = 'Yangi QR kod';
    status.textContent = 'QR kodni telefon kamerasi bilan skanerlang.';
  } catch (error) { if (status.isConnected) status.textContent = error.message; }
  finally { button.disabled = false; }
}

let activePanel = '';
let catalogRequest = 0;
const panelTitles = {subagents:'Subagentlar', connectors:'Connectorlar va MCP', skills:'Skillar', plugins:'Pluginlar'};

async function loadWorkbench() {
  if (workbench) return workbench;
  const value = await rpc('agent-workbench');
  workbench = value && Array.isArray(value.agents) ? value : {agents:[],plugins:[],skills:[]};
  return workbench;
}

function panelAction(operation, label, extra = '') {
  return '<button type="button" class="button" data-agent-tool="' + operation + '" ' + extra + '>' + label + '</button>';
}

async function openAgentPanel(kind) {
  if (state.env !== 'local') { toast('Avval Shu kompyuter muhitini tanlang.',true); return; }
  activePanel = kind;
  ++catalogRequest;
  openWorkspace(panelTitles[kind], '<p role="status">Hermes profili yuklanmoqda…</p>');
  try {
    const data = await loadWorkbench();
    if (!workspaceDialog.open || activePanel !== kind) return;
    if (kind === 'subagents') {
      const rows = data.agents.map(row => '<article class="agent-row"><div><strong>' + esc(row.name) +
        '</strong><p>' + esc(row.context) + '</p></div><div class="actions">' +
        panelAction('edit','Tahrirlash','data-id="' + esc(row.id) + '"') +
        panelAction('delegate','Vazifa berish','data-id="' + esc(row.id) + '"') + '</div></article>').join('');
      workspaceBody.innerHTML = panelAction('new',icon('plus') + 'Subagent yaratish') + '<div class="agent-panel-list">' +
        (rows || '<p>Subagent uchun rol va ish kontekstini belgilang.</p>') + '</div>';
      return;
    }
    const shortcuts = kind === 'connectors'
      ? panelAction('mcp',icon('plus') + 'MCP qo‘shish')
      : kind === 'skills' ? panelAction('skill', icon('plus') + 'Mahalliy skill yozish') : '';
    const manual = kind === 'connectors' ? '' : '<details class="catalog-import"><summary>GitHub orqali o‘rnatish</summary>' +
      '<form data-catalog-direct class="os-form"><label>GitHub havolasi yoki katalog identifikatori<input name="source" maxlength="600" required></label>' +
      '<button class="button" type="submit">Hermes orqali o‘rnatish</button></form></details>';
    workspaceBody.innerHTML = '<div class="catalog-menu">' + shortcuts + '<form data-catalog-search class="catalog-search">' +
      '<input name="query" type="search" aria-label="Katalogdan qidirish" maxlength="120" placeholder="' +
      (kind === 'skills' ? 'Skill nomi, masalan higgsfield' : 'Katalogdan qidirish') + '">' +
      '<button type="submit" class="button primary">Qidirish</button></form>' + manual + '</div>' +
      '<p data-catalog-status role="status"></p><div class="agent-panel-list" data-catalog-results></div>' +
      '<details class="catalog-installed"><summary>Hermes profilida o‘rnatilganlar</summary><div data-catalog-installed></div></details>';
    if (kind === 'connectors') showConfigured(data);
    if (kind === 'skills') workspaceBody.querySelector('[data-catalog-installed]').innerHTML =
      data.skills.map(name => '<p>' + esc(name) + '</p>').join('') || '<p>Skill topilmadi.</p>';
    if (kind === 'plugins') await showInstalledPlugins();
    if (kind !== 'skills') await searchCatalog('');
    else workspaceBody.querySelector('[name=query]').focus();
  } catch (error) {
    if (activePanel === kind && workspaceDialog.open) workspaceBody.textContent = error.message;
  }
}

function showConfigured(data) {
  const host = workspaceBody.querySelector('[data-catalog-installed]');
  if (!host) return;
  host.innerHTML = data.plugins.map(row => '<article class="agent-row"><div><strong>' + esc(row.name) +
    '</strong><small>' + esc(row.transport) + ' · ' + (row.enabled ? 'Sozlangan' : 'O‘chirilgan') +
    '</small></div><button class="button" type="button" data-catalog-auth="' + esc(row.name) + '">' +
    (row.oauth ? 'Hisobga kirish' : 'Tekshirish') + '</button>' +
    (row.name === 'github' ? '<button class="button" type="button" data-github-token="true">Tokenni yangilash</button>' : '') +
    '</article>').join('') || '<p>Connector sozlanmagan.</p>';
}
async function showInstalledPlugins() {
  const host = workspaceBody.querySelector('[data-catalog-installed]');
  if (!host) return;
  try {
    const {rows} = await rpc('agent-catalog-installed');
    if (!host.isConnected) return;
    host.innerHTML = rows.map(row => {
      const name = row.name || row.id;
      const enabled = row.enabled === true || row.status === 'enabled';
      return '<article class="agent-row"><strong>' + esc(name) + '</strong>' +
        '<button class="button" type="button" data-catalog-toggle="' + esc(name) + '" data-enable="' + !enabled + '">' +
        (enabled ? 'O‘chirish' : 'Yoqish') + '</button></article>';
    }).join('') || '<p>Qo‘shimcha plugin o‘rnatilmagan.</p>';
  } catch(error) { if (host.isConnected) host.textContent = error.message; }
}

async function searchCatalog(query) {
  const host = workspaceBody.querySelector('[data-catalog-results]');
  const status = workspaceBody.querySelector('[data-catalog-status]');
  if (!host || !status) return;
  const epoch = ++catalogRequest, group = activePanel;
  status.textContent = 'Hermes katalogidan qidirilmoqda…';
  try {
    const {rows,note} = await rpc('agent-catalog-search',{group,query});
    if (epoch !== catalogRequest || !host.isConnected) return;
    host.innerHTML = rows.map(row => '<article class="catalog-row"><div><h3>' + esc(row.name) + '</h3><p>' +
      esc(row.description) + '</p><small>' + esc([row.tier,row.source,...(row.requires || [])].filter(Boolean).join(' · ')) +
      '</small></div><button type="button" class="button" data-catalog-install="' + esc(row.id) + '"' +
      (row.connector ? ' data-open-connector' : '') + '>' +
      (row.connector ? 'Connectorni ochish' : group === 'connectors' ? (row.configured ? 'Tekshirish' : 'Ulash') : 'O‘rnatish') +
      '</button></article>').join('');
    status.textContent = note || (rows.length ? rows.length + ' ta natija' : 'Mos natija topilmadi.');
  } catch (error) { if (epoch === catalogRequest && status.isConnected) status.textContent = error.message; }
}

async function catalogOperation(action,args,button) {
  const status = workspaceBody.querySelector('[data-catalog-status]');
  if (!status) return;
  button.disabled=true;
  status.textContent = 'Hermes ishlamoqda… Kerak bo‘lsa, brauzerda hisobga kiring.';
  try {
    const value = await rpc(action,args);
    if (!status.isConnected) return;
    status.textContent = value.message;
    workbench = null;
    if (activePanel === 'plugins') await showInstalledPlugins();
    if (activePanel === 'connectors') showConfigured(await loadWorkbench());
    if (activePanel === 'skills') {
      const panel = workspaceBody.querySelector('[data-catalog-installed]');
      const profile = await loadWorkbench();
      if (panel?.isConnected) panel.innerHTML = profile.skills.map(name => '<p>' + esc(name) + '</p>').join('') ||
        '<p>Skill topilmadi.</p>';
    }
  } catch(error) { if (status.isConnected) status.textContent = error.message; }
  finally { button.disabled=false; }
}

workspaceBody.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button || button.disabled) return;
  if ('generateQr' in button.dataset) return generatePhoneQR(button);
  if (button.dataset.githubToken === 'true') return openGitHubToken();
  if (button.dataset.catalogAuth) return catalogOperation('agent-catalog-auth',{name:button.dataset.catalogAuth},button);
  if (button.dataset.catalogToggle) return catalogOperation('agent-catalog-toggle',{
    name:button.dataset.catalogToggle, enabled:button.dataset.enable === 'true'},button);
  const id=button.dataset.catalogInstall;
  if (!id) return;
  if ('openConnector' in button.dataset) {
    openAgentPanel('connectors');
    return;
  }
  const configured = activePanel === 'connectors' && workbench?.plugins.some(row => row.name === id);
  if (activePanel === 'connectors' && id === 'github' && !configured) return openGitHubToken();
  if (configured) return catalogOperation('agent-catalog-auth',{name:id,test:true},button);
  catalogOperation('agent-catalog-install',{group:activePanel,id},button);
});

function openGitHubToken() {
  openWorkspace('GitHub connectori', '<form data-github-connector class="os-form"><label>GitHub Personal Access Token' +
    '<input name="token" type="password" autocomplete="off" required></label><button type="submit" class="button primary">Ulash</button></form>' +
    '<p data-catalog-status role="status"></p><div data-catalog-installed></div>');
}

workspaceBody.addEventListener('submit', event => {
  const form=event.target;
  if ('catalogSearch' in form.dataset) {
    event.preventDefault();
    searchCatalog(form.elements.query.value.trim());
  }
  if ('catalogDirect' in form.dataset) {
    event.preventDefault();
    catalogOperation('agent-catalog-install',{group:activePanel,id:form.elements.source.value.trim()},form.querySelector('button'));
  }
  if ('githubConnector' in form.dataset) {
    event.preventDefault();
    const token=form.elements.token.value;
    form.elements.token.value='';
    catalogOperation('agent-catalog-install',{group:'connectors',id:'github',token},form.querySelector('button'));
  }
});

document.addEventListener('click', event => {
  const panel = event.target.closest('[data-agent-panel]');
  if (panel) { openAgentPanel(panel.dataset.agentPanel); return; }
  const button = event.target.closest('[data-agent-tool]');
  if (!button) return;
  const row = workbench?.agents.find(item => item.id === button.dataset.id);
  const action = button.dataset.agentTool;
  const makeForm = (operation, fields, label) => '<form class="os-form" data-workbench="' + operation + '">' +
    fields + '<button class="button primary" type="submit">' + label + '</button><p role="alert"></p></form>';
  if (action === 'new' || action === 'edit') {
    openWorkspace(row ? 'Subagent konteksti' : 'Yangi subagent', makeForm('agent-save',
      '<input type="hidden" name="id" value="' + esc(row?.id || '') + '">' +
      '<label>Nomi<input name="name" maxlength="64" required value="' + esc(row?.name || '') + '"></label>' +
      '<label>Lavozim yoki rol<input name="role" maxlength="100" value="' + esc(row?.role || '') + '"></label>' +
      subagentFolderField(row) + '<label>Ish konteksti<textarea name="context" maxlength="12000" rows="7" required>' +
      esc(row?.context || '') + '</textarea></label>', 'Saqlash'));
  } else if (action === 'delegate' && row) {
    openWorkspace(row.name + ' uchun vazifa', makeForm('agent-delegate',
      '<input type="hidden" name="id" value="' + esc(row.id) + '">' +
      '<label>Topshiriq<textarea name="text" maxlength="4000" rows="6" required></textarea></label>', 'Vazifani boshlash'));
  } else if (action === 'mcp') {
    openWorkspace('MCP server ulash', makeForm('agent-mcp',
      '<label>Server nomi<input name="name" maxlength="64" required placeholder="masalan github"></label>' +
      '<label>Transport<select name="transport"><option value="https">HTTPS</option><option value="stdio">Mahalliy stdio</option></select></label>' +
      '<div data-mcp-https class="os-form"><label>HTTPS manzil<input name="url" type="url" maxlength="2048" required></label>' +
      '<label>Autentifikatsiya<select name="auth"><option value="none">Ochiq</option><option value="oauth">Brauzer orqali OAuth</option><option value="token">Bearer token</option></select></label>' +
      '<label data-mcp-token hidden>Token<input name="token" type="password" autocomplete="off"></label></div>' +
      '<div class="os-form" data-mcp-stdio hidden><label>Dastur<input name="command" placeholder="codex"></label>' +
      '<label>Argumentlar (JSON)<input name="arguments" placeholder=\'["mcp-server"]\'></label>' +
      '<small>Hermes ushbu dasturni server sifatida ishga tushiradi.</small></div>', 'Ulash'));
  } else if (action === 'skill') {
    openWorkspace('Hermes skill qo‘shish', makeForm('agent-skill',
      '<label>Skill nomi<input name="name" maxlength="64" required></label>' +
      '<label>Qachon ishlatiladi?<input name="description" maxlength="240" required></label>' +
      '<label>Markdown ko‘rsatmalar<textarea name="body" maxlength="16000" rows="8" required></textarea></label>', 'Saqlash'));
  }
});

workspaceBody.addEventListener('change', event => {
  if (event.target.name==='auth') {
    const field=event.target.form.querySelector('[data-mcp-token]');
    field.hidden=event.target.value!=='token';
    field.querySelector('input').required=!field.hidden;
  }
  if (event.target.name !== 'transport') return;
  const form = event.target.form;
  const stdio = event.target.value === 'stdio';
  form.querySelector('[data-mcp-https]').hidden = stdio;
  form.querySelector('[data-mcp-stdio]').hidden = !stdio;
  form.elements.url.required = !stdio;
  form.elements.command.required = stdio;
  form.elements.auth.disabled = stdio;
  form.elements.token.disabled = stdio;
});

workspaceBody.addEventListener('submit', async event => {
  const form = event.target;
  if (!form.dataset.workbench) return;
  event.preventDefault();
  const button = form.querySelector('button');
  if (button.disabled) return;
  button.disabled = true;
  form.querySelector('p').textContent = '';
  try {
    const data = Object.fromEntries(new FormData(form));
    await rpc(form.dataset.workbench, data);
    if (form.dataset.workbench === 'agent-mcp') {
      form.elements.token.value = '';
      form.querySelector('p').textContent = data.auth === 'oauth'
        ? 'Connector saqlandi. Brauzerda hisobga kirish oynasi ochiladi.'
        : 'Connector saqlandi. Aloqa tekshirilmoqda…';
      const result = await rpc('agent-catalog-auth',{name:data.name});
      workbench = null;
      if (form.isConnected) form.querySelector('p').textContent = result.message;
      return;
    }
    const delegated = form.dataset.workbench === 'agent-delegate';
    workspaceDialog.close();
    workbench = await rpc('agent-workbench');
    if (form.dataset.workbench === 'agent-save') await refreshSubagents();
    if (delegated) { await poll(); navigate('tasks'); }
    else {
      const panel={'agent-save':'subagents','agent-skill':'skills'}[form.dataset.workbench];
      if (panel) await openAgentPanel(panel);
    }
    toast(delegated ? 'Vazifa subagentga berildi.' : 'Saqlandi.');
  } catch (error) { form.querySelector('p').textContent = error.message; }
  finally { button.disabled = false; }
});

(() => {
  const modes = [...document.querySelectorAll('[data-atlas-mode]')];
  const panel = $('.atlas-panel');
  const form = $('#public-research-form');
  const result = $('#public-research-results');
  function setAtlasMode(mode) {
    if ($('#media-dialog').open) $('#media-dialog').close();
    panel.dataset.mode = mode;
    $('#atlas-title').textContent = {atlas:'Dunyo xaritasi', trends:'Trend Radar', search:'Ochiq manbalar qidiruvi'}[mode];
    $('#public-research').hidden = mode !== 'search';
    modes.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.atlasMode === mode)));
    window.dispatchEvent(new CustomEvent('atlas-mode', {detail:mode}));
  }
  modes.forEach(button => button.onclick = () => setAtlasMode(button.dataset.atlasMode));
  window.addEventListener('world-focus', () => { if (panel.dataset.mode !== 'atlas') setAtlasMode('atlas'); });
  setAtlasMode('atlas');

  function fileData(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const query = form.elements.query.value.trim();
    const file = form.elements.image.files[0];
    if (!query && !file) { result.textContent = 'Ism, username yoki rasm kiriting.'; return; }
    if (file?.size > 4 * 1024 * 1024) { result.textContent = 'Rasm 4 MB gacha bo‘lishi mumkin.'; return; }
    const button = form.querySelector('button');
    button.disabled = true;
    result.textContent = 'Ochiq manbalar qidirilmoqda…';
    try {
      const found = await rpc('public-research', {query, image:file ? await fileData(file) : ''});
      result.replaceChildren();
      for (const [name, group] of [['Ism yoki username', found.text], ['Rasmga mos sahifalar', found.image]]) {
        if (!group) continue;
        const head = document.createElement('h3');
        head.textContent = name;
        const summary = document.createElement('p');
        summary.className = 'research-summary';
        summary.textContent = group.error || group.summary;
        result.append(head, summary);
        const links = document.createElement('ol');
        for (const row of group.sources) {
          const item = document.createElement('li');
          const link = document.createElement('button');
          link.type = 'button';
          link.className = 'text-link';
          link.textContent = row.title;
          link.onclick = () => rpc('hud-open-source', {url:row.url}).catch(error => toast(error.message,true));
          item.append(link);
          links.append(item);
        }
        result.append(links);
      }
    } catch (error) { result.textContent = error.message || 'Qidiruv tugamadi.'; }
    finally { button.disabled = false; }
  });
})();
