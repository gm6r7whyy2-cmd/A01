(() => {
  const dialog = document.querySelector('#desktop-setup');
  const panel = dialog.querySelector('#setup-panel');
  const feedback = dialog.querySelector('#setup-feedback');
  const next = dialog.querySelector('#setup-next');
  const steps = ['Kompyuter ruxsatlari', 'AI hisobingiz', 'OpenRouter', 'Jonli ovoz',
    'Telegram bot', 'Telegram akkaunt', 'Instagram va Google', 'VPS server'];
  let step = 0;
  let status = null;
  let pending = false;
  let botLink = '';
  let provider = 'openai-codex';
  let voice = 'gemini';
  let telegramOnly = false;
  let botOnly = false;
  let repairTelegram = false;

  const link = (text,url) => '<button type="button" class="setup-link" data-url="' + esc(url) + '">' + text + '</button>';
  const action = (text, operation, extra='') =>
    '<button type="button" class="button" data-setup-action="' + operation + '" ' + extra + '>' + text + '</button>';
  const field = (title,name,placeholder='',type='text',value='') => '<label>' + title + '<input name="' + name +
    '" type="' + type + '" value="' + esc(value) + '" placeholder="' + esc(placeholder) + '" autocomplete="off"></label>';
  const read = name => panel.querySelector('[name="' + name + '"]')?.value.trim() || '';
  const clear = (...names) => names.forEach(name => {const input=panel.querySelector('[name="' + name + '"]');if(input)input.value='';});

  function content() {
    switch(step) {
    case 0:
      return '<p>Jarvis tinglashi, ekranni ko‘rishi yoki tugmalarni bosishi uchun kerakli ruxsatlarni belgilang.</p>' +
        [['microphone','Mikrofon'],['screen','Ekranni ko‘rish'],['control','Kursor va klaviatura']].map(([name,label]) =>
          '<label class="setup-check"><input type="checkbox" data-permission="' + name + '" ' +
            (status.permissions[name]?'checked':'') + '>' + label + '</label>').join('') +
        (status.platform==='win32' ? action('Windows mikrofon sozlamalari','microphone-settings') : '');
    case 1:
      return '<p>Jarvisga topshiriqlarni tushunadigan AI hisobini ulang.</p><label>Hisob<select name="provider">' +
        [['openai-codex','ChatGPT obunasi'],['anthropic','Claude API']].map(([id,label]) =>
          '<option value="' + id + '" ' + (provider===id?'selected':'') + '>' + label + '</option>').join('') +
        '</select></label>' +
        (provider==='openai-codex' ? '<p>Rasmiy sahifada ChatGPT hisobingizga kirasiz. Qurilma kodi chiqsa, o‘sha sahifaga kiriting.</p>' :
        '<p>Provayder hisobingizdan yaratilgan API kalitini kiriting.</p>' + field('API kaliti','key','','password') +
        link('Claude Console','https://platform.claude.com/')) +
        '<details><summary>Model sozlamasi</summary>' + field('Model','model','','text',
          status.provider===provider ? status.ai_model : ({'openai-codex':'gpt-6.1-terra',anthropic:'claude-sonnet-4-6'})[provider]) + '</details>' +
        action('Hisobni ulash','connect-ai') + ' ' + action('AI javobini sinash','ai-test') +
        '<div id="setup-auth"></div>';
    case 2:
      return '<p>OpenRouter turli GPT, Claude, Gemini va boshqa modellarga bitta kalit orqali ulanish imkonini beradi.</p>' +
        field('OpenRouter API kaliti','key','','password') + link('OpenRouter kalit yaratish sahifasi','https://openrouter.ai/keys') +
        '<details><summary>Model sozlamasi</summary>' + field('Model','model','','text',status.router_model) + '</details>' +
        action('Kalitni tekshirish','router') + ' ' + action('Topshiriqlarda OpenRouter’ni ishlatish','router-select');
    case 3:
      return '<p>Jonli suhbat uchun Gemini Live yoki OpenAI Realtime API kalitini ulang. Ikkalasi ham ekran bilan ishlash rejimlarini qo‘llaydi.</p>' +
        '<label>Jonli ovoz<select name="voice" aria-label="Jonli ovoz provayderi"><option value="gemini"' + (voice==='gemini'?' selected':'') + '>Gemini Live</option>' +
        '<option value="openai"' + (voice==='openai'?' selected':'') + '>OpenAI Realtime</option></select></label>' +
        field('Jonli ovoz API kaliti','key',voice==='openai' ? 'OpenAI Platform kaliti' : 'Google AI Studio kaliti · AQ. yoki AIza','password') +
        (voice==='openai' ? link('OpenAI API kaliti','https://platform.openai.com/api-keys') :
          link('Gemini API kaliti','https://aistudio.google.com/apikey')) +
        '<details><summary>Model sozlamasi</summary>' + field('Ovoz modeli','model','','text',
          voice==='openai' ? status.openai_model : status.gemini_model) + '</details>' +
        action('Jonli ulanishni tekshirish','voice') + action('Ovozni keyin ulash','skip-optional');
    case 4:
      return '<p>BotFather’da bot yarating, tokenni kiriting va botni o‘zingizning Telegram hisobingizga bog‘lang.</p>' +
        link('Telegram’da BotFather’ni ochish','https://t.me/BotFather') + field('Bot tokeni','key','','password') +
        action('Bot tokenini tekshirish','bot') + (botOnly ? '' : action('Botni keyin ulash','skip-optional')) +
        (botLink ? '<p>Telegram’da botni oching, <strong>Start</strong> tugmasini bosing va bu yerga qayting.</p>' +
          link('Telegram’da botni ochish',botLink) + action('Bog‘lanishni tekshirish','bot-pair') : '') +
        (botOnly && status.bot && !status.bot_vps && !botLink
          ? action(status.bot_running ? 'Botni to‘xtatish' : 'Botni ishga tushirish', status.bot_running ? 'bot-stop' : 'bot-start') : '');
    case 5: {
      const phase = status.telegram_phase;
      if(status.telegram_connected) return '<p id="setup-telegram-state"></p>' +
        (telegramOnly ? action('Telegram xizmatini ishga tushirish','telegram-service-start') : '');
      if(phase==='owner') return action('Shu akkauntdan foydalanish','telegram-self') +
        field('Boshqa akkauntdan boshqarish uchun @username','username') + action('Boshqa egani ulash','telegram-owner');
      if(phase==='code' || phase==='password') return (phase==='code' ? field('Telegram tasdiqlash kodi','code','','password') :
        field('Telegram ikki bosqichli paroli','password','','password')) + action('Tasdiqlash','telegram-verify');
      if(repairTelegram) return '<p>Mavjud Telegram sessiyasi topildi. API ID va API Hash’ni kiritib, shu sessiyani tekshiring.</p>' +
        link('Telegram API development tools','https://my.telegram.org/apps') + field('Telegram API ID','api_id') +
        field('Telegram API Hash','api_hash','','password') + action('Sessiyani tiklash','telegram-repair') +
        action('Boshqa usulda ulash','telegram-full-setup');
      return '<p>Shaxsiy Telegram akkauntingizni yoki yordamchi uchun ajratilgan akkauntni ulang.</p>' +
        link('Telegram API development tools','https://my.telegram.org/apps') + field('Telegram API ID','api_id') +
        field('Telegram API Hash','api_hash','','password') + field('Yordamchi akkauntining telefoni','phone','+998', 'tel') +
        action('Telegram kodini olish','telegram-code');
    }
    case 6:
      return '<details><summary>Instagram</summary><p>Professional Creator yoki Business akkaunt uchun Meta tokeni. Jarvis profil va obunachilar sonini o‘qiy oladi.</p>' +
        link('Meta ilova sozlamalari','https://developers.facebook.com/apps/') + field('Instagram access token','key','','password') +
        action('Instagramni tekshirish','instagram') + '</details><details><summary>Gmail, Google Calendar va Sheets</summary>' +
        '<p>Google Cloud’dagi Desktop app OAuth JSON faylini tanlang. Jarvis xat mavzulari va yaqin tadbirlarni o‘qiy oladi.</p>' +
        link('Google Cloud OAuth sozlamalari','https://console.cloud.google.com/auth/clients') +
        '<label class="setup-check"><input type="checkbox" value="gmail" name="google-service" checked> Gmail</label>' +
        '<label class="setup-check"><input type="checkbox" value="calendar" name="google-service" checked> Google Calendar</label>' +
        '<label class="setup-check"><input type="checkbox" value="sheets" name="google-service"> Google Sheets · hisobot yozish</label>' +
        action('Google hisobini ulash','google') + action('Gmailni tekshirish','google-gmail') +
        action('Kalendarni tekshirish','google-calendar') + '</details><pre id="setup-account-result" hidden></pre>';
    case 7:
      return '<p>Ixtiyoriy. Linux VPS’da Docker va Docker Compose tayyor bo‘lsa, Telegram bot kompyuter o‘chiq bo‘lganda ham ishlaydi.</p>' +
        '<details><summary>VPS’ga o‘rnatish</summary><p>Bot sozlamalari va OpenRouter yoki Claude API kaliti VPS’ga uzatiladi. VPS panelidagi SSH fingerprint’ni solishtiring.</p>' +
        field('VPS IP manzili','host') + field('SSH foydalanuvchisi','user','ubuntu') +
        field('SSH porti','port','','text','22') + field('SSH paroli','password','','password') +
        action('SSH fingerprint’ni ko‘rish','vps-probe') + '<p id="setup-fingerprint"></p>' +
        '<label class="setup-check"><input type="checkbox" name="fingerprint"> Fingerprint VPS panelidagi qiymatga mos</label>' +
        '<label class="setup-check"><input type="checkbox" name="vps_media"> Media tahlili uchun Gemini kalitini shu VPS’ga yuborish</label>' +
        action('Botni VPS’ga o‘rnatish','vps-deploy') + '</details>' +
        (!status.bot || status.bot_vps ? '' : '<label class="setup-check"><input type="checkbox" name="start-bot" checked> Botni shu kompyuterda ishga tushirish</label>') +
        (status.telegram_connected && !status.telegram_running ? '<label class="setup-check"><input type="checkbox" name="start-telegram" checked> Telegram akkaunt xizmatini shu kompyuterda ishga tushirish</label>' : '') +
        (status.bot_running ? action('Mahalliy botni to‘xtatish','bot-stop') : '');
    }
  }

  function render() {
    dialog.querySelector('#setup-progress').textContent = telegramOnly || botOnly ? '' : (step + 1) + ' / ' + steps.length;
    dialog.querySelector('#setup-title').textContent = steps[step];
    panel.innerHTML = content();
    dialog.querySelector('#setup-back').hidden = telegramOnly || botOnly;
    dialog.querySelector('#setup-back').disabled = step === 0;
    refreshLabels();
  }

  function refreshLabels() {
    next.textContent = telegramOnly || botOnly ? 'Yopish' :
      step === 7 ? 'Sozlashni yakunlash' : [2,5,6].includes(step) ? 'Davom etish' : 'Keyingi qadam';
    next.disabled = pending || (!botOnly && !telegramOnly && ((step===1 && !status.ai_verified) || (step===3 && !status.voice_ready) ||
      (step===4 && !status.bot) || (step===7 && status.deploy.phase==='working')));
    const telegramState = panel.querySelector('#setup-telegram-state');
    if (telegramState) {
      telegramState.textContent = status.telegram_ready ? 'Telegram xizmati ishlayapti.' : status.telegram_running ?
        'Telegram xizmati ishga tushmoqda.' : 'Akkaunt ulandi. Xabar va qo‘ng‘iroqlarni qabul qilish uchun xizmatni ishga tushiring.';
      const startTelegram = panel.querySelector('[data-setup-action="telegram-service-start"]');
      if (startTelegram) startTelegram.hidden = status.telegram_running;
    }
    const auth = panel.querySelector('#setup-auth');
    if(auth) {
      const login = status.auth;
      const markup = (login.phase==='waiting' ? '<p>ChatGPT tasdig‘i kutilmoqda.</p>' : '') +
        (login.code ? '<p>Qurilma kodi <strong>' + esc(login.code) + '</strong></p>' : '') +
        (login.urls || []).map(url => link('Rasmiy ChatGPT sahifasini ochish',url)).join(' ') +
        (login.phase==='waiting' ? action('Kirishni bekor qilish','ai-cancel') : '') +
        (login.phase==='connected' && !status.ai_verified ? '<p>Hisob ulandi. AI javobini sinang.</p>' : '') +
        (login.phase==='error' ? '<p>Kirish tugamadi. Hisob sozlamalarini tekshirib qayta urinib ko‘ring.</p>' : '');
      if(auth.dataset.markup !== markup) {auth.innerHTML=markup;auth.dataset.markup=markup;}
    }
    let note = '';
    if(step===1 && status.ai_verified) note = 'AI javobi tekshirildi.';
    if(step===2 && status.router) note = 'OpenRouter kaliti saqlangan.';
    if(step===3 && status.voice_ready) note = 'Jonli ovoz ulangan.';
    if(step===4 && status.bot) note = 'Bot ulangan · @' + status.bot;
    if(step===6) note = status.google.message || (status.google.phase==='waiting' ? 'Google tasdig‘i kutilmoqda.' :
      [status.instagram?'Instagram ulangan':'', ...status.google_services].filter(Boolean).join(' · '));
    if(step===7) note = status.deploy.message || (status.bot_vps ? 'Bot VPS’da · ' + status.bot_vps : '');
    dialog.querySelector('#setup-saved').textContent = note;
  }

  async function refresh() {
    status = await rpc('setup-status');
    document.querySelector('#first-setup').hidden = Boolean(status.desktop_completed);
    if(dialog.open) refreshLabels();
  }
  async function open(resume = false, calls = false, accounts = false, bot = false) {
    if(dialog.open) return;
    try {
      await refresh();
      telegramOnly = calls;
      botOnly = bot;
      repairTelegram = calls && status.telegram_repair_available && !status.telegram_connected;
      step = bot ? 4 : accounts ? 1 : calls ? 5 : resume === true && status.ai_verified && !status.voice_ready ? 3 : 0;
      provider = status.provider === 'anthropic' ? 'anthropic' : 'openai-codex';
      voice = status.voice_provider;
      feedback.textContent = '';
      render();
      dialog.showModal();
    } catch(error) { toast(error.message,true); }
  }
  async function busy(work, message='Tekshirilmoqda…') {
    if(pending) return;
    pending = true;
    feedback.textContent = message;
    refreshLabels();
    try { const result=await work(); feedback.textContent = result || ''; await refresh(); }
    catch(error) { feedback.textContent = error.message; }
    finally { pending=false; refreshLabels(); }
  }
  const call = (name,args={}) => rpc('setup-'+name,args);
  dialog.addEventListener('click', event => {
    if(pending) return;
    const target = event.target.closest('button');
    if(!target) return;
    if(target.dataset.url) {call('open-link',{url:target.dataset.url}).catch(e=>feedback.textContent=e.message);return;}
    if(target.id==='setup-close') {dialog.close();return;}
    if(target.id==='setup-back' || target.id==='setup-next') {
      if(telegramOnly || botOnly) {
        dialog.close();
        rpc('refresh',{environment:'local'}).then(poll).catch(e=>toast(e.message,true));
        return;
      }
      if(target.id==='setup-back') step--;
      else if(step===7) {
        const startBot = panel.querySelector('[name=start-bot]')?.checked || false;
        const startTelegram = panel.querySelector('[name=start-telegram]')?.checked || false;
        busy(async()=>{await call('finish',{start_bot:startBot,start_telegram:startTelegram});dialog.close();});return;
      } else if(step===5) {
        busy(async()=>{await call('telegram-cancel');step++;render();});return;
      } else step++;
      feedback.textContent='';render();return;
    }
    const operation = target.dataset.setupAction;
    if(!operation) return;
    if(operation==='skip-optional' && [3,4].includes(step)){step++;feedback.textContent='';render();return;}
    if(operation==='telegram-full-setup') {repairTelegram=false;feedback.textContent='';render();return;}
    busy(async()=>{
      if(operation==='connect-ai' || operation==='router-select') {
        const choice=operation==='router-select'?'openrouter':provider;
        const data={provider:choice,model:read('model'),key:read('key')};clear('key');
        if(!status.hermes_installed) {feedback.textContent='AI moduli yuklanmoqda. Bu bir necha daqiqa olishi mumkin.'; await call('ai-install');}
        await call('ai-connect',data);
        return choice==='openai-codex'?'Rasmiy kirish sahifasi tayyorlanmoqda.':'AI javobi muvaffaqiyatli tekshirildi.';
      }
      if(operation==='ai-test') return (await call('ai-test')).text;
      if(operation==='voice') {
        await call('voice',{provider:voice,model:read('model'),key:read('key')});
        clear('key');
        return 'Jonli ulanish tasdiqlandi.';
      }
      if(operation==='router') {
        const data={model:read('model'),key:read('key')};clear('key');
        await call(operation,data);return 'Ulanish tasdiqlandi.';
      }
      if(operation==='bot') {
        const key=read('key');clear('key');
        const result=await call('bot',{key});botLink=result.link||'';render();return result.paired?'Bot ulangan.':'Telegram’da bog‘lashni yakunlang.';
      }
      if(operation==='bot-pair') {
        const result=await call('bot-pair');
        if(result.paired) {botLink='';await refresh();render();return 'Bot hisobingizga bog‘landi.';}
        return 'Hali Start bosilmagan. Telegram’ni ochib qayta tekshiring.';
      }
      if(operation==='bot-start' || operation==='bot-stop') {
        await call(operation);
        await refresh();render();
        return operation==='bot-start' ? 'Bot xizmati ishga tushirilmoqda.' : 'Bot xizmati to‘xtatildi.';
      }
      if(operation==='telegram-service-start') {
        await rpc('runtime-start',{environment:'local'});
        dialog.close();
        await poll();
        return;
      }
      if(operation.startsWith('telegram-')) {
        const data=Object.fromEntries(['api_id','api_hash','phone','code','password','username'].map(name=>[name,read(name)]));
        if(operation==='telegram-self') data.username='me';
        await call(operation==='telegram-self'?'telegram-owner':operation,data);clear('api_hash','code','password');
        await refresh();render();return 'Telegram ma’lumoti tasdiqlandi.';
      }
      if(operation==='instagram' || operation==='google-gmail' || operation==='google-calendar') {
        const key=read('key');clear('key');
        const result=await call(operation==='instagram'?operation:'google-read',{key,name:operation.slice(7)});
        const output=panel.querySelector('#setup-account-result');
        output.hidden=false;output.textContent=JSON.stringify(result,null,2);
      } else if(operation==='google') {
        const services=[...panel.querySelectorAll('[name=google-service]:checked')].map(el=>el.value);
        await call('google',{services});
      } else if(operation==='vps-probe' || operation==='vps-deploy') {
        const fingerprint=panel.querySelector('#setup-fingerprint');
        const fields={host:read('host'),port:read('port'),user:read('user')};
        if(operation==='vps-probe') {
          panel.querySelector('[name=fingerprint]').checked=false;
          fingerprint.textContent=(await call(operation,fields)).fingerprint;
          return 'Server fingerprint’ini VPS paneli bilan solishtiring.';
        }
        if(!panel.querySelector('[name=fingerprint]').checked || !fingerprint.textContent)
          throw new Error('Avval SSH fingerprint’ni solishtirib, katakchani belgilang.');
        fields.fingerprint=fingerprint.textContent;
        fields.media_analysis=panel.querySelector('[name=vps_media]').checked;
        fields.password=read('password');clear('password');
        await call(operation,fields);
      } else {
        await call(operation);
      }
    });
  });
  panel.addEventListener('change', event=>{
    if(event.target.name==='provider') {provider=event.target.value;render();return;}
    if(event.target.name==='voice') {voice=event.target.value;render();return;}
    if(!event.target.dataset.permission) return;
    const checked=event.target.checked, name=event.target.dataset.permission;
    event.target.disabled=true;
    busy(async()=>{await call(checked?'permission':'permission-off',{name});return checked?'Ruxsat tekshirildi.':'Ruxsat o‘chirildi.';})
      .finally(()=>{event.target.checked=!!status.permissions[name];event.target.disabled=false;});
  });
  dialog.addEventListener('cancel', event=>{if(pending)event.preventDefault();});
  document.querySelector('#open-desktop-setup').addEventListener('click',open);
  document.querySelector('#first-setup').addEventListener('click',()=>open(true));
  addEventListener('setup-ai-account', () => open(false,false,true));
  addEventListener('setup-telegram-account', () => open(false, true));
  addEventListener('setup-telegram-bot', () => open(false, false, false, true));
  let started = false;
  async function start() {
    if(started) return;
    started=true;
    try { await refresh(); document.body.dataset.setupReady='true'; }
    catch(error) {toast(error.message,true);}
  }
  addEventListener('pywebviewready',start);
  if(window.pywebview?.api) start();
  setInterval(()=>{if(dialog.open && !document.hidden && !pending)refresh().catch(()=>{});},2200);
})();
