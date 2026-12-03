const subDialog = $('#subagent-dialog');
const subMessages = $('#subagent-messages');
const subMic = $('#subagent-mic');
const subStatus = $('#subagent-message-status');
let subagents = {agents:[],jobs:[]};
let selectedSubagent = '';
let subagentTab = 'chat';
let loadingSubagents = false;
let recordingSubagent = '';
let recordingTimer;
let preparingBot = '';

function subagentFolderField(row) {
  return '<div class="subagent-folder"><label>Kontekst papkasi<input name="folder" value="' +
    esc(row?.folder || '') + '" placeholder="Papkani tanlang"></label>' +
    '<button class="button" type="button" data-subagent-folder>Papka tanlash</button></div>';
}

function subagentState(id) {
  const jobs = subagents.jobs.filter(job => job.agent?.id === id);
  if (jobs.some(job => job.status === 'running')) return ['running','Ishlamoqda'];
  if (jobs.some(job => job.status === 'scheduled')) return ['scheduled','Navbatda'];
  return ['idle','Tayyor'];
}

async function refreshSubagents() {
  if (state.env !== 'local') { $('#subagent-roster').hidden = true; return; }
  if (loadingSubagents) return;
  loadingSubagents = true;
  try {
    subagents = await rpc('subagent-roster',{id:selectedSubagent || null});
    renderSubagents();
  } catch (error) {
    if (subDialog.open) subStatus.textContent = error.message;
  } finally { loadingSubagents = false; }
}

function renderSubagents() {
  const roster = $('#subagent-roster');
  const host = $('#subagent-cards');
  roster.hidden = state.env !== 'local' || !subagents.agents.length;
  const html = subagents.agents.map(row => {
    const [phase,label] = subagentState(row.id);
    return '<button class="button subagent-card" type="button" data-subagent-open="' + esc(row.id) +
      '" data-state="' + phase + '"><span class="subagent-avatar" aria-hidden="true">' +
      esc(Array.from(row.name).slice(0,2).join('').toUpperCase()) + '</span><strong>' + esc(row.name) +
      '</strong><small>' + esc([row.role,label].filter(Boolean).join(' · ')) + '</small></button>';
  }).join('');
  if (host.dataset.contents !== html) { host.innerHTML = html; host.dataset.contents = html; }
  if (!subDialog.open || subagentTab !== 'chat') return;
  const jobs = subagents.jobs.filter(job => job.agent?.id === selectedSubagent).slice(0,60).reverse();
  const content = jobs.map(job => {
    const status = {running:'Ishlamoqda…',scheduled:'Navbatda…',cancelled:'Bekor qilindi.',
      interrupted:'Vazifa uzildi.',failed:'Vazifa bajarilmadi.',done:'Bajarildi.'}[job.status];
    const source = {'telegram-bot':'Telegram bot','telegram-account':'Telegram akkaunt'}[job.channel];
    return '<li class="outgoing">' + (job.voice || source ? '<small>' +
      esc([source,job.voice ? 'Ovozli xabar' : ''].filter(Boolean).join(' · ')) + '</small>' : '') +
      esc(job.text) + '</li><li><span>' + esc(job.result || job.error || status || 'Vazifa yuklanmoqda…') +
      '</span>' + (job.result ? '<button type="button" class="button chat-listen">Tinglash</button>' : '') + '</li>';
  }).join('') || '<li>Ushbu subagentga xabar yuboring.</li>';
  if (subMessages.dataset.contents === content) return;
  const nearBottom = subMessages.scrollHeight - subMessages.scrollTop - subMessages.clientHeight < 100;
  subMessages.innerHTML = content;
  subMessages.dataset.contents = content;
  if (nearBottom) subMessages.scrollTop = subMessages.scrollHeight;
}

function openSubagent(id) {
  const row = subagents.agents.find(agent => agent.id === id);
  if (!row) return;
  selectedSubagent = id;
  $('#subagent-title').textContent = row.name;
  $('#subagent-role').textContent = row.role || '';
  subStatus.textContent = '';
  subMessages.replaceChildren();
  delete subMessages.dataset.contents;
  subDialog.showModal();
  showSubagentTab('chat');
  refreshSubagents();
  subMessages.scrollTop = subMessages.scrollHeight;
  $('#subagent-text').focus();
}

