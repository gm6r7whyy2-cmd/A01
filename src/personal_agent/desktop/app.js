const paths = {
  link:'M10 13a4 4 0 0 0 6 0l4-4a4 4 0 1 0-6-6l-2 2 M14 11a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2',
  layers:'m3 8 9-5 9 5-9 5z M3 12l9 5 9-5 M3 16l9 5 9-5',
  camera:'M3 6h12v12H3z M15 10l6-3v10l-6-3z',
  broadcast:'M12 16v5m-3 0h6 M12 9a2 2 0 1 0 .01 0 M7 6a7 7 0 0 0 0 10 M17 6a7 7 0 0 1 0 10 M4 3a11 11 0 0 0 0 16 M20 3a11 11 0 0 1 0 16',
  scan:'M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5 M7 12h10',
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  tasks:'m4 6 2 2 4-4 M13 6h7 M4 13l2 2 4-4 M13 13h7 M4 20h16',
  calendar:'M5 5h14a2 2 0 0 1 2 2v13H3V7a2 2 0 0 1 2-2Z M7 3v4 M17 3v4 M3 11h18 M7 15h2 M13 15h2 M7 18h2',
  memory:'M4 4h6a3 3 0 0 1 3 3v14a4 4 0 0 0-4-2H3V4Z M13 7a3 3 0 0 1 3-3h5v15h-4a4 4 0 0 0-4 2',
  phone:'M7 3H4a1 1 0 0 0-1 1c0 9 8 17 17 17a1 1 0 0 0 1-1v-3l-5-2-2 2a15 15 0 0 1-7-7l2-2Z',
  settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z M9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1Z',
  log:'M5 3h10l4 4v14H5Z M15 3v5h4 M8 12h8 M8 16h8',
  laptop:'M4 4h16v12H4Z M2 20h20l-2-4H4Z',
  server:'M4 3h16v7H4Z M4 14h16v7H4Z M7 6h1 M7 17h1 M15 6h2 M15 17h2',
  play:'m8 4 12 8-12 8Z', stop:'M6 6h12v12H6Z', plus:'M12 5v14 M5 12h14',
  refresh:'M20 10a8 8 0 0 0-14-5L3 8 M3 3v5h5 M4 14a8 8 0 0 0 14 5l3-3 M21 21v-5h-5',
  chevron:'m9 5 7 7-7 7', left:'m15 5-7 7 7 7', down:'m6 9 6 6 6-6',
  check:'m5 12 4 4L19 6', close:'m6 6 12 12 M6 18 18 6',
  alert:'M12 5v9 M12 19h.01',
  clock:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z M12 7v5l3 2',
  search:'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14Z m5 12 6 6',
  info:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z M12 11v6 M12 7h.01',
  trash:'M3 6h18 M8 6V3h8v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7',
  file:'M5 3h9l5 5v13H5Z M14 3v6h5 M8 13h8 M8 17h6',
  upload:'M12 16V3 m-5 5 5-5 5 5 M4 15v6h16v-6',
  pause:'M7 4h3v16H7Z M14 4h3v16h-3Z',
  message:'M3 4h18v13H9l-6 4Z M7 8h10 M7 12h7',
  arrow:'M5 12h14 m-6-6 6 6-6 6', globe:'M3 12h18 M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z M12 3c5 5 5 13 0 18-5-5-5-13 0-18',
  shield:'m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6Z m-4 9 3 3 5-6',
};
const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name] || paths.info}"/></svg>`;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $ = selector => document.querySelector(selector);
const markupCache = new WeakMap();
function setMarkup(node, html, keepDisclosures=false) {
  if(markupCache.get(node)===html)return;
  const active=document.activeElement;
  const focused=node.contains(active)?{id:active.id,tag:active.tagName,attrs:[...active.attributes].filter(a=>a.name.startsWith('data-')||['href','name','type'].includes(a.name)).map(a=>[a.name,a.value])}:null;
  const openDetails=keepDisclosures ? [...node.querySelectorAll('details[open][id]')].map(detail=>detail.id) : [];
  node.innerHTML=html;markupCache.set(node,html);
  for(const id of openDetails){const detail=document.getElementById(id);if(detail)detail.open=true;}
  if(focused){
    const candidates=focused.id?[...node.querySelectorAll('[id]')].filter(n=>n.id===focused.id):[...node.querySelectorAll(focused.tag)].filter(n=>focused.attrs.every(([k,v])=>n.getAttribute(k)===v));
    const next=candidates.find(n=>!n.disabled);
    next?.focus({preventScroll:true});
  }
}
const nowKey = () => new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tashkent',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const dateKey = value => value ? new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tashkent',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(value)) : '';
const formatDate = (value, options={day:'numeric',month:'short'}) => value ? new Intl.DateTimeFormat('uz-UZ',{timeZone:'Asia/Tashkent',...options}).format(new Date(value)) : '—';
const tashkentDay = new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Tashkent',year:'numeric',month:'2-digit',day:'2-digit'});
function publishedToday(at, now=Date.now()) {
  const time = Date.parse(at);
  return Number.isFinite(time) && time <= now && tashkentDay.format(time) === tashkentDay.format(now);
}
const formatTime = value => formatDate(value,{hour:'2-digit',minute:'2-digit'});
let today = nowKey();
const nextPlan = () => {const date=new Date(Date.now()+3600000);return dateKey(date)+'T'+new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Tashkent',hour:'2-digit',minute:'2-digit',hour12:false}).format(date);};
const state = {page:'agent',env:'local',environments:{},operation:null,hiddenOperation:0,busy:false,
  taskFilter:'active',taskForm:false,job:null,memoryTab:'sources',sources:null,source:null,facts:null,wikiPages:[],wikiPage:null,
  search:'',file:null,drafts:{},calendar:new Date(today+'T12:00:00'),selectedDay:today,logFilter:'all'};
const pages = {
  agent:['Agent','A01, kameralar, ulanishlar va subagentlar.','message'],
  live:['Dunyo','Xarita, ochiq kameralar, jonli efirlar va yangiliklar.','globe'],
  overview:['Boshqaruv stoli','Yordamchingiz, rejalaringiz va xotirangiz — bir joyda.','grid'],
  projects:['Loyihalar','Papka, ko‘rsatmalar va loyiha suhbati.','layers'],
  tasks:['Vazifalar','Topshiriqlarni bering, rejalashtiring va natijasini kuzating.','tasks'],
  calendar:['Kalendar','Rejalashtirilgan ishlar va qo‘ng‘iroqlar kunlar bo‘yicha.','calendar'],
  memory:['Xotira','Yordamchi biladigan ma’lumotlarni ko‘ring va boyiting.','memory'],
  calls:['Qo‘ng‘iroqlar','Suhbat, ovoz modeli va audio oqimini boshqaring.','phone'],
  settings:['Sozlamalar','Yordamchingizning ishlash tartibini o‘zingizga moslang.','settings'],
  logs:['Faoliyat jurnali','Xizmat holati va xatoliklarning haqiqiy qaydlari.','log'],
};
const labels = {scheduled:'Rejalangan',running:'Bajarilmoqda',done:'Bajarildi',failed:'Xatolik',missed:'O‘tkazib yuborilgan',cancelled:'Bekor qilingan',interrupted:'To‘xtab qolgan',active:'Faol',stopped:'To‘xtatilgan',replaced:'Almashtirilgan',starting:'Ishga tushmoqda',error:'Ulanmadi'};
const kindLabel = {task:'Topshiriq',call:'Qo‘ng‘iroq',message:'Eslatma'};
const kindIcon = {task:'tasks',call:'phone',message:'message'};
const snap = () => state.environments[state.env]?.data || null;
const jobs = () => [...(snap()?.jobs || [])].sort((a,b)=>new Date(a.at)-new Date(b.at));
const runtime = () => snap()?.runtime || {};
const activeOperation = () => state.operation && !['done','error'].includes(state.operation.phase);
let offeredTelegramRepair = false;
function offerTelegramRepair(){
  const issue = !runtime().ready && runtime().setup_issue;
  const requested = state.operation?.telegram_repair && state.operation?.target==='local'
    && state.operation.updated_at!==state.hiddenOperation;
  if(state.env==='local' && !issue && !requested){
    offeredTelegramRepair = false;
    return;
  }
  if(state.env!=='local' || (!requested && (offeredTelegramRepair || state.page!=='calls' || issue?.recorded))
      || document.querySelector('dialog[open]'))return;
  offeredTelegramRepair = true;
  if(requested){state.hiddenOperation=state.operation.updated_at;renderOperation();}
  window.dispatchEvent(new Event('setup-telegram-account'));
}
const badge = (status,label=null) => `<span class="status-pill ${esc(status)}"><i class="dot"></i>${esc(label || labels[status] || status)}</span>`;
const button = (text,action,options={}) => `<button type="button" class="button ${options.class || ''}" data-act="${action}" ${options.extra || ''} ${options.disabled?'disabled':''}>${options.icon?icon(options.icon):''}${text}</button>`;
const empty = (title,text,action,label,symbol='tasks',compact=false) => `<div class="empty ${compact?'compact':''}"><span class="empty-symbol">${icon(symbol)}</span><h3>${title}</h3><p>${text}</p>${action?button(label,action,{class:'primary',icon:'plus'}):''}</div>`;

async function rpc(action,args={}) {
  if (!window.pywebview?.api) throw new Error('Desktop ko‘prigi hali tayyor emas. Bir oz kuting.');
  const response = await window.pywebview.api.invoke(action,{environment:state.env,...args});
  if (!response?.ok) throw new Error(response?.error || 'Amal bajarilmadi. Qayta urinib ko‘ring.');
  return response.result ?? response;
}
function toast(text,error=false) {
  const node=$('#toast');node.textContent=text;node.className='visible'+(error?' error':'');
  clearTimeout(toast.timer);toast.timer=setTimeout(()=>node.className='',error?7000:4000);
}
async function mutate(action,args,message='Saqlandi') {
  if(state.busy)return;
  state.busy=true;renderShell();
  markupCache.delete($('#page'));
  document.querySelectorAll('#page button[type="submit"],#page [data-act="import-file"]').forEach(b=>{b.disabled=true;b.setAttribute('aria-busy','true');b.textContent='Bajarilmoqda…';});
  try {const result=await rpc(action,args);toast(message);await poll();return result;}
  catch(error){toast(error.message,true);return null;}
  finally{state.busy=false;render();}
}
async function confirmAction(title,text) {
  const dialog=$('#confirm-dialog');$('#confirm-title').textContent=title;$('#confirm-text').textContent=text;
  $('#confirm-symbol').innerHTML=icon('trash');dialog.returnValue='cancel';dialog.showModal();
  return new Promise(resolve=>dialog.addEventListener('close',()=>resolve(dialog.returnValue==='confirm'),{once:true}));
}
function navigate(page){state.page=page;location.hash=page;render();$('#content-scroll').scrollTop=0;}
function renderShell() {
  const [title,description]=pages[state.page];
  document.body.classList.toggle('settings-view',state.page==='settings');
  $('#page-title').textContent=title;$('#breadcrumb').textContent=title;$('#page-description').textContent=description;
  $('#today-label').textContent=formatDate(new Date(),{day:'numeric',month:'long',year:'numeric'});
  $('#refresh-button').innerHTML=icon('refresh');
  const nav=Object.entries(pages).filter(([key])=>!['overview','calendar','logs','calls'].includes(key)).map(([key,[label,,symbol]])=>`<a href="#${key}" class="nav-item ${state.page===key?'active':''}" ${state.page===key?'aria-current="page"':''} title="${label}">${icon(symbol)}<span>${label}</span></a>`).join('');
  setMarkup($('#navigation'),nav);
  document.querySelectorAll('[data-act="select-env"]').forEach(b=>{b.classList.toggle('selected',b.dataset.env===state.env);b.setAttribute('aria-pressed',String(b.dataset.env===state.env));});
  const runtimeHtml=['local','server'].map(env=>{
    const record=state.environments[env],data=record?.data,rt=data?.runtime,known=!!rt&&!record?.error;
    let phase=known?rt.phase:'starting',label=record?.configured===false?'Sozlanmagan':record?.error?'Ulanmadi':!known?'Tekshirilmoqda':rt.ready?'Ishlayapti':rt.running?'Ishga tushmoqda':'To‘xtatilgan';
    if(record?.error)phase='error';
    const busy=state.busy||activeOperation();
    const setupNeeded=env==='local' && !rt?.running && rt?.setup_issue;
    const runtimeButton = setupNeeded ? button('Telegramni sozlash','setup-telegram',{icon:'settings',disabled:busy})
      : button(rt?.running?'To‘xtatish':'Ishga tushirish',rt?.running?'stop-runtime':'start-runtime',{
          icon:rt?.running?'stop':'play',class:rt?.running?'':'primary',disabled:busy||!known,extra:`data-env="${env}"`});
    if (setupNeeded) label='Sozlash kerak';
    const detail = record?.configured===false ? 'VPS ulanishi sozlanmagan' : record?.error ? 'Holatni tekshirib bo‘lmadi'
      : known&&rt?.ready ? (rt.paused?'Avtomatik ishlar pauzada':rt.model || 'Xizmat tayyor')
      : setupNeeded ? 'Telegram akkaunti sozlanishi kerak' : known ? 'Ishga tushirishga tayyor' : 'Holat aniqlanmoqda';
    const footerAction = env===state.env ? 'Tanlangan muhit' : button('Ko‘rish','select-env',{class:'subtle small',extra:`data-env="${env}"`});
    return `<article class="runtime ${env===state.env?'selected':''}"><div class="runtime-main"><span class="device-symbol">${icon(env==='local'?'laptop':'server')}</span><div class="runtime-title"><h3>${env==='local'?'Shu kompyuter':'Server'}</h3><p>${env==='local'?'Mahalliy nusxa':'Ubuntu · masofaviy nusxa'}</p></div><div class="runtime-controls">${badge(rt?.ready&&known?'running':phase,label)}${runtimeButton}</div></div><div class="runtime-foot"><span>${icon(known&&rt?.ready?'check':'info')}${esc(detail)}</span>${state.page==='settings'?'':`<span>${footerAction}</span>`}</div></article>`;
  }).join('');
  setMarkup($('#runtimes'),runtimeHtml);
  const running=Object.entries(state.environments).filter(([,v])=>v.data?.runtime?.ready&&!v.error);
  $('#connection-note').textContent=running.length?`${running[0][0]==='local'?'Local':'VPS'} yordamchi ishlayapti`:'Yordamchi holatini kuzatish';
  const record=state.environments[state.env];
  $('#environment-error').innerHTML=record?.error?`<div class="alert">${icon('info')}<div><strong>${state.env==='server'?'Server':'Shu kompyuter'}</strong><p>${esc(record.error)}</p>${record.data?'<small>Oxirgi olingan ma’lumot ko‘rsatilmoqda.</small>':''}</div></div>`:'';
  $('#last-update').textContent=record?.time?`Oxirgi yangilanish: ${formatTime(new Date(record.time*1000))} · ${state.env==='local'?'shu kompyuter':'Server'}`:'Haqiqiy holat olinmoqda…';
  renderOperation();
}
function renderOperation(){
  const op=state.operation;
  if(!op||op.telegram_repair||state.hiddenOperation===op.updated_at){setMarkup($('#operation'),'');return;}
  const phases=['checking','stopping_other','starting','waiting'];
  setMarkup($('#operation'),`<div class="operation ${op.phase==='error'?'error':''}">${icon(op.phase==='done'?'check':op.phase==='error'?'info':'clock')}<div><strong>${op.phase==='done'?'Boshqaruv amali yakunlandi':op.phase==='error'?'Amalni yakunlab bo‘lmadi':'Muhit almashtirilmoqda'}</strong><p>${esc(op.text)}</p>${!['done','error','stopping'].includes(op.phase)?`<div class="steps">${['Tekshirish','To‘xtatish','Ishga tushirish','Ulanish'].map((t,i)=>`<span class="${phases[i]===op.phase?'current':''}">${icon(i<phases.indexOf(op.phase)?'check':'clock')}${t}</span>`).join('')}</div>`:''}</div>${['done','error'].includes(op.phase)?`<button class="icon-button" data-act="dismiss-operation" aria-label="Bildirishnomani yopish">${icon('close')}</button>`:''}</div>`);
}
function taskRows(list,compact=false){
  if(!list.length)return empty('Hozircha reja yo‘q','Yangi topshiriq yoki eslatma qo‘shing. Yordamchi vaqtida bajaradi.','new-task','Vazifa qo‘shish','tasks',compact);
  return list.map(job=>`<div class="task-row"><span class="task-symbol">${icon(kindIcon[job.kind])}</span><div class="task-content"><a href="#tasks" data-act="job-detail" data-id="${esc(job.id)}"><strong>${esc(job.text||'Sizga qo‘ng‘iroq qilish')}</strong></a><p><span>${kindLabel[job.kind]||job.kind}</span>${badge(job.status)}${job.repeat!=='once'?`<span>${job.repeat==='daily'?'Har kuni':'Har hafta'}</span>`:''}</p></div><div class="task-time">${formatTime(job.at)}<small>${formatDate(job.at)}</small></div>${job.status==='scheduled'?`<button class="icon-button destructive" data-act="cancel-job" data-id="${esc(job.id)}" aria-label="Vazifani bekor qilish" title="Bekor qilish">${icon('close')}</button>`:''}</div>`).join('');
}
function miniCalendar(){return calendarMarkup(true);}
function overview(){
  const data=snap(),rt=runtime(),pending=jobs().filter(j=>['scheduled','running'].includes(j.status));
  return `<div class="page-grid"><div><section class="panel"><div class="panel-head"><div><div class="section-title"><h2>Navbatdagi ishlar</h2><span class="count">${pending.length}</span></div><p>Tanlangan muhitdagi topshiriq va eslatmalar</p></div>${button('Yangi vazifa','new-task',{class:'primary',icon:'plus'})}</div><div class="tabs"><button class="${state.taskFilter==='active'?'active':''}" data-act="task-filter" data-filter="active">Rejalangan</button><button class="${state.taskFilter==='finished'?'active':''}" data-act="task-filter" data-filter="finished">Yakunlangan</button></div>${taskRows((state.taskFilter==='active'?pending:jobs().filter(j=>!['scheduled','running'].includes(j.status))).slice(0,6))}<div class="panel-body" style="padding-top:14px;padding-bottom:14px">${button('Barcha vazifalar','nav-tasks',{class:'subtle small',icon:'arrow'})}</div></section><section class="panel"><div class="panel-head"><div><h2>Xotiraga yangi ma’lumot</h2><p>Yordamchi keyingi suhbatlarda foydalanadigan bilimlar</p></div>${button('Ma’lumot qo‘shish','new-memory',{icon:'plus'})}</div><div class="panel-body"><dl class="info-list"><div><dt>Saqlangan manbalar</dt><dd>${data.memory.sources}</dd></div><div><dt>Tasdiqlangan faktlar</dt><dd>${data.memory.facts}</dd></div><div><dt>O‘rganish navbatida</dt><dd>${data.memory.learning_pending}</dd></div></dl>${(data.sources||[]).slice(0,3).map(source=>`<div class="mini-source"><a href="#memory" data-act="source-detail" data-id="${esc(source.id)}"><strong>${esc(source.title)}</strong></a><span>${formatDate(source.created_at)} · ${sourceKind(source.kind)}</span></div>`).join('')||'<p class="subtle-note" style="padding-top:16px">Matn yoki hujjat qo‘shib, shaxsiy bilimlar bazasini yarating.</p>'}</div></section></div><aside><section class="panel"><div class="panel-head"><h2>Bugun</h2>${button('Kalendar','nav-calendar',{class:'subtle small'})}</div>${miniCalendar()}</section><section class="panel"><div class="panel-head"><h2>Yordamchi holati</h2></div><div class="panel-body"><dl class="info-list"><div><dt>Telegram akkaunt</dt><dd>@${esc(data.agent)}</dd></div><div><dt>Jonli ovoz</dt><dd>${esc(rt.model||data.settings.voice_provider)}</dd></div><div><dt>Vazifalar modeli</dt><dd>${esc(rt.task_model||data.settings.hermes_model)}</dd></div><div><dt>Suhbat</dt><dd>${callLabel(rt.call)}</dd></div><div><dt>Navbat</dt><dd>${rt.owner_queue||0} ta vazifa</dd></div></dl><div class="actions" style="justify-content:stretch">${button(data.paused?'Davom ettirish':'Avtomatik ishlarni pauzalash','toggle-pause',{icon:data.paused?'play':'pause',disabled:!rt.ready})}</div></div></section></aside></div>`;
}
function sourceKind(kind){return ({note:'Ma’lumot',conversation:'Suhbat',file:'Hujjat',research:'Tadqiqot'})[kind]||kind;}
function callLabel(status){return ({idle:'Faol emas',connecting:'Ulanmoqda',connected:'Suhbat davom etmoqda'})[status]||'Faol emas';}
function draft(name,defaults){return state.drafts[state.env+':'+name] ||= {...defaults};}
const fieldValue = (draft, key) => esc(draft[key] ?? '');
function jobForm(){
  const d=draft('task',{kind:'task',text:'',when:'later',at:nextPlan(),repeat:'once'});
  return `<section class="panel"><div class="panel-head"><div><h2>Vazifa qo‘shish</h2><p>${state.env==='local'?'Shu kompyuterda':'Serverda'} bajariladi</p></div></div><form id="task-form" class="panel-body" data-form="task"><div class="field"><label for="task-kind">Vazifa turi</label><select id="task-kind" name="kind">${Object.entries(kindLabel).map(([k,v])=>`<option value="${k}" ${d.kind===k?'selected':''}>${v}</option>`).join('')}</select></div><div class="field"><label for="task-text">Nima qilish kerak?</label><textarea id="task-text" name="text" placeholder="Masalan: ertangi uchrashuvga tayyorgarlik rejasini tuz" ${d.kind!=='call'?'required':''}>${fieldValue(d,'text')}</textarea>${d.kind==='call'?'<small>Rejalashtirilgan qo‘ng‘iroq sizning akkauntingizga qilinadi.</small>':''}</div><div class="field"><label for="task-when">Qachon bajarilsin?</label><select id="task-when" name="when"><option value="later" ${d.when==='later'?'selected':''}>Vaqtni belgilash</option><option value="now" ${d.when==='now'?'selected':''}>Hozir</option></select></div>${d.when!=='now'?`<div class="field"><label for="task-at">Sana va vaqt · Toshkent</label><input id="task-at" name="at" type="datetime-local" value="${fieldValue(d,'at')}" required></div>`:''}<div class="field"><label for="task-repeat">Takrorlash</label><select id="task-repeat" name="repeat"><option value="once">Bir marta</option><option value="daily" ${d.repeat==='daily'?'selected':''}>Har kuni</option><option value="weekly" ${d.repeat==='weekly'?'selected':''}>Har hafta</option></select></div><p class="subtle-note">Bir martalik mahalliy topshiriqni hozir boshlash mumkin. Eslatma, qo‘ng‘iroq va rejalashtirilgan ish uchun yordamchi xizmati kerak.</p><div class="actions"><button class="button primary" type="submit" ${state.busy?'disabled':''}>${icon('plus')}Vazifani saqlash</button></div></form></section>`;
}
function rulePanel() {
  const rules = snap().rules || [], runs = snap().rule_runs || [];
  if (!rules.length && !runs.length) return '';
  const statuses = {done:'Bajarildi',failed:'Xato',delivering:'Yuborilmoqda',preparing:'Tayyorlanmoqda',interrupted:'Yetkazilishi tasdiqlanmagan',skipped:'O‘tkazildi'};
  return `<section class="panel"><div class="panel-head"><h2>Telegram guruh qoidalari</h2></div>
    ${rules.map(r=>`<div class="mission"><h3>${esc(r.instruction)}</h3><p>${esc(r.chat)} · ${esc(JSON.parse(r.times).join(', ') || 'Har bir xabar')} · ${esc(r.timezone)}</p>
    ${button('To‘xtatish','stop-rule',{class:'small',extra:`data-id="${esc(r.id)}"`})}</div>`).join('')}
    ${runs.map(r=>`<details class="mission"><summary>${esc(statuses[r.status] || r.status)} · ${esc(r.slot)}</summary><p>${esc(r.detail)}</p></details>`).join('')}</section>`;
}
function jobFiles(job, showDelivery=false){
  if(!job.files?.length)return '';
  const delivery={account:'Telegram akkauntdan yuborildi',bot:'Telegram botdan yuborildi',unconfirmed:'Telegram yetkazilishi tasdiqlanmadi'};
  return `<ul class="job-files">${job.files.map(file=>`<li>
    ${state.env==='local'
      ?button(esc(file.name),'open-job-file',{class:'small',icon:'file',extra:`data-path="${esc(file.path)}" title="Faylni ochish"`})
      :`<span>${esc(file.name)}</span>`}
    ${showDelivery&&delivery[file.telegram]?`<small>${delivery[file.telegram]}</small>`:''}
  </li>`).join('')}</ul>`;
}
function tasksPage(){
  const selected=jobs().find(j=>j.id===state.job);
  const missions=(snap().missions||[]).filter(m=>m.status==='active');
  const columns=[['Rejalangan',['scheduled']],['Bajarilmoqda',['running']],['Bajarildi',['done']],['To‘xtagan',['failed','missed','cancelled','interrupted']]];
  return `<section class="panel"><header class="panel-head"><h2>Vazifalar doskasi</h2>${button('', 'new-task',{icon:'plus',extra:'aria-label="Vazifa qo‘shish" title="Vazifa qo‘shish"'})}</header>
    ${selected?`<div class="job-detail"><button class="icon-button" data-act="close-job" aria-label="Tafsilotlarni yopish">${icon('close')}</button><strong>${esc(selected.text||'Qo‘ng‘iroq')}</strong><p class="kanban-result">${esc(selected.result || selected.error || (selected.files?.length?'Vazifa fayllari tayyor.':'Vazifa natijasi hali tayyor emas.'))}</p>${jobFiles(selected,true)}</div>`:''}
    <div class="kanban">${columns.map(([label,statuses])=>{
      const list=jobs().filter(j=>statuses.includes(j.status));
      return `<section class="kanban-column"><header><h3>${label}</h3><span>${list.length}</span></header>${list.map(j=>`<article class="kanban-card">
        <button type="button" class="text-link" data-act="job-detail" data-id="${esc(j.id)}">${esc(j.text||'Qo‘ng‘iroq')}</button>
        <small>${esc(j.agent?.name || (j.channel==='telegram-call'?'Telegram qo‘ng‘irog‘i':kindLabel[j.kind] || j.kind))} · ${formatDate(j.at)} ${formatTime(j.at)}</small>
        ${jobFiles(j)}
        ${j.status==='scheduled'?button('Bekor qilish','cancel-job',{class:'small',extra:`data-id="${esc(j.id)}"`}):''}
      </article>`).join('') || '<p class="subtle-note">Vazifa yo‘q</p>'}</section>`;
    }).join('')}</div></section>${missions.length?`<details class="panel panel-body"><summary>Davomiy Telegram kuzatuvlari (${missions.length})</summary>${missions.map(m=>`
      <div class="mission"><h3>${esc(m.goal)}</h3><p>${formatDate(m.until)} ${formatTime(m.until)} gacha</p>
      ${button('Kuzatishni to‘xtatish','stop-mission',{class:'small',extra:`data-id="${esc(m.id)}"`})}</div>`).join('')}</details>`:''}${rulePanel()}`;
}
function calendarMarkup(mini=false){
  const base=mini?new Date(today+'T12:00:00'):state.calendar;
  const year=base.getFullYear(),month=base.getMonth();
  const first=new Date(year,month,1);const offset=(first.getDay()+6)%7;
  const start=new Date(year,month,1-offset);
  const days=Array.from({length:42},(_,i)=>{const date=new Date(start);date.setDate(start.getDate()+i);return date;});
  return `<div class="${mini?'mini-calendar':''}">${!mini?`<div class="panel-head"><div class="calendar-head"><button class="icon-button" data-act="month-prev" aria-label="Oldingi oy">${icon('left')}</button><h2>${formatDate(base,{month:'long',year:'numeric'})}</h2><button class="icon-button" data-act="month-next" aria-label="Keyingi oy">${icon('chevron')}</button></div>${button('Bugun','calendar-today',{class:'small'})}</div>`:''}<div class="month-grid">${['Du','Se','Ch','Pa','Ju','Sh','Ya'].map(d=>`<span class="weekday">${d}</span>`).join('')}${days.map(date=>{const key=`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;const list=jobs().filter(j=>dateKey(j.at)===key&&j.status!=='cancelled');return `<button class="day ${date.getMonth()!==month?'dimmed':''} ${key===today?'today':''} ${key===state.selectedDay?'selected':''} ${list.length?'has-job':''}" data-act="select-day" data-date="${key}" aria-label="${formatDate(date,{day:'numeric',month:'long'})}: ${list.length} ta vazifa"><span class="day-number">${date.getDate()}</span>${!mini?list.slice(0,2).map(j=>`<span class="calendar-job ${j.kind}">${formatTime(j.at)} ${esc(j.text||'Qo‘ng‘iroq')}</span>`).join('')+(list.length>2?`<small>+${list.length-2} ta</small>`:''):''}</button>`;}).join('')}</div></div>`;
}
function calendarPage(){const list=jobs().filter(j=>dateKey(j.at)===state.selectedDay&&j.status!=='cancelled');return `<div class="page-grid"><section class="panel">${calendarMarkup()}<div class="calendar-legend"><span><i class="dot" style="background:#5e889a"></i>Topshiriq</span><span><i class="dot" style="background:#a88b46"></i>Qo‘ng‘iroq</span><span><i class="dot" style="background:#8879ad"></i>Eslatma</span></div></section><aside><section class="panel"><div class="panel-head"><h2>${formatDate(state.selectedDay+'T12:00:00',{day:'numeric',month:'long'})}</h2><span class="count">${list.length}</span></div>${taskRows(list,true)}<div class="panel-body" style="padding-top:18px">${button('Shu kunga vazifa','new-day-task',{class:'primary',icon:'plus'})}</div></section><div class="inline-note" style="margin-top:20px">${icon('info')}<span>Barcha sanalar Toshkent vaqti bilan. Kalendar tanlangan muhit vazifalarini ko‘rsatadi.</span></div></aside></div>`;}
function memoryForm(){
  const d=draft('memory',{title:'',text:''});
  return `<section class="panel"><div class="panel-head"><div><h2>Bilim qo‘shish</h2><p>Matn yozing yoki fayl tanlang</p></div></div><form id="memory-form" class="panel-body" data-form="memory"><div class="field"><label for="memory-title">Sarlavha</label><input id="memory-title" name="title" placeholder="Masalan: mening ish tartibim" value="${fieldValue(d,'title')}" required></div><div class="field"><label for="memory-text">Yordamchi nimani bilishi kerak?</label><textarea id="memory-text" name="text" rows="7" placeholder="Shaxsiy ma’lumotlar, afzalliklar yoki loyiha haqida yozing…" required>${fieldValue(d,'text')}</textarea></div><button class="button primary" type="submit" ${state.busy?'disabled':''}>${icon('plus')}Xotiraga saqlash</button><div style="border-top:1px solid var(--line);margin:24px 0 18px"></div>${state.env==='local'?`<h3>Kuzatiladigan papkalar</h3>${(snap().folders||[]).map(p=>`<div>${esc(p)} ${button('Kuzatishni to‘xtatish','unwatch-folder',{extra:`data-path="${esc(p)}"`})}</div>`).join('')}${button('Papka tanlash','pick-folder',{icon:'upload'})}`:''}<h3>Fayldan o‘rganish</h3><p class="subtle-note" style="margin:8px 0 15px">PDF, DOCX, XLSX, matn, rasm, video yoki audio. Media tahlili sozlangan Gemini xizmatidan foydalanadi.</p>${state.file?`<div class="file-choice">${icon('file')}<span>${esc(state.file.name)}<small style="display:block;margin-top:3px">${(state.file.size/1024).toFixed(0)} KB</small></span></div>`:''}<div style="display:flex;gap:8px;flex-wrap:wrap">${button(state.file?'Boshqa fayl':'Fayl tanlash','pick-file',{icon:'upload',disabled:state.busy})}${state.file?button('Qo‘shish','import-file',{class:'primary',disabled:state.busy}):''}</div></form></section>`;
}
const memoryTranslations=new Map();
let memoryOriginal=false, memoryBusy=false;
function memoryText(value){
  const text=String(value??'');
  if(memoryOriginal)return esc(text);
  // Break long source pages on whitespace so each translation can appear independently.
  const pieces=text.match(/\s+|\S[\s\S]{0,1150}(?=\s|$)|\S{1,1150}/gu)||[];
  return pieces.map(part=>{
    if(!part.trim())return esc(part);
    const saved=memoryTranslations.get(part);
    return '<span data-memory-text="'+esc(part)+'">'+esc(saved?.text??part)+'</span>';
  }).join('');
}
setInterval(async()=>{
  if(memoryOriginal || memoryBusy || state.page!=='memory' || document.hidden)return;
  const nodes=[...document.querySelectorAll('[data-memory-text]')], now=Date.now();
  const pending=[...new Set(nodes.map(node=>node.dataset.memoryText))].filter(key=>{
    const row=memoryTranslations.get(key);
    return !row || row.status==='pending' || (row.status==='error' && row.retry<=now);
  });
  if(!pending.length)return;
  memoryBusy=true;
  try{
    const values=pending.slice(0,24);
    const rows=await rpc('hud-memory-uz',{values});
    rows.forEach((row,i)=>memoryTranslations.set(values[i],{...row,retry:now+90000}));
    while(memoryTranslations.size>2048)memoryTranslations.delete(memoryTranslations.keys().next().value);
    for(const node of nodes){
      const row=memoryTranslations.get(node.dataset.memoryText);
      if(row && node.isConnected && node.textContent!==row.text)node.textContent=row.text;
    }
    const status=$('#memory-translation-status');
    if(status)status.textContent=pending.length>values.length || rows.some(r=>r.status==='pending')?
      'Tarjima tayyorlanmoqda…':nodes.some(n=>memoryTranslations.get(n.dataset.memoryText)?.status==='error')?
      'Ayrim matnlar asl tilida ko‘rsatildi':'';
  }catch{}finally{memoryBusy=false;}
},1400);
function memoryPage(){
  const sources=state.sources||snap().sources||[];
  const selected=state.source;
  let body;
  if(state.memoryTab==='wiki'){
    body=state.wikiPages.length ? `<div class="panel-body">${state.wikiPages.map(p=>`<div class="mini-source"><button class="text-link cell-title" data-act="wiki-page" data-name="${esc(p.name)}">${memoryText(p.title)}</button><span>${esc(p.name)}</span></div>`).join('')}</div>` : empty('Wiki bo‘sh','Manbalar o‘rganilganda sahifalar yaratiladi.',null,null,'memory');
  } else if(state.memoryTab==='facts'){
    const facts=state.facts||[];
    body=!state.facts?empty('Faktlar yuklanmoqda','Bilimlar bazasi tekshirilmoqda.',null,null,'memory',true):facts.length?`<div class="table-wrap"><table class="data-table"><thead><tr><th>Mavzu</th><th>Bilim</th><th>Holat</th><th></th></tr></thead><tbody>${facts.map(f=>`<tr><td>${memoryText(f.entity)}<span class="cell-note">${memoryText(f.attribute)}</span></td><td>${memoryText(f.value)}</td><td>${badge(f.status,f.status==='conflict'?'Qarama-qarshi':f.status==='active'?'Tasdiqlangan':f.status)}</td><td>${f.status==='conflict'?button('To‘g‘ri deb belgilash','resolve-fact',{class:'small',extra:`data-id="${esc(f.id)}"` }):''}</td></tr>`).join('')}</tbody></table></div>`:empty('Hozircha faktlar ajratilmagan','Ma’lumot qo‘shing va sozlamalarda o‘rganishni yoqing.',null,null,'memory');
  }else{
    body=sources.length?`<div class="table-wrap"><table class="data-table"><thead><tr><th>Manba</th><th>Turi</th><th>Qo‘shilgan</th><th></th></tr></thead><tbody>${sources.map(s=>`<tr data-act="source-detail" data-id="${esc(s.id||s.source_id)}" ><td><button class="text-link cell-title" data-act="source-detail" data-id="${esc(s.id||s.source_id)}">${memoryText(s.title)}</button><span class="cell-note">${esc(s.trust==='owner'?'Siz qo‘shgansiz':s.trust==='assistant'?'Yordamchi javobi':'Tashqi ma’lumot')}</span></td><td><span class="badge-label">${sourceKind(s.kind||'note')}</span></td><td>${formatDate(s.created_at)}</td><td>${icon('chevron')}</td></tr>`).join('')}</tbody></table></div>`:empty('Manba topilmadi',state.search?'Boshqa so‘z bilan qidirib ko‘ring.':'Birinchi ma’lumotingizni o‘ng tomondagi shakl orqali qo‘shing.',null,null,'memory');
  }
  return `<div class="two-columns"><section class="panel"><div class="panel-head"><div><div class="section-title"><h2>Bilimlar bazasi</h2><span class="count">${snap().memory.sources} manba</span></div><p>${snap().memory.facts} fakt · ${snap().memory.conflicts} qarama-qarshilik</p><small id="memory-translation-status"></small></div>${button(memoryOriginal?'O‘zbekcha ko‘rish':'Asl tilni ko‘rish','memory-language',{class:'small'})}</div><div class="tabs"><button class="${state.memoryTab==='sources'?'active':''}" data-act="memory-tab" data-tab="sources">Manbalar</button><button class="${state.memoryTab==='facts'?'active':''}" data-act="memory-tab" data-tab="facts">Faktlar</button><button class="${state.memoryTab==='wiki'?'active':''}" data-act="memory-tab" data-tab="wiki">Wiki</button></div><form id="search-form" class="toolbar"><label class="search-wrap"><span class="screenreader">Xotiradan qidirish</span>${icon('search')}<input class="search-input" name="query" id="memory-search" value="${esc(state.search)}" placeholder="Xotiradan qidirish…"></label><button type="submit" class="button small">Qidirish</button>${state.search?button('Tozalash','clear-search',{class:'subtle small'}):''}</form>${body}</section><aside>${state.wikiPage?`<section class="panel"><div class="panel-head"><h2>Wiki sahifasi</h2><button class="icon-button" data-act="close-wiki" aria-label="Sahifani yopish">${icon('close')}</button></div><div class="panel-body"><h3>${esc(state.wikiPage.name)}</h3><div class="source-text">${memoryText(state.wikiPage.content)}</div></div></section>`:selected?`<section class="panel"><div class="panel-head"><h2>Manba mazmuni</h2><button class="icon-button" data-act="close-source" aria-label="Manbani yopish">${icon('close')}</button></div><div class="panel-body"><h3>${memoryText(selected.title)}</h3><div class="source-meta"><span>${sourceKind(selected.kind)}</span><span>${formatDate(selected.created_at)}</span></div><div class="source-text">${memoryText(selected.content)}</div>${selected.next_offset?`<div style="margin-top:12px">${button('Davomini yuklash','source-more',{class:'small'})}</div>`:''}<div class="actions">${button('Qidiruvdan chiqarish','forget-source',{class:'small',icon:'trash',extra:`data-id="${esc(selected.id)}"`})}</div><p class="subtle-note" style="margin-top:12px">Chiqarilgan manba javoblarda ishlatilmaydi. Audit va oldingi zaxiralar alohida saqlanadi.</p></div></section>`:memoryForm()}</aside></div>`;
}
function callsPage(){
  const rt=runtime(),data=snap(),d=draft('call',{chat:'',purpose:''});
  const setupIssue = !rt.ready && rt.setup_issue;
  const callHeading = setupIssue ? 'Telegram sozlanishi kerak' : !rt.ready ? 'Telegram xizmati tayyor emas' : callLabel(rt.call);
  const callMessage = setupIssue ? setupIssue.message : rt.call==='connected'
    ? 'Yordamchi hozir suhbatlashmoqda.'
    : !rt.ready ? 'Kiruvchi va chiquvchi qo‘ng‘iroqlar uchun Telegram xizmatini ishga tushiring.'
      : 'Ulangan Telegram akkauntiga qo‘ng‘iroq qiling yoki shu yerdan qo‘ng‘iroq boshlang.';
  const setupAction = setupIssue && state.env==='local'
    ? button('Telegramni sozlash','setup-telegram',{icon:'settings'})
    : !setupIssue && !rt.running && !rt.ready
      ? button('Telegram xizmatini ishga tushirish','start-runtime',{icon:'play',extra:'data-env="'+state.env+'"',disabled:state.busy}) : '';
  return `<div class="page-grid"><div><section class="panel"><div class="panel-head"><h2>Ovozli suhbat</h2><span class="badge-label">${esc(rt.model||data.settings.voice_provider)}</span></div><div class="call-stage"><div class="call-orb" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></div><h2>${callHeading}</h2><p>${esc(callMessage)}</p>${setupAction || badge(rt.call==='connected'?'running':rt.call==='connecting'?'starting':'stopped',rt.call==='connected'?'Audio ulangan':rt.call==='connecting'?'Ulanmoqda':'Kutish holatida')}</div><form id="call-form" class="panel-body" data-form="call"><div class="form-grid"><div class="field"><label for="call-chat">Kimga qo‘ng‘iroq?</label><input id="call-chat" name="chat" value="${fieldValue(d,'chat')}" placeholder="Sizga yoki @username"><small>Bo‘sh qoldirsangiz, sizning akkauntingizga.</small></div><div class="field"><label for="call-purpose">Suhbat maqsadi</label><input id="call-purpose" name="purpose" value="${fieldValue(d,'purpose')}" placeholder="Masalan: uchrashuv vaqtini so‘rash"></div></div><div class="actions">${rt.call!=='idle'?button('Qo‘ng‘iroqni yakunlash','hangup',{class:'danger',icon:'phone',disabled:state.busy}):`<button class="button primary" type="submit" ${!rt.ready||state.busy?'disabled':''}>${icon('phone')}Qo‘ng‘iroq qilish</button>`}</div></form></section><section class="panel"><div class="panel-head"><h2>Audio diagnostikasi</h2></div><div class="panel-body"><dl class="info-list"><div><dt>Qabul qilingan kadrlar</dt><dd>${rt.frames_in||0}</dd></div><div><dt>Ijro qilingan kadrlar</dt><dd>${rt.frames_out||0}</dd></div><div><dt>Bufer yetishmasligi</dt><dd>${rt.playback_underruns||0}</dd></div><div><dt>Eng katta kechikish</dt><dd>${rt.native_max_gap_ms||rt.playback_max_lag_ms||0} ms</dd></div><div><dt>Oxirgi xato</dt><dd>${esc(rt.last_error||setupIssue?.message||'Xato yo‘q')}</dd></div></dl></div></section></div><aside><section class="panel"><div class="panel-head"><h2>Ovoz sozlamalari</h2></div><div class="panel-body"><dl class="info-list"><div><dt>Jonli model</dt><dd>${esc(rt.model||'—')}</dd></div><div><dt>Ovoz</dt><dd>${esc(rt.voice||data.settings.voice)}</dd></div><div><dt>Vazifalar modeli</dt><dd>${esc(rt.task_model||data.settings.hermes_model)}</dd></div></dl><div style="margin-top:18px">${button('Sozlamalarni ochish','nav-settings',{icon:'settings'})}</div></div></section><div class="inline-note" style="margin-top:20px">${icon('shield')}<span>Boshqa suhbatdoshlar sizning huquqlaringizga ega emas. Ular faqat sizga xabar yetkazishni so‘rashi mumkin.</span></div></aside></div>`;
}
function settingsPage(){
  const d = draft('settings', snap().settings);
  const environment = state.env === 'local' ? 'Shu kompyuter' : 'Server';
  const callActive = runtime().call !== 'idle';
  const voices = [...new Set([d.voice, 'Rasalgethi', 'Puck', 'Charon', 'Kore'])];
  return `<section class="panel settings-panel" aria-labelledby="settings-general">
    <header class="panel-head">
      <div><h2 id="settings-general">Yordamchi sozlamalari</h2><p>Muhit · ${environment}</p></div>
    </header>
    <form id="settings-form" data-form="settings">
      <fieldset class="settings-group">
        <legend>Ovoz va qo‘ng‘iroqlar</legend>
        <div class="form-grid">
          <div class="field">
            <label for="settings-provider">Jonli ovoz provayderi</label>
            <select id="settings-provider" name="voice_provider" aria-describedby="settings-provider-hint">
              <option value="gemini" ${d.voice_provider === 'gemini' ? 'selected' : ''}>Gemini 3.8 Live</option>
              <option value="openai" ${d.voice_provider === 'openai' ? 'selected' : ''}>GPT-Live 1</option>
            </select>
            <small id="settings-provider-hint">API kaliti shu muhitda sozlangan bo‘lishi kerak.</small>
          </div>
          <div class="field">
            <label for="settings-voice">Gemini ovozi</label>
            <select id="settings-voice" name="voice">
              ${voices.map(v => `<option ${v === d.voice ? 'selected' : ''}>${esc(v)}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="settings-max">Qo‘ng‘iroq limiti (daqiqa)</label>
            <input type="number" min="1" max="60" id="settings-max" name="max_call_minutes" value="${fieldValue(d,'max_call_minutes')}" required>
          </div>
          <div class="field">
            <label for="settings-openai-max">GPT-Live sinov limiti (daqiqa)</label>
            <input type="number" min="1" max="60" id="settings-openai-max" name="openai_live_max_minutes" value="${fieldValue(d,'openai_live_max_minutes')}" required>
          </div>
        </div>
      </fieldset>
      <fieldset class="settings-group settings-language">
        <legend>Til va javob uslubi</legend>
        <div class="form-grid">
          <div class="field">
            <label for="settings-language">Asosiy til</label>
            <select id="settings-language" name="language">
              ${[['uz','O‘zbekcha'],['ru','Ruscha'],['en','Inglizcha']].map(([key,label]) =>
                `<option value="${key}" ${d.language === key ? 'selected' : ''}>${label}</option>`).join('')}
            </select>
          </div>
          <div class="field">
            <label for="settings-style">Siz bilan muomala uslubi</label>
            <textarea id="settings-style" name="owner_style" rows="3" aria-describedby="settings-style-hint">${fieldValue(d,'owner_style')}</textarea>
            <small id="settings-style-hint">Tanishtirish: “Men Ownerning shaxsiy AI yordamchisiman.”</small>
          </div>
        </div>
      </fieldset>
      <fieldset class="settings-group">
        <legend>Vazifalar va xotira</legend>
        <div class="field">
          <label for="settings-model">Vazifalar modeli</label>
          <input id="settings-model" name="hermes_model" value="${fieldValue(d,'hermes_model')}" aria-describedby="settings-model-hint" required>
          <small id="settings-model-hint">Tanlangan AI provayderida mavjud model nomini kiriting.</small>
        </div>
        <label class="switch-row" for="settings-learning">
          <span><strong id="settings-learning-label">Ma’lumotlardan avtomatik o‘rganish</strong><small id="settings-learning-hint">Manbalardan faktlarni ajratadi va obuna limitlaridan foydalanadi.</small></span>
          <input type="checkbox" role="switch" name="learning_enabled" id="settings-learning" aria-labelledby="settings-learning-label" aria-describedby="settings-learning-hint" ${d.learning_enabled ? 'checked' : ''}>
        </label>
      </fieldset>
      <div class="settings-save">
        <p id="settings-call-hint" ${callActive ? '' : 'hidden'}>Saqlash uchun faol qo‘ng‘iroqni tugating.</p>
        <button class="button primary" type="submit" ${state.busy || callActive ? 'disabled' : ''}>${icon('check')}O‘zgarishlarni saqlash</button>
      </div>
    </form>
  </section>`;
}

function settingsSidebar(){
  const profile = snap();
  return `<aside class="settings-sidebar" aria-label="Qo‘shimcha sozlamalar">
    ${settingsConnections()}
    <section class="panel settings-panel" aria-labelledby="settings-shortcuts">
      <header class="panel-head"><h2 id="settings-shortcuts">Qisqa yo‘llar</h2></header>
      <button type="button" class="button" data-check-release>Yangi versiyani tekshirish</button>
      <button type="button" class="button" data-installation-privacy>Ilova statistikasi</button>
      <button type="button" class="button" data-private-server>Serverni sozlash</button>
      <nav class="settings-shortcuts" aria-labelledby="settings-shortcuts">
        <a href="#calls">${icon('phone')}<span>Telegram qo‘ng‘iroqlari</span>${icon('chevron')}</a>
        <a href="#logs">${icon('log')}<span>Faoliyat jurnali</span>${icon('chevron')}</a>
        <a href="#calendar">${icon('calendar')}<span>Kalendar</span>${icon('chevron')}</a>
      </nav>
    </section>
    ${profile ? `<details class="panel settings-panel settings-service settings-disclosure" id="settings-environment">
      <summary id="settings-environment-summary">Muhit haqida ${icon('down')}</summary>
      <dl class="info-list">
        <div><dt>Ega</dt><dd>${profile.owner ? '@' + esc(profile.owner) : 'Ko‘rsatilmagan'}</dd></div>
        <div><dt>Agent</dt><dd>${profile.agent ? '@' + esc(profile.agent) : 'Ko‘rsatilmagan'}</dd></div>
        <div><dt>Vaqt zonasi</dt><dd>Asia/Tashkent</dd></div>
      </dl>
      <p>Kompyuter va VPS o‘z xotirasi va vazifalariga ega.</p>
    </details>` : ''}
  </aside>`;
}

function settingsLayout(main){
  return `<div class="settings-layout">${settingsSidebar()}${main}</div>`;
}

function logsPage(){const logs=(snap().logs||[]).filter(line=>state.logFilter!=='errors'||/ERROR|WARNING/.test(line));return `<section class="panel"><div class="panel-head"><div><h2>Xizmat qaydlari</h2><p>Oxirgi 80 ta qayd · ${state.env==='local'?'shu kompyuter':'Server'}</p></div><div><label class="screenreader" for="log-filter">Jurnal filtri</label><select class="search-input" style="padding:8px 12px" id="log-filter"><option value="all">Barcha qaydlar</option><option value="errors" ${state.logFilter==='errors'?'selected':''}>Xato va ogohlantirishlar</option></select></div></div><div class="panel-body">${logs.length?`<div class="log-view">${esc(logs.join('\n'))}</div>`:empty('Bu filtrda qayd yo‘q','Xizmat ishlaganida uning qaydlari shu yerda ko‘rinadi.',null,null,'log',true)}</div></section>`;}
function render(){
  renderShell();
  offerTelegramRepair();
  const studio=state.page==='live';
  const agent=state.page==='agent';
  $('#studio').hidden=!studio;
  $('#agent-studio').hidden=!agent;
  $('#page').hidden=studio||agent;
  $('#runtimes').hidden=studio||agent;
  $('#environment-error').hidden=studio||agent;
  const constellation = $('#constellation-slot');
  constellation.hidden = state.page !== 'memory' || state.env !== 'local' || !snap();
  if (!constellation.hidden) connectConstellation();
  if(agent)return;
  if(studio)return;
  const page = $('#page');
  const view = state.env + ':' + state.page;
  const settings = state.page==='settings';
  const data=snap();
  if(!data){
    const record = state.environments[state.env];
    const fallback = record?.configured === false ? '' : record?.error
      ? empty('Ulanish mavjud emas','Muhit holatini yangilang yoki ikkinchi muhitni tanlang.',null,null,'globe')
      : '<div class="loading-surface"><div></div><div></div><div></div></div>';
    setMarkup(page, settings ? settingsLayout(record?.configured===false
      ? empty('Server sozlanmagan','Sozlamalarni ko‘rish uchun “Shu kompyuter” muhitini tanlang.',null,null,'server')
      : fallback) : fallback);
    if(settings) window.updateDesktopConnectionStatuses?.();
    delete page.dataset.view;
    return;
  }
  if(page.dataset.view === view && page.contains(document.activeElement) && document.activeElement?.closest('form')){
    if(settings){
      const callActive=runtime().call!=='idle';
      $('#settings-call-hint').hidden=!callActive;
      $('#settings-form button[type="submit"]').disabled=state.busy||callActive;
      updateHindsightStatus();
    }
    return;
  }
  const scroll=$('#content-scroll').scrollTop;
  try {
    const html=({overview,projects:projectPage,tasks:tasksPage,calendar:calendarPage,memory:memoryPage,calls:callsPage,settings:()=>settingsLayout(settingsPage()),logs:logsPage})[state.page]();
    setMarkup(page,html,settings&&page.dataset.view===view);
    page.dataset.view = view;
    if(settings) {
      updateHindsightStatus();
      window.updateDesktopConnectionStatuses?.();
    }
  } catch (error) {
    delete page.dataset.view;
    setMarkup(page, empty('Sahifa ochilmadi','Ma’lumotni yangilab qayta urinib ko‘ring.','refresh','Yangilash','info'));
    console.error(error);
  }
  $('#content-scroll').scrollTop=scroll;
}
async function poll(){
  try{
    const day=nowKey();if(day!==today){if(state.selectedDay===today)state.selectedDay=day;today=day;}
    const result=await rpc('poll');state.environments=result.environments;state.operation=result.operation;
    render();
  }catch(error){$('#environment-error').innerHTML=`<div class="alert">${icon('info')}<span>${esc(error.message)}</span></div>`;}
}
document.addEventListener('input',event=>{
  const form=event.target.closest('[data-form]');if(!form||!event.target.name)return;
  const key=state.env+':'+form.dataset.form;state.drafts[key] ||= {};
  state.drafts[key][event.target.name]=event.target.type==='checkbox'?event.target.checked:event.target.value;
});
document.addEventListener('change',event=>{
  if(['task-when','task-kind'].includes(event.target.id))$('#workspace-dialog-body').innerHTML=jobForm();
  if(event.target.id==='log-filter'){state.logFilter=event.target.value;event.target.blur();render();}
});
document.addEventListener('keydown',event=>{if(event.key==='Enter'&&event.target.matches('tr[data-act]'))event.target.click();});
document.addEventListener('click',async event=>{
  const node=event.target.closest('[data-act]');if(!node||node.disabled)return;
  event.preventDefault();const action=node.dataset.act;
  try{
    if(action.startsWith('nav-'))return navigate(action.slice(4));
    if(action==='setup-telegram'){window.dispatchEvent(new Event('setup-telegram-account'));return;}
    if(action==='select-env'){
      state.env=node.dataset.env;
      state.sources=state.source=state.facts=null;
      state.file=null;
      render();
      dispatchEvent(new Event('a01-environment-change'));
      return;
    }
    if(action==='refresh'){await rpc('refresh');toast('Ma’lumotlar yangilanmoqda');return;}
    if(action==='start-runtime'||action==='stop-runtime'){
      if(action==='start-runtime'){state.env=node.dataset.env;state.sources=state.source=state.facts=null;state.file=null;render();}
      const result=await rpc(action==='start-runtime'?'runtime-start':'runtime-stop',{environment:node.dataset.env});
      await poll();return;
    }
    if(action==='dismiss-operation'){state.hiddenOperation=state.operation.updated_at;renderOperation();return;}
    if(action==='task-filter'){state.taskFilter=node.dataset.filter;render();return;}
    if(action==='new-task'||action==='new-day-task'){
      if(action==='new-day-task'){const d=draft('task',{kind:'task',text:'',repeat:'once'});d.at=state.selectedDay+'T09:00';d.when='later';}
      if(state.page!=='tasks')navigate('tasks');
      openWorkspace('Vazifa qo‘shish',jobForm());$('#task-text').focus();return;
    }
    if(action==='job-detail'){state.job=node.dataset.id;navigate('tasks');return;}
    if(action==='close-job'){state.job=null;render();return;}
    if(action==='open-job-file'){await rpc('office-open-file',{path:node.dataset.path});return;}
    if(action==='cancel-job'){await mutate('desktop-job',{op:'cancel',id:node.dataset.id},'Vazifa bekor qilindi');return;}
    if(action==='stop-rule'){await mutate('workflow-stop',{id:node.dataset.id},'Qoida to‘xtatildi');return;}
    if(action==='stop-mission'){await mutate('agent',{op:'unwatch',id:node.dataset.id},'Kuzatish to‘xtatildi');return;}
    if(action==='toggle-pause'){await mutate('agent',{op:snap().paused?'resume':'pause'},snap().paused?'Avtomatik ishlar davom etmoqda':'Yangi avtomatik ishlar pauzaga qo‘yildi');return;}
    if(action==='select-day'){state.selectedDay=node.dataset.date;if(state.page!=='calendar')navigate('calendar');else render();return;}
    if(action==='month-prev'||action==='month-next'){state.calendar=new Date(state.calendar.getFullYear(),state.calendar.getMonth()+(action==='month-prev'?-1:1),1,12);render();return;}
    if(action==='calendar-today'){state.calendar=new Date(today+'T12:00:00');state.selectedDay=today;render();return;}
    if(action==='memory-language'){memoryOriginal=!memoryOriginal;render();return;}
    if(action==='new-memory'){state.source=null;navigate('memory');setTimeout(()=>$('#memory-title')?.focus(),0);return;}
    if(action==='source-detail'){state.source=await rpc('memory-source',{id:node.dataset.id});navigate('memory');return;}
    if(action==='source-more'){const more=await rpc('memory-source',{id:state.source.id,offset:state.source.next_offset});state.source.content+=more.content;state.source.next_offset=more.next_offset;render();return;}
    if(action==='close-source'){state.source=null;render();return;}
    if(action==='memory-tab'){state.memoryTab=node.dataset.tab;state.wikiPage=null;if(state.memoryTab==='facts')state.facts=(await rpc('memory-facts',{query:state.search})).facts;if(state.memoryTab==='wiki')state.wikiPages=(await rpc('memory-wiki-pages')).pages;render();return;}
    if(action==='wiki-page'){state.wikiPage=await rpc('memory-wiki-page',{name:node.dataset.name});state.source=null;render();return;}
    if(action==='close-wiki'){state.wikiPage=null;render();return;}
    if(action==='clear-search'){state.search='';state.sources=null;if(state.memoryTab==='facts')state.facts=(await rpc('memory-facts')).facts;if(state.memoryTab==='wiki')state.wikiPages=(await rpc('memory-wiki-pages')).pages;render();return;}
    if(action==='pick-folder'){const r=await rpc('pick-folder');if(!r.cancelled){toast('Papka kuzatuvga qo‘shildi');await poll();}return;}
    if(action==='unwatch-folder'){await mutate('memory-folder-remove',{path:node.dataset.path},'Papka kuzatuvi to‘xtatildi');return;}
    if(action==='pick-file'){const result=await rpc('pick-file');if(!result.cancelled)state.file=result;document.activeElement?.blur();render();return;}
    if(action==='import-file'){const result=await mutate('import-file',{token:state.file.token},'Fayl xotiraga qo‘shildi');if(result)state.file=null;document.activeElement?.blur();render();return;}
    if(action==='forget-source'){
      if(await confirmAction('Manba qidiruvdan chiqarilsinmi?','Yordamchi bu ma’lumotni javoblarida ishlatmaydi. Audit va avvalgi zaxiralar saqlanadi.')){
        if(await mutate('memory-forget',{id:node.dataset.id},'Manba qidiruvdan chiqarildi')){state.source=null;state.sources=null;render();}}
      return;
    }
    if(action==='resolve-fact'){
      if(await confirmAction('Shu faktni to‘g‘ri deb belgilaysizmi?','Ushbu qiymat joriy deb olinadi. Boshqa qarama-qarshi qiymatlar avvalgi ma’lumot sifatida saqlanadi.'))await mutate('memory-resolve',{id:node.dataset.id},'Fakt tasdiqlandi');
      state.facts=(await rpc('memory-facts',{query:state.search})).facts;render();return;
    }
    if(action==='hangup'){await mutate('hangup',{},'Qo‘ng‘iroq yakunlanmoqda');return;}
  }catch(error){toast(error.message,true);}
});
document.addEventListener('submit',async event=>{
  const form=event.target;if(!['task-form','memory-form','search-form','call-form','settings-form'].includes(form.id))return;
  event.preventDefault();if(!form.reportValidity())return;
  const data=Object.fromEntries(new FormData(form));
  document.activeElement?.blur();
  if(form.id==='task-form'){
    if(state.env==='local' && data.kind==='task'){
      try {if(!await window.requireDesktopSetup('ai')) return;}
      catch(error){toast(error.message,true);return;}
    }
    const now=data.when==='now';
    const when=now?{now,at:new Date(Date.now()+8000).toISOString()}:{local_at:data.at};
    if(await mutate('desktop-job',{op:'schedule',kind:data.kind,...when,text:data.text,repeat:data.repeat},'Vazifa navbatga qo‘shildi')){delete state.drafts[state.env+':task'];$('#workspace-dialog').close();render();}
  }else if(form.id==='memory-form'){
    if(await mutate('memory-text',data,'Ma’lumot xotiraga saqlandi')){delete state.drafts[state.env+':memory'];render();}
  }else if(form.id==='search-form'){
    state.search=data.query.trim();
    try{if(state.memoryTab==='wiki'){state.wikiPages=(await rpc('memory-wiki-pages')).pages.filter(p=>p.title.toLowerCase().includes(state.search.toLowerCase()));}else if(state.memoryTab==='facts')state.facts=(await rpc('memory-facts',{query:state.search})).facts;else state.sources=state.search?(await rpc('memory-search',{query:state.search})).results:null;render();}catch(error){toast(error.message,true);}
  }else if(form.id==='call-form'){
    await mutate('call',{chat:data.chat.trim()||snap().owner,purpose:data.purpose},'Qo‘ng‘iroq boshlandi; ulanish holatini kuzating');
  }else if(form.id==='settings-form'){
    if(runtime().call!=='idle')return;
    const environment=state.env;
    data.max_call_minutes=Number(data.max_call_minutes);data.openai_live_max_minutes=Number(data.openai_live_max_minutes);
    data.learning_enabled=form.elements.learning_enabled.checked;
    if(await mutate('settings-save',data,'Sozlamalar saqlandi')){
      const profile=state.environments[environment]?.data;
      if(profile) profile.settings={...profile.settings,...data};
      delete state.drafts[environment+':settings'];render();
    }
  }
});
window.addEventListener('hashchange',()=>{
  const page=location.hash.slice(1);
  if(!pages[page])return;
  const resetScroll=page!==state.page&&(page==='settings'||state.page==='settings');
  state.page=page;render();
  if(resetScroll)$('#content-scroll').scrollTop=0;
});
let started=false;
function start(){if(started)return;started=true;const page=location.hash.slice(1);if(pages[page])state.page=page;$('#desktop-browser-notice').hidden=true;renderShell();poll();setInterval(()=>{if(!document.hidden)poll();},2000);}
window.addEventListener('pywebviewready',start);
if(window.pywebview?.api)start();
else setTimeout(()=>{
  if(started)return;
  $('#page').hidden=true;
  $('#runtimes').hidden=true;
  $('#desktop-browser-notice').hidden=false;
  $('#connection-note').textContent='Desktop ilova kerak';
},1700);