function showSubagentTab(tab) {
  subagentTab = tab;
  for (const button of $('#subagent-tabs').querySelectorAll('button')) {
    const name = button.dataset.subagentTab;
    button.setAttribute('aria-pressed', name === tab);
    $('#subagent-' + name).hidden = name !== tab;
  }
  if (tab === 'chat') renderSubagents();
  const row = subagents.agents.find(agent => agent.id === selectedSubagent);
  if (tab === 'profile' && row) $('#subagent-profile').innerHTML =
    '<form class="os-form" id="subagent-edit"><label>Nomi<input name="name" maxlength="64" value="' +
    esc(row.name) + '" required></label><label>Lavozim yoki rol<input name="role" maxlength="100" value="' +
    esc(row.role || '') + '"></label>' + subagentFolderField(row) +
    '<label>Ish konteksti<textarea name="context" rows="5" maxlength="12000" required>' +
    esc(row.context) + '</textarea></label><button class="button primary" type="submit">Saqlash</button>' +
    '<p role="status"></p></form>';
  if (tab === 'telegram') openSubagentTelegram();
}

async function sendSubagentText(id,text,voice) {
  const {job} = await rpc('agent-delegate',{id,text,voice});
  if (!subagents.jobs.some(item => item.id === job.id)) subagents.jobs.unshift(job);
  renderSubagents();
  subMessages.scrollTop = subMessages.scrollHeight;
}

$('#subagent-composer').onsubmit = async event => {
  event.preventDefault();
  const input = $('#subagent-text');
  const button = event.currentTarget.querySelector('[type=submit]');
  button.disabled = true;
  subStatus.textContent = '';
  try { await sendSubagentText(selectedSubagent,input.value.trim(),false); input.value=''; }
  catch (error) { subStatus.textContent = error.message; }
  finally { button.disabled = false; }
};

subMic.onclick = async () => {
  subMic.disabled = true;
  const id = selectedSubagent;
  try {
    if (!recordingSubagent) {
      const {seconds} = await rpc('subagent-voice-start',{id});
      if (!subDialog.open || selectedSubagent !== id) {
        await rpc('subagent-voice-cancel',{id});
        return;
      }
      recordingSubagent = id;
      subMic.setAttribute('aria-pressed','true');
      subMic.textContent = 'Tugatish va yuborish';
      subStatus.textContent = 'Ovoz yozilmoqda…';
      recordingTimer = setTimeout(() => subMic.click(),seconds*1000);
      return;
    }
    clearTimeout(recordingTimer);
    recordingSubagent = '';
    subStatus.textContent = 'Ovoz matnga aylantirilmoqda…';
    const {text} = await rpc('subagent-voice-finish',{id});
    await sendSubagentText(id,text,true);
    if (subDialog.open && selectedSubagent === id) subStatus.textContent = '';
  } catch (error) { if (subDialog.open) subStatus.textContent = error.message; }
  finally {
    subMic.disabled = false;
    if (!recordingSubagent) {
      subMic.setAttribute('aria-pressed','false');
      subMic.textContent = 'Ovoz yozish';
    }
  }
};

$('#subagent-close').onclick = () => subDialog.close();
subDialog.addEventListener('close', () => {
  clearTimeout(recordingTimer);
  if (recordingSubagent) {
    rpc('subagent-voice-cancel',{id:recordingSubagent}).catch(() => {});
    recordingSubagent = '';
    subMic.setAttribute('aria-pressed','false');
    subMic.textContent = 'Ovoz yozish';
  }
  $('#subagent-telegram-content').replaceChildren();
  preparingBot = '';
  selectedSubagent = '';
});

function channelForm(kind,content) {
  return '<form class="os-form" data-subagent-telegram="' + kind + '">' + content +
    '<button class="button primary" type="submit">Davom etish</button></form>';
}

async function openSubagentTelegram() {
  const id = selectedSubagent;
  const host = $('#subagent-telegram-content');
  const status = $('#subagent-telegram-status');
  status.textContent = 'Ulanishlar yuklanmoqda…';
  try {
    const channels = await rpc('subagent-telegram-status',{id});
    if (id !== selectedSubagent || subagentTab !== 'telegram') return;
    const accountHint = 'Ulangan akkauntning Saqlangan xabarlarida /agent va topshiriqni yozing.';
    host.innerHTML = ['account','bot'].map(kind => {
      const title = kind === 'bot' ? 'Telegram bot' : 'Telegram akkaunt';
      const connected = channels[kind];
      let content;
      if (connected) {
        content = '<p>' + esc(connected.username) + ' · ' + esc(connected.error || 'Ulangan') + '</p>' +
          (kind === 'account' ? '<p>' + (connected.owner ? '@' + esc(connected.owner) +
            ' akkauntidan subagentga /agent va topshiriqni yozing.' : accountHint) + '</p>' : '<p>Vazifani bot bilan shaxsiy chatda yozing.</p>') +
          '<button type="button" class="button" data-subagent-disconnect="' + kind + '">Uzish</button>';
      } else if (kind === 'bot') {
        content = channelForm('bot-prepare','<label>BotFather tokeni<input name="token" type="password" autocomplete="off" required></label>');
      } else {
        content = channelForm('account-start',
          '<label>API ID<input name="api_id" inputmode="numeric" required></label>' +
          '<label>API Hash<input name="api_hash" type="password" autocomplete="off" required></label>' +
          '<label>Telefon raqami<input name="phone" type="tel" placeholder="+998…" required></label>' +
          '<label>Topshiriq beradigan Telegram username (ixtiyoriy)<input name="owner" maxlength="33" placeholder="@username"></label>' +
          '<small>Username berilsa, agent shu akkauntning shaxsiy chatidan topshiriq oladi. Bo‘sh qolsa, Saqlangan xabarlar ishlatiladi.</small>');
      }
      return '<details class="subagent-channel" ' + (connected ? 'open' : '') + '><summary>' + title + '</summary>' + content + '</details>';
    }).join('');
    status.textContent = '';
  } catch(error) { if (id === selectedSubagent) status.textContent = error.message; }
}

document.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.id === 'subagent-manage') return openAgentPanel('subagents');
  if (button.dataset.subagentOpen) return openSubagent(button.dataset.subagentOpen);
  if (button.dataset.subagentTab) return showSubagentTab(button.dataset.subagentTab);
  if ('subagentFolder' in button.dataset) {
    try {
      const result = await rpc('project-choose');
      if (result.path && button.isConnected) button.form.elements.folder.value = result.path;
    } catch (error) { toast(error.message,true); }
  }
  if (button.dataset.subagentDisconnect) {
    try {
      const id=selectedSubagent;
      await rpc('subagent-telegram-disconnect',{id,kind:button.dataset.subagentDisconnect});
      if (id === selectedSubagent) await openSubagentTelegram();
    } catch (error) { $('#subagent-telegram-status').textContent = error.message; }
  }
  if ('subagentBotOpen' in button.dataset && preparingBot) {
    try { await rpc('hud-open-source',{url:preparingBot}); }
    catch (error) { $('#subagent-telegram-status').textContent = error.message; }
  }
});

subDialog.addEventListener('submit', async event => {
  const form = event.target;
  if (form.id === 'subagent-edit') {
    event.preventDefault();
    const id = selectedSubagent;
    const status = form.querySelector('[role=status]');
    try {
      const row = await rpc('agent-save',{id,...Object.fromEntries(new FormData(form))});
      workbench = null;
      if (id === selectedSubagent) {
        $('#subagent-title').textContent=row.name;
        $('#subagent-role').textContent=row.role;
        status.textContent='Profil saqlandi.';
      }
      await refreshSubagents();
    } catch (error) { status.textContent=error.message; }
    return;
  }

  const action = form.dataset.subagentTelegram;
  if (!action) return;
  event.preventDefault();
  const id = selectedSubagent;
  const status = $('#subagent-telegram-status');
  const submit = form.querySelector('[type=submit]');
  submit.disabled = true;
  status.textContent = 'Telegram bilan bog‘lanmoqda…';
  try {
    const data = Object.fromEntries(new FormData(form));
    form.querySelectorAll('[type=password]').forEach(input => input.value='');
    const result = await rpc('subagent-telegram-' + action,{id,...data});
    if (id !== selectedSubagent || !form.isConnected) return;
    status.textContent = '';
    if (action === 'bot-prepare') {
      preparingBot = result.link;
      form.outerHTML = '<p>Telegram’da @' + esc(result.username) + ' botini oching va Start tugmasini bosing.</p>' +
        '<button type="button" class="button" data-subagent-bot-open>Telegram’da ochish</button>' + channelForm('bot-pair','');
    } else if (action === 'bot-pair' && !result.paired) {
      status.textContent = 'Telegram’da Start bosilgandan keyin qayta tekshiring.';
    } else if (result.step === 'code') {
      form.outerHTML = channelForm('account-verify','<label>Telegram yuborgan kod<input name="code" inputmode="numeric" required></label>');
    } else if (result.step === 'password') {
      form.outerHTML = channelForm('account-verify','<label>Telegram 2FA paroli<input name="password" type="password" autocomplete="off" required></label>');
    } else await openSubagentTelegram();
  } catch (error) { if (id === selectedSubagent) status.textContent = error.message; }
  finally { submit.disabled = false; }
});

setInterval(() => {
  if (state.page === 'agent' && !document.hidden && document.body.dataset.setupReady === 'true') refreshSubagents();
}, 3000);
