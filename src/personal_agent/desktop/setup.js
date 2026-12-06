(() => {
  const dialog = document.querySelector('#desktop-setup');
  const panel = dialog.querySelector('#setup-panel');
  const feedback = dialog.querySelector('#setup-feedback');
  const next = dialog.querySelector('#setup-next');
  const back = dialog.querySelector('#setup-back');
  const close = dialog.querySelector('#setup-close');
  const title = dialog.querySelector('#setup-title');
  const progress = dialog.querySelector('#setup-progress');
  const runtimeBars = [...document.querySelectorAll('[data-runtime-bar]')];
  const sections = {
    ai: ['AI hisobini ulang', 'A01’ga yozish va topshiriq berish'],
    connections: ['Ulanishlar'],
  };
  const providers = {'openai-codex':'ChatGPT obunasi', 'anthropic-subscription':'Claude Max obunasi',
    anthropic:'Claude API kaliti', openrouter:'OpenRouter'};
  const voiceProviders = {gemini:'Gemini Live', openai:'OpenAI Realtime', openrouter:'OpenRouter'};
  const googleServices = {gmail:'Gmail', calendar:'Google Calendar', sheets:'Google Sheets'};
  const permissions = [
    ['microphone', 'Mikrofon', 'Jonli suhbatda ovozingizni eshitish'],
    ['screen', 'Ekranni ko‘rish', 'Ekrandagi savollarga javob berish'],
    ['control', 'Kursor va klaviatura', 'Ruxsat bergan amallaringizni bajarish'],
  ];
  const optionalPermissions = [
    ['wake', 'Qarsak bilan uyg‘otish', 'A01 ochiq turganda qarsak chaling va «Salom, Agent 01» deng. Faqat qarsakdan keyingi qisqa ovoz tanlangan xizmatga yuboriladi.'],
    ['telegram_control', 'Telegram orqali boshqarish', 'Ulangan egasining shaxsiy Telegram chatidan yoki Saqlangan xabarlardan /kompyuter buyrug‘ini qabul qilish. A01 ochiq, ish stoli qulfdan ochilgan bo‘lsin.'],
  ];
  let permissionStep = false;
  let view = 'ai';
  let mode = 'wizard';
  let startServices = {};
  let status = null;
  let runtimeStatus = null;
  let pending = false;
  let botLink = '';
  let provider = 'openai-codex';
  let voice = 'gemini';
  let chatVoice = 'gemini';
  let routerModels, routerSpeech;
  const catalogLoads = new Map();
  let repairTelegram = false;
  let preparingRuntime = false;
  let runtimeError = '';

  const link = (text,url) => '<button type="button" class="setup-link" data-url="' + esc(url) + '">' + text + '</button>';
  const action = (text, operation, extra='') =>
    '<button type="button" class="button" data-setup-action="' + operation + '" ' + extra + '>' + text + '</button>';
  const systemSettings = (name, text) => '<button type="button" class="setup-link" data-setup-action="permission-settings" ' +
    'data-system-pane="' + name + '">' + text + '</button>';
  const field = (title,name,placeholder='',type='text',value='') => '<label>' + title + '<input name="' + name +
    '" type="' + type + '" value="' + esc(value) + '" placeholder="' + esc(placeholder) + '" autocomplete="off"></label>';
  function modelOptions(models, selected) {
    const rows = models.map(model => typeof model === 'string' ? {id:model, name:model} : model);
    if (selected && !rows.some(row => row.id === selected)) rows.unshift({id:selected, name:selected});
    return rows.map(({id, name}) => '<option value="' + esc(id) + '"' + (selected===id ? ' selected' : '') +
      '>' + esc(name) + '</option>').join('');
  }
  const select = (label, name, models, selected='') => '<label>' + label + '<select name="' + name + '">' +
    modelOptions(models || [], selected) + '</select></label>';
  const read = name => panel.querySelector('[name="' + name + '"]')?.value.trim() || '';
  const clear = (...names) => names.forEach(name => {const input=panel.querySelector('[name="' + name + '"]');if(input)input.value='';});
  const selectedProvider = () => status.provider === 'anthropic' && status.ai_auth_mode === 'oauth'
    ? 'anthropic-subscription' : status.provider;
  const aiVerified = () => status.ai_verified && status.hermes_ready && selectedProvider() === provider;
  const aiWaiting = () => status.auth.phase === 'waiting';
  const routerVoiceOptions = model => routerSpeech?.tts.find(row=>row.id===model)?.voices || [];
  const permissionCheck = ([name,label,description]) =>
    '<label class="setup-check setup-permission"><input type="checkbox" data-permission="' + name + '" ' +
    (status.permissions[name]?'checked':'') + ' aria-label="' + label + '" aria-describedby="permission-desc-' + name + '">' +
    '<span class="setup-permission-copy"><strong>' + label + '</strong><small id="permission-desc-' + name +
    '">' + description + '</small></span>' + setupStateMarker('permission-' + name) + '</label>';

  function content() {
    switch(view) {
    case 'connections':
      return (mode==='wizard' ? '<p>Matnli suhbat tayyor. Kerakli ulanishlarni tanlang.</p>' : '') +
        desktopConnectionRows(mode==='wizard' ? Object.keys(desktopConnections).filter(name => name !== 'ai') :
          Object.keys(desktopConnections)) + '<div id="setup-start-services" hidden></div>';
    case 'permissions':
      return (status.platform==='darwin'
        ? '<p>System Settings → Privacy &amp; Security bo‘limida A01’ga kerakli ruxsatlarni bering. Ekran ruxsatidan keyin A01’ni qayta oching.</p>' +
          '<div class="setup-system-links">' + systemSettings('microphone','Microphone sozlamalari') +
          systemSettings('screen','Screen &amp; System Audio Recording sozlamalari') +
          systemSettings('control','Accessibility sozlamalari') + '</div>'
        : status.platform==='win32' ? '<p>Windows mikrofon sozlamalarida «Let desktop apps access your microphone» bandini yoqing. Ekran, kursor va klaviatura ruxsatlarini shu oynada yoqing.</p>' +
          '<div class="setup-system-links">' + systemSettings('microphone','Mikrofon sozlamalarini ochish') +
          systemSettings('sound','Ovoz qurilmalari sozlamalari') + '</div>'
        : '') + action('Kompyuter ruxsatlarini tekshirish','permission-all','data-primary') +
        '<div class="setup-permission-list">' + permissions.map(permissionCheck).join('') + '</div>' +
        '<h3>Qo‘shimcha boshqaruv</h3><div class="setup-permission-list">' +
        optionalPermissions.map(permissionCheck).join('') + '</div>';
    case 'ai': {
      const defaults = {'openai-codex':'gpt-6.1-terra', anthropic:'claude-sonnet-4-6',
        'anthropic-subscription':'claude-sonnet-4-6', openrouter:status.router_model};
      const model = selectedProvider()===provider ? status.ai_model :
        (status.ai_model_preferences?.[provider] || defaults[provider]);
      const models = provider==='openrouter' ? routerModels : status.ai_models?.[provider];
      return '<p class="setup-ai-status" data-ai-status role="status"></p><label>Vazifalar uchun AI xizmati<select name="provider">' +
        Object.entries(providers).map(([id,label]) =>
          '<option value="' + id + '" ' + (provider===id?'selected':'') + '>' + label + '</option>').join('') +
        '</select></label>' + (provider==='openai-codex'
          ? '<p>Brauzerda ChatGPT’ga kiring. A01 hisobni ulab, javobni avtomatik tekshiradi.</p>'
          : provider==='anthropic-subscription'
            ? '<p>Hermes orqali kirish uchun Claude Max va qo‘shimcha foydalanish krediti kerak.</p>' +
              link('Claude foydalanish sozlamalarini ochish','https://claude.ai/settings/usage') +
              '<label class="setup-check"><input name="claude-consent" type="checkbox"> Claude Max va qo‘shimcha kreditdan foydalanishni tasdiqlayman</label>'
            : field('API kaliti','key','','password') +
            (provider==='openrouter' ? link('OpenRouter’da kalit yaratish','https://openrouter.ai/keys')
              : link('Claude Console’da kalit yaratish','https://platform.claude.com/'))) +
        select('Standart model', 'model', models, model) +
        action('Modelni saqlash', 'ai-model', 'hidden') +
        action(provider==='openai-codex' ? 'ChatGPT’ga kirish' : provider==='anthropic-subscription' ?
          'Claude hisobiga kirish' : 'Kalitni ulash va sinash','connect-ai') +
        action('AI javobini sinash','ai-test','hidden') + '<div id="setup-auth" aria-live="polite"></div>' +
        (provider==='openrouter' ? action('Faqat kalitni saqlash','router') : '') +
        (mode==='wizard' ? action('Boshqa ulanishlarni sozlash', 'show-connections') : '');
    }
    case 'voice': {
      const openai = voice==='openai', router = voice==='openrouter';
      const platforms = [{id:'gemini',name:'Gemini Live'}, {id:'openai',name:'OpenAI Realtime'}, {id:'openrouter',name:'OpenRouter'}];
      const needsRouter = router || chatVoice==='openrouter';
      return select('Jonli suhbat xizmati', 'voice', platforms, voice) +
        (router ? '<p>OpenRouter modeli har bir gapdan keyin javob beradi. Quyida suhbat, STT va TTS modellarini tanlang.</p>' :
          field('Jonli ovoz API kaliti','key',openai ? 'OpenAI Platform kaliti' : 'Google AI Studio kaliti','password') +
          (openai ? link('OpenAI API kaliti','https://platform.openai.com/api-keys') :
            link('Gemini API kaliti','https://aistudio.google.com/apikey')) +
          select('Jonli ovoz modeli', 'model', status.voice_models?.[voice], openai ? status.openai_model : status.gemini_model) +
          select('Gapiruvchi ovoz', 'speaker', openai ? status.openai_voices : status.gemini_voices,
            openai ? status.openai_voice : status.gemini_voice) +
          (openai ? select('Jonli transkripsiya modeli (STT)', 'live-stt', status.openai_stt_models, status.openai_stt) : '')) +
        action('Jonli ulanishni tekshirish','voice') + permissionCheck(permissions[0]) +
        (['win32','darwin'].includes(status.platform) ? '<div class="setup-system-links">' +
          systemSettings('microphone','Mikrofon ruxsati sozlamalari') +
          systemSettings('sound','Ovoz qurilmalari sozlamalari') + '</div>' : '') +
        '<details id="chat-voice-settings"' + (chatVoice==='openrouter' ? ' open' : '') + '><summary>Chat ovozi</summary>' +
        select('Chat ovozi xizmati', 'chat-voice', ['gemini','openrouter'].map(id=>({id,name:id==='gemini'?'Gemini API':'OpenRouter'})), chatVoice) +
        (chatVoice==='openrouter' ? '<p>Chatlar quyida saqlangan OpenRouter STT, TTS va ovoz tanlovidan foydalanadi.</p>' :
          field('Gemini API kaliti','chat-key','Google AI Studio kaliti','password') +
          select('Ovozni matnga aylantirish (STT)', 'chat-stt', status.chat_stt_models, status.chat_stt) +
          select('Matnni ovozga aylantirish (TTS)', 'chat-tts', status.chat_tts_models, status.chat_tts) +
          select('Chatdagi gapiruvchi ovoz', 'chat-speaker', status.gemini_voices, status.chat_tts_voice)) +
        action('Chat ovozini saqlash','chat-speech') + '</details>' +
        '<details id="router-voice-settings"' + (needsRouter?' open':'') + '><summary>OpenRouter modellari</summary>' +
        field('OpenRouter API kaliti','router-key',status.router ? 'Kalit saqlangan' : 'sk-or-…','password') +
        link('OpenRouter’da kalit yaratish','https://openrouter.ai/keys') +
        select('Jonli suhbat modeli', 'router-live-model', routerModels, status.router_live_model) +
        select('Ovozni matnga aylantirish (STT)', 'router-stt', routerSpeech?.stt, status.router_stt) +
        select('Matnni ovozga aylantirish (TTS)', 'router-tts', routerSpeech?.tts, status.router_tts) +
        select('Gapiruvchi ovoz', 'router-speaker', routerVoiceOptions(status.router_tts), status.router_voice) +
        '<p id="router-catalog-state" role="status"></p>' +
        action('Model ro‘yxatini yuklash','router-catalog') +
        action('OpenRouter ovozini saqlash','router-speech') + '</details>' +
        action('Barcha kompyuter ruxsatlari','show-permissions');
    }
    case 'bot':
      return (botLink ? '<p>Telegram’da botni oching, <strong>Start</strong> tugmasini bosing va bu yerga qayting.</p>' +
          link('Telegram’da botni ochish',botLink) + action('Bog‘lanishni tekshirish','bot-pair') + action('Boshqa token kiritish','bot-reset') :
        '<p>BotFather’da /newbot buyrug‘i bilan bot yarating. BotFather bergan tokenni kiriting.</p>' +
          link('Telegram’da BotFather’ni ochish','https://t.me/BotFather') + field('Bot tokeni','key','','password') +
          action('Bot tokenini tekshirish','bot')) +
        (mode!=='wizard' && status.bot && !status.bot_vps && !botLink
          ? action(status.bot_running ? 'Botni to‘xtatish' : 'Botni ishga tushirish', status.bot_running ? 'bot-stop' : 'bot-start') : '');
    case 'telegram': {
      const phase = status.telegram_phase;
      if(status.telegram_connected) return '<p id="setup-telegram-state" role="status"></p>' +
        '<label class="setup-check"><input type="checkbox" name="telegram-autostart" ' +
        (status.telegram_autostart!==false?'checked':'') + '>A01 ochilganda Telegram akkauntini ishga tushirish</label>' +
        (mode!=='wizard' ? action('Telegram xizmatini ishga tushirish','telegram-service-start') : '');
      if(phase==='owner') return '<p>A01’ni qaysi Telegram akkauntidan boshqarishni tanlang.</p>' + action('Shu akkauntdan foydalanish','telegram-self') +
        field('Boshqa akkauntdan boshqarish uchun @username','username') + action('Boshqa egani ulash','telegram-owner') +
        action('Ulanishni bekor qilish','telegram-cancel');
      if(phase==='code' || phase==='password') return (phase==='code'
        ? '<p>Telegram yuborgan tasdiqlash kodini kiriting.</p>' + field('Telegram tasdiqlash kodi','code','','password')
        : '<p>Telegram’da yoqqan ikki bosqichli parolingizni kiriting.</p>' +
          field('Telegram ikki bosqichli paroli','password','','password')) + action('Tasdiqlash','telegram-verify') +
          action('Ulanishni bekor qilish','telegram-cancel');
      if(repairTelegram) return '<p>Mavjud Telegram sessiyasini tiklash uchun API ID va API Hash’ni tekshiring.</p>' +
        link('Telegram API development tools','https://my.telegram.org/apps') + field('Telegram API ID','api_id') +
        field('Telegram API Hash','api_hash','','password') + action('Sessiyani tiklash','telegram-repair') +
        action('Boshqa usulda ulash','telegram-full-setup');
      const credentials = link('Telegram’da API ma’lumotlarini olish','https://my.telegram.org/apps') +
        field('Telegram API ID','api_id') + field('Telegram API Hash','api_hash','','password');
      return (status.telegram_credentials_saved
        ? '<p>Saqlangan API ma’lumotlari bilan Telegram kodini oling.</p><details><summary>API ma’lumotlarini o‘zgartirish</summary>' +
          credentials + '</details>'
        : '<p>Telegram saytida API ID va API Hash oling. Keyin akkaunt telefon raqamini kiriting.</p>' + credentials) +
        field('Telegram akkauntining telefoni','phone',status.telegram_phone_saved?'Saqlangan raqam ishlatiladi':'+998', 'tel') +
        action('Telegram kodini olish','telegram-code');
    }
    case 'instagram':
      return instagramStudio.markup();
    case 'accounts':
      return '<p>Google Cloud’dagi Desktop app OAuth JSON faylini tanlang va ulanadigan xizmatlarni belgilang.</p>' +
        link('Google Cloud OAuth sozlamalari','https://console.cloud.google.com/auth/clients') +
        '<label class="setup-check"><input type="checkbox" value="gmail" name="google-service" checked> Gmail</label>' +
        '<label class="setup-check"><input type="checkbox" value="calendar" name="google-service" checked> Google Calendar</label>' +
        '<label class="setup-check"><input type="checkbox" value="sheets" name="google-service"> Google Sheets · hisobot yozish</label>' +
        action('Google hisobini ulash','google') + '<div id="setup-google" aria-live="polite"></div>' + action('Gmailni tekshirish','google-gmail') +
        action('Kalendarni tekshirish','google-calendar') + '<pre id="setup-account-result" hidden></pre>';
    case 'server':
      return '<p>Ixtiyoriy. Linux VPS’da Docker va Docker Compose tayyor bo‘lsa, Telegram bot kompyuter o‘chiq bo‘lganda ham ishlaydi.</p>' +
        '<details><summary>VPS’ga o‘rnatish</summary><p>Bot sozlamalari va OpenRouter yoki Claude API kaliti VPS’ga uzatiladi. VPS panelidagi SSH fingerprint’ni solishtiring.</p>' +
        field('VPS IP manzili','host') + field('SSH foydalanuvchisi','user','ubuntu') +
        field('SSH porti','port','','text','22') + field('SSH paroli','password','','password') +
        action('SSH fingerprint’ni ko‘rish','vps-probe') + '<p id="setup-fingerprint"></p>' +
        '<label class="setup-check"><input type="checkbox" name="fingerprint"> Fingerprint VPS panelidagi qiymatga mos</label>' +
        '<label class="setup-check"><input type="checkbox" name="vps_media"> Media tahlili uchun Gemini kalitini shu VPS’ga yuborish</label>' +
        action('Botni VPS’ga o‘rnatish','vps-deploy') + '</details>' +
        (status.bot_running ? action('Mahalliy botni to‘xtatish','bot-stop') : '');
    }
  }

  function render(focus = false) {
    const overview = view === 'connections';
    const wizard = mode === 'wizard';
    title.textContent = overview && !wizard ? 'Ulanishlar' : view === 'ai' && !wizard ? 'AI hisobi' :
      (sections[view] || desktopConnections[view])[0];
    close.textContent = wizard ? 'Keyinroq' : 'Yopish';
    progress.hidden = !wizard;
    [...progress.children].forEach((item, index) => {
      if (index === (view === 'ai' ? 0 : view === 'permissions' && permissionStep ? 1 : 2)) item.setAttribute('aria-current','step');
      else item.removeAttribute('aria-current');
    });
    back.hidden = mode === 'single' || (wizard ? view === 'ai' : overview);
    back.textContent = wizard && (overview || permissionStep) ? 'Oldingi qadam' : 'Ulanishlarga qaytish';
    next.hidden = !wizard || (view !== 'ai' && !overview && !permissionStep);
    next.textContent = overview ? 'A01’ni ochish' : 'Davom etish';
    dialog.querySelector('footer').hidden = back.hidden && next.hidden;
    panel.innerHTML = content();
    if (view === 'instagram') instagramStudio.mount(panel.querySelector('.instagram-studio'), status.instagram);
    dialog.querySelector('#setup-scroll').scrollTop = 0;
    refreshLabels();
    if (view==='ai' && provider==='openrouter') loadRouterCatalog(false);
    if (panel.querySelector('#router-voice-settings[open]')) loadRouterCatalog(true);
    if(focus) title.focus();
  }

  function updateConnectionStatuses() {
    if (!status) return;
    const ai = providers[selectedProvider()] || status.provider;
    const voiceName = voiceProviders[status.voice_provider] || status.voice_provider;
    const allowed = permissions.filter(([name]) => status.permissions[name]).map(([, label]) => label);
    const linked = status.google_services.map(name => googleServices[name] || name);
    const states = {
      ai: status.ai_verified && status.hermes_ready ? ['ready','Ulangan', [ai, status.ai_model].filter(Boolean).join(' · ')] :
        status.ai_connected ? ['pending','Sinov kerak', ai] : ['off','Ulanmagan', 'Yozish va vazifalar uchun hisobni ulang.'],
      voice: status.voice_ready ? ['ready','Ulangan', voiceName] :
        status.voice_key_present ? ['pending','Sinov kerak', voiceName + ' · Kalit saqlangan'] : ['off','Ulanmagan', voiceName],
      permissions: allowed.length === permissions.length ? ['ready','Berilgan',''] :
        allowed.length ? ['pending','Qisman berilgan', allowed.join(' · ')] : ['off','Berilmagan',''],
      telegram: status.telegram_connected ? ['ready','Ulangan', [status.telegram_username ? '@' + status.telegram_username : '',
        status.telegram_ready ? 'Xizmat ishlayapti' : status.telegram_running ? 'Xizmat ishga tushmoqda' : 'Xizmat to‘xtagan'].filter(Boolean).join(' · ')] :
        ['off','Ulanmagan',''],
      bot: status.bot ? ['ready','Ulangan', '@' + status.bot + ' · ' + (status.bot_vps ? 'VPS’ga sozlangan' :
        status.bot_running ? 'Ishlayapti' : 'To‘xtagan')] : ['off','Ulanmagan',''],
      accounts: linked.length ? ['ready','Ulangan', linked.join(' · ')] : ['off','Ulanmagan',''],
      instagram: status.instagram ? ['ready','Ulangan',''] : ['off','Ulanmagan',''],
      server: status.bot_vps ? ['ready','Sozlangan',status.bot_vps] : ['off','Sozlanmagan',''],
    };
    for (const [name] of permissions.concat(optionalPermissions)) {
      const enabled = Boolean(status.permissions[name]);
      states['permission-' + name] = [enabled ? 'ready' : 'off', enabled ? 'Yoqilgan' : 'O‘chiq'];
    }
    document.querySelectorAll('[data-setup-state]').forEach(label => {
      const [state, text, detail] = states[label.dataset.setupState];
      if (label.textContent !== text) label.textContent = text;
      label.parentElement.dataset.state = state === 'ready' ? 'ready' : 'attention';
      const info = label.closest('.setup-connection')?.querySelector('[data-setup-detail]');
      if (info && info.textContent !== detail) info.textContent = detail;
    });
  }
  window.updateDesktopConnectionStatuses = updateConnectionStatuses;

  function refreshStartServices() {
    const services = panel.querySelector('#setup-start-services');
    if (mode !== 'wizard') return;
    const options = [];
    if (status.bot && !status.bot_vps && !status.bot_running) options.push(['start_bot','Telegram botni shu kompyuterda ishga tushirish']);
    if (status.telegram_connected && !status.telegram_running && status.telegram_autostart===false)
      options.push(['start_telegram','Telegram akkaunt xizmatini hozir ishga tushirish']);
    const markup = options.map(([name, label]) => '<label class="setup-check"><input type="checkbox" name="' +
      name + '"' + (startServices[name] === false ? '' : ' checked') + '>' + label + '</label>').join('');
    if (services.dataset.markup !== markup) { services.innerHTML = markup; services.dataset.markup = markup; }
    services.hidden = !markup;
  }

  function refreshLabels() {
    next.disabled = pending || (view === 'ai' && (!aiVerified() || aiWaiting())) ||
      (view === 'connections' && (!status.ai_verified || !status.hermes_ready || status.deploy.phase==='working'));
    back.disabled = close.disabled = pending;
    updateConnectionStatuses();
    if (view === 'connections') refreshStartServices();
    if (view === 'permissions' && !pending) {
      panel.querySelectorAll('[data-permission]').forEach(input => {
        input.checked = !!status.permissions[input.dataset.permission];
      });
    }
    const telegramState = panel.querySelector('#setup-telegram-state');
    if (telegramState) {
      telegramState.textContent = status.telegram_ready ? 'Telegram xabar va qo‘ng‘iroqlarni qabul qilyapti.' : status.telegram_running ?
        'Telegram xizmati ishga tushmoqda.' : 'Telegram akkaunti ulangan. Xizmat hozir to‘xtagan.';
      const startTelegram = panel.querySelector('[data-setup-action="telegram-service-start"]');
      if (startTelegram) startTelegram.hidden = status.telegram_running;
    }
    const auth = panel.querySelector('#setup-auth');
    if(auth) {
      const login = status.auth;
      const waiting = aiWaiting();
      const url = login.urls?.at(-1);
      const claude = login.provider === 'anthropic';
      const loginSelected = provider === (claude ? 'anthropic-subscription' : 'openai-codex');
      const checking = status.ai_check?.phase === 'running';
      const connected = status.ai_connected && selectedProvider() === provider;
      const account = panel.querySelector('[data-ai-status]');
      const connection = waiting ? 'Brauzerda kirish tasdig‘i kutilmoqda.' :
        aiVerified() ? 'Ulangan. AI javobi tekshirildi.' :
        connected ? (checking ? 'Ulangan. AI javobi tekshirilmoqda…' : 'Ulangan. Vazifalarni boshlash uchun AI javobini sinang.') :
        'Ulanmagan. Vazifalarni bajarish uchun hisobga kiring.';
      account.textContent = providers[provider] + ' · ' + connection;
      panel.querySelector('[name=provider]').disabled = waiting || checking || pending;
      panel.querySelector('[name=model]').disabled = waiting || checking || pending;
      const connect = panel.querySelector('[data-setup-action=connect-ai]');
      const test = panel.querySelector('[data-setup-action=ai-test]');
      const save = panel.querySelector('[data-setup-action=ai-model]');
      const changed = read('model') !== status.ai_model;
      save.hidden = waiting || checking || !connected || !changed;
      save.disabled = !status.hermes_ready || pending;
      connect.hidden = waiting || checking;
      connect.disabled = !status.hermes_ready || pending;
      connect.classList.toggle('primary', !connected);
      test.hidden = waiting || checking || !connected || changed;
      test.disabled = !status.hermes_ready || pending;
      test.classList.toggle('primary', !aiVerified());
      const service = claude ? 'Claude' : 'ChatGPT';
      const markup = waiting ? '<p>' + esc(login.message || (url ? 'Brauzerda ' + service + ' hisobiga kirishni tasdiqlang.' :
        service + ' sahifasi tayyorlanmoqda…')) + '</p>' +
        (login.code ? '<p>Sahifa so‘rasa, shu kodni kiriting <strong id="setup-device-code">' + esc(login.code) + '</strong></p>' +
          action('Kodni nusxalash','copy-auth-code') : '') +
        (url ? action(service + ' sahifasini ochish','open-auth','data-url="' + esc(url) + '"') : '') +
        (url && claude ? field('Claude tasdiqlash kodi','claude-code','','password') +
          action('Kodni tasdiqlash','ai-auth-code') : '') +
        action('Kirishni bekor qilish','ai-cancel') :
        (loginSelected && login.phase==='error' && status.hermes_ready ? '<p>' + esc(login.message || 'Kirish tugamadi. Qayta urinib ko‘ring.') + '</p>' :
          connected && status.ai_check?.phase==='error' ? '<p>' + esc(status.ai_check.message) + '</p>' : '');
      if(auth.dataset.markup !== markup) {auth.innerHTML=markup;auth.dataset.markup=markup;}
    }
    const google = panel.querySelector('#setup-google');
    if (google) {
      const waiting = status.google.phase === 'waiting';
      panel.querySelector('[data-setup-action=google]').disabled = waiting || pending;
      const markup = waiting ? (status.google.url ? link('Google kirish sahifasini ochish',status.google.url) : '') +
        action('Google kirishini bekor qilish','google-cancel') : '';
      if (google.dataset.markup !== markup) {google.innerHTML=markup;google.dataset.markup=markup;}
    }
    let note = '';
    if(view==='ai' && !aiVerified() && provider==='openrouter' && status.router) note = 'Kalit saqlangan.';
    if(view==='voice' && status.voice_ready && status.voice_provider===voice) note = 'Jonli ovoz ulangan.';
    if(view==='bot' && status.bot) note = 'Bot ulangan · @' + status.bot;
    if(view==='accounts') note = status.google.message || (status.google.phase==='waiting' ? 'Google tasdig‘i kutilmoqda.' :
      status.google_services.map(name => googleServices[name] || name).join(' · '));
    if(view==='server' || view==='connections') note = status.deploy.message || (status.bot_vps && view==='server' ? 'Bot VPS’da · ' + status.bot_vps : '');
    const saved = dialog.querySelector('#setup-saved');
    if (saved.textContent !== note) saved.textContent = note;
  }

  function refreshRuntimeBars() {
    const snapshot = runtimeStatus || status;
    if (!snapshot) return;
    const runtime = snapshot.hermes_install || {};
    const phase = runtimeError ? 'error' : runtime.phase;
    const ready = snapshot.hermes_ready;
    const total = runtime.total || 0;
    const completed = runtime.completed || 0;
    const percent = ready ? 100 : total ? Math.floor(100 * completed / total) : 0;
    const summary = phase === 'error' ? runtimeError || runtime.error || 'Hermes o‘rnatilmadi.' :
      ready ? 'Hermes tayyor' : runtime.message || 'Hermes tekshiruvi boshlanmoqda…';
    const elapsed = !ready && phase === 'running' && runtime.stage_started ?
      Math.max(0, Math.floor(Date.now() / 1000 - runtime.stage_started)) : 0;
    const timer = elapsed >= 5 ? ' · ' + Math.floor(elapsed / 60) + ':' + String(elapsed % 60).padStart(2, '0') : '';
    const bytes = phase === 'running' && Number(runtime.transferred) > 0 ?
      ' · ' + (runtime.transferred / 1048576).toLocaleString('uz', {maximumFractionDigits:1}) + ' MB yuklandi' : '';
    const checks = !ready && phase === 'running' && runtime.checks > 0 ?
      ' · ' + runtime.check + '/' + runtime.checks + ' CLI tekshiruvi' : '';
    const steps = ready ? '100% · ' + (snapshot.ai_check?.phase==='running' ? 'AI javobi tekshirilmoqda' : snapshot.ai_verified ? 'Vazifalar tayyor' :
      snapshot.ai_connected ? 'AI sinovi kerak' : 'AI hisobi ulanmagan') :
      percent + '%' + (total ? ' · ' + completed + '/' + total + ' bosqich' : '') + bytes + checks + timer;
    for (const bar of runtimeBars) {
      bar.hidden = (bar.id === 'setup-runtime') !== dialog.open;
      bar.dataset.phase = phase || 'idle';
      const headline = bar.querySelector('[data-runtime-summary]');
      if (headline.textContent !== summary) headline.textContent = summary;
      bar.querySelector('[data-runtime-steps]').textContent = steps;
      bar.querySelector('progress').value = percent;
      const retry = bar.querySelector('[data-setup-action=retry-runtime]');
      const log = bar.querySelector('[data-setup-action=install-log]');
      if (retry) retry.hidden = phase !== 'error' || preparingRuntime;
      if (log) log.hidden = phase !== 'error' || !runtime.log_available;
    }
  }

  async function refresh() {
    const previousTelegram = status?.telegram_connected;
    status = await rpc('setup-status');
    runtimeStatus = status;
    const first = document.querySelector('#first-setup');
    first.hidden = Boolean(status.desktop_completed && !runtimeError);
    first.textContent = status.ai_verified || aiWaiting() ? 'Sozlashni davom ettirish' : 'Sozlashni boshlash';
    if(dialog.open) {
      if(view==='telegram' && !pending && previousTelegram !== status.telegram_connected) render();
      else refreshLabels();
    }
    else updateConnectionStatuses();
    refreshRuntimeBars();
  }
  async function refreshRuntime() {
    runtimeStatus = await rpc('setup-runtime-status');
    refreshRuntimeBars();
  }
  function message(text = '', error = false) {
    feedback.textContent = text;
    feedback.toggleAttribute('data-error', error);
  }
  function navigate(section, isPermissionStep = false) {
    view = section;
    permissionStep = isPermissionStep;
    repairTelegram = section==='telegram' && status.telegram_repair_available && !status.telegram_connected &&
      (!status.telegram_credentials_saved || status.telegram_issue?.code==='telegram_identity');
    message();
    render(true);
  }
  let opening = false;
  async function open(surface, section) {
    if(dialog.open || opening) return;
    opening = true;
    try {
      await refresh();
      mode = surface;
      view = section || (mode==='wizard'
        ? (!status.ai_verified || !status.hermes_ready || aiWaiting() ? 'ai' : 'permissions') : 'connections');
      permissionStep = mode==='wizard' && view==='permissions';
      repairTelegram = view==='telegram' && status.telegram_repair_available && !status.telegram_connected &&
        (!status.telegram_credentials_saved || status.telegram_issue?.code==='telegram_identity');
      const chosen = aiWaiting() ? (status.auth.provider==='anthropic' ? 'anthropic-subscription' : 'openai-codex') :
        selectedProvider();
      provider = Object.hasOwn(providers, chosen) ? chosen : 'openai-codex';
      voice = status.voice_provider;
      chatVoice = status.chat_speech_provider || 'gemini';
      startServices = {};
      message();
      render();
      dialog.showModal();
      refreshRuntimeBars();
      title.focus();
    } catch(error) { toast(error.message,true); }
    finally { opening = false; }
  }
  async function busy(work, working='Tekshirilmoqda…') {
    if(pending) return;
    pending = true;
    panel.setAttribute('aria-busy','true');
    message(working);
    refreshLabels();
    try { const result=await work(); message(result); await refresh(); }
    catch(error) {
      const telegramPhase = status.telegram_phase;
      await refresh().catch(()=>{});
      if (view==='telegram' && status.telegram_phase !== telegramPhase) render(true);
      message(error.message,true);
    }
    finally { pending=false; panel.removeAttribute('aria-busy'); if(dialog.open) refreshLabels(); }
  }
  const call = (name,args={}) => rpc('setup-'+name,args);
  function updateModelList(name, rows, selected=read(name)) {
    const input = panel.querySelector('[name="' + name + '"]');
    if (input) input.innerHTML = modelOptions(rows, selected);
  }
  function loadRouterCatalog(audio) {
    const mode = audio ? 'audio' : 'chat';
    if (catalogLoads.has(mode)) return catalogLoads.get(mode);
    const feedback = panel.querySelector('#router-catalog-state');
    if (feedback) feedback.textContent = 'Modellar yuklanmoqda…';
    const work = Promise.all([
      routerModels || call('router-models'),
      audio ? routerSpeech || call('router-audio-models') : null,
    ]).then(([models, speech]) => {
      routerModels = models;
      if (view==='ai' && provider==='openrouter') updateModelList('model', models);
      if (speech) {
        routerSpeech = speech;
        updateModelList('router-live-model', models);
        updateModelList('router-stt', speech.stt);
        updateModelList('router-tts', speech.tts);
        updateModelList('router-speaker', routerVoiceOptions(read('router-tts')));
      }
      const current = panel.querySelector('#router-catalog-state');
      if (current) current.textContent = '';
    }).catch(error => {
      const current = panel.querySelector('#router-catalog-state');
      if (current) current.textContent = error.message;
      else if (view==='ai' && provider==='openrouter') message(error.message, true);
    }).finally(() => catalogLoads.delete(mode));
    catalogLoads.set(mode, work);
    return work;
  }
  async function prepareRuntime() {
    if (preparingRuntime) return;
    preparingRuntime = true;
    runtimeError = '';
    refreshRuntimeBars();
    try {
      runtimeStatus = await call('ai-prepare');
      await refreshRuntime();
    } catch (error) {
      runtimeError = error.message;
      document.querySelector('#first-setup').hidden = false;
    } finally {
      preparingRuntime = false;
      if (dialog.open) refreshLabels();
      refreshRuntimeBars();
    }
  }
  dialog.addEventListener('click', async event => {
    if(pending) return;
    const target = event.target.closest('button');
    if(!target) return;
    if(target.dataset.url) {call('open-link',{url:target.dataset.url}).catch(e=>message(e.message,true));return;}
    if(target.dataset.setupView) {navigate(target.dataset.setupView);return;}
    if(target === close) {dialog.close();return;}
    if(target === back) {
      if(permissionStep) navigate('ai');
      else if(view==='connections' && mode==='wizard') navigate('permissions', true);
      else navigate('connections');
      return;
    }
    if(target === next) {
      if(view==='ai') navigate('permissions', true);
      else if(permissionStep) navigate('connections');
      else if(view==='connections') {
        const startBot = panel.querySelector('[name=start_bot]')?.checked || (status.bot_running && !status.bot_vps) || false;
        const startTelegram = panel.querySelector('[name=start_telegram]')?.checked || false;
        busy(async()=>{
          await call('finish',{start_bot:startBot,start_telegram:startTelegram});
          dialog.close();
          toast('A01 tayyor. A01’ga yozib ko‘ring.');
        },'A01 tayyorlanmoqda…');
      }
      return;
    }
    const operation = target.dataset.setupAction;
    if(!operation) return;
    if(operation==='retry-runtime') {message();prepareRuntime();return;}
    if(operation==='install-log') {call(operation).catch(error=>message(error.message,true));return;}
    if(operation==='copy-auth-code') {
      const code = panel.querySelector('#setup-device-code');
      try {
        await navigator.clipboard.writeText(code.textContent);
        message('Kod nusxalandi.');
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        message('Tanlangan kodni klaviaturadan nusxalang.');
      }
      return;
    }
    if(operation==='show-connections') {mode='connections';navigate('connections');return;}
    if(operation==='router-catalog') {loadRouterCatalog(true);return;}
    if(operation==='show-permissions') {navigate('permissions');return;}
    if(operation==='telegram-full-setup') {repairTelegram=false;message();render(true);return;}
    if(operation==='bot-reset') {botLink='';message();render(true);return;}
    busy(async()=>{
      if(operation==='connect-ai') {
        const data={provider,model:read('model'),key:read('key'),
          consent:panel.querySelector('[name=claude-consent]')?.checked === true};
        const result = await call('ai-connect',data);
        clear('key');
        return result.text;
      }
      if(operation==='ai-auth-code') {
        const code=read('claude-code');
        clear('claude-code');
        await call(operation,{code});
        return 'Claude tasdig‘i kutilmoqda…';
      }
      if(operation==='ai-test') return (await call('ai-test')).text;
      if(operation==='ai-model') {
        await call(operation,{provider,model:read('model')});
        return 'Standart model saqlandi.';
      }
      if(operation==='voice') {
        await call('voice',{provider:voice,model:read('model'),key:read('key'),
          speaker:read('speaker'),stt:read('live-stt')});
        clear('key');
        return voice==='openrouter' ? 'OpenRouter jonli suhbatga ulandi.' : 'Jonli ulanish tasdiqlandi.';
      }
      if(operation==='chat-speech') {
        await call(operation,{provider:chatVoice,key:read('chat-key'),stt:read('chat-stt'),
          tts:read('chat-tts'),speaker:read('chat-speaker')});
        clear('chat-key');
        return 'Chat ovozi saqlandi.';
      }
      if(operation==='router-speech') {
        await call(operation,{key:read('router-key'),stt:read('router-stt'),tts:read('router-tts'),
          speaker:read('router-speaker'),live_model:read('router-live-model')});
        clear('router-key');
        return 'OpenRouter modellari saqlandi.';
      }
      if(operation==='router') {
        await call(operation,{model:read('model'),key:read('key')});
        clear('key');
        return;
      }
      if(operation==='bot') {
        const result=await call('bot',{key:read('key')});
        botLink=result.link||'';
        await refresh();
        render(true);
        return;
      }
      if(operation==='bot-pair') {
        const result=await call('bot-pair');
        if(result.paired) {botLink='';await refresh();render(true);return;}
        return 'Hali Start bosilmagan. Telegram’ni ochib qayta tekshiring.';
      }
      if(operation==='bot-start' || operation==='bot-stop') {
        await call(operation);
        await refresh();render();
        return operation==='bot-start' ? 'Bot xizmati ishga tushirilmoqda.' : 'Bot xizmati to‘xtatildi.';
      }
      if(operation==='telegram-service-start') {
        await rpc('runtime-start',{environment:'local'});
        await poll();
        return 'Telegram xizmati ishga tushirilmoqda.';
      }
      if(operation.startsWith('telegram-')) {
        const data=Object.fromEntries(['api_id','api_hash','phone','code','password','username'].map(name=>[name,read(name)]));
        if(operation==='telegram-self') data.username='me';
        await call(operation==='telegram-self'?'telegram-owner':operation,data);clear('api_hash','code','password');
        await refresh();render(true);return;
      }
      if(operation==='google-gmail' || operation==='google-calendar') {
        const result=await call('google-read',{name:operation.slice(7)});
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
      } else if(operation==='permission-all') {
        await call(operation);
        return 'Ruxsatlar tekshirildi.';
      } else if(operation==='permission-settings') {
        await call(operation,{name:target.dataset.systemPane});
      } else {
        await call(operation);
      }
    }, operation==='permission-settings' ? 'Tizim sozlamalari ochilmoqda…' :
      view==='ai' && provider.startsWith('anthropic') && ['ai-test','ai-model'].includes(operation)
        ? 'Claude tayyorlanmoqda va AI javobi kutilmoqda…' : undefined);
  });
  panel.addEventListener('change', event=>{
    if(event.target.name==='telegram-autostart') {
      const input=event.target;
      if(pending) {input.checked=status.telegram_autostart!==false;return;}
      input.disabled=true;
      busy(async()=>{
        await call('telegram-autostart',{enabled:input.checked});
        return 'Telegram ishga tushirish sozlamasi saqlandi.';
      }).finally(()=>{input.checked=status.telegram_autostart!==false;input.disabled=false;});
      return;
    }
    if(event.target.name==='model') {refreshLabels();return;}
    if(event.target.name==='router-tts') {
      const options = routerVoiceOptions(event.target.value);
      const current = read('router-speaker');
      updateModelList('router-speaker', options, options.includes(current) ? current : '');
      return;
    }
    if(event.target.name==='chat-voice') {
      chatVoice=event.target.value;
      render();
      const settings=panel.querySelector('#chat-voice-settings');
      settings.open=true;
      settings.querySelector('[name=chat-voice]').focus();
      return;
    }
    if(event.target.name==='provider' || event.target.name==='voice') {
      if(event.target.name==='provider') provider=event.target.value;
      else voice=event.target.value;
      message();
      render();
      panel.querySelector('[name=' + event.target.name + ']').focus();
      return;
    }
    if(['start_bot','start_telegram'].includes(event.target.name)) {
      startServices[event.target.name] = event.target.checked;
      return;
    }
    if(!event.target.dataset.permission) return;
    const checked=event.target.checked, name=event.target.dataset.permission;
    if(pending) {event.target.checked=!!status.permissions[name];return;}
    event.target.disabled=true;
    busy(async()=>{await call(checked?'permission':'permission-off',{name});return checked?'Ruxsat tekshirildi.':'Ruxsat o‘chirildi.';})
      .finally(()=>{event.target.checked=!!status.permissions[name];event.target.disabled=false;});
  });
  panel.addEventListener('toggle', event=>{
    if(event.target.id==='router-voice-settings' && event.target.open) loadRouterCatalog(true);
  },true);
  dialog.addEventListener('cancel', event=>{if(pending)event.preventDefault();});
  dialog.addEventListener('close',()=>{
    if(dialog.open) return;
    panel.replaceChildren();
    if(status) refreshRuntimeBars();
    if(mode==='single') rpc('refresh',{environment:'local'}).then(poll).catch(e=>toast(e.message,true));
  });
  document.querySelector('#open-desktop-setup').addEventListener('click',()=>open('connections'));
  document.querySelector('#first-setup').addEventListener('click',()=>open('wizard'));
  document.querySelector('.workspace > [data-runtime-bar]').addEventListener('click', event => {
    const operation = event.target.closest('button')?.dataset.setupAction;
    if (operation==='show-ai') open('single','ai');
    if (operation==='show-connections') open('connections');
    if (operation==='retry-runtime') prepareRuntime();
    if (operation==='install-log') call(operation).catch(error=>toast(error.message,true));
  });
  addEventListener('setup-connections', () => open('connections'));
  addEventListener('setup-ai-account', () => open('single','ai'));
  addEventListener('setup-voice', () => open('single','voice'));
  addEventListener('setup-permissions', () => open('connections','permissions'));
  addEventListener('setup-telegram-account', () => open('single','telegram'));
  addEventListener('setup-telegram-bot', () => open('single','bot'));
  document.addEventListener('click', event => {
    const connection = event.target.closest('[data-desktop-connection]');
    if (connection) open('single', connection.dataset.desktopConnection);
  });
  window.requireDesktopSetup = async section => {
    await refresh();
    if (section === 'voice') {
      if (status.voice_key_present && status.permissions.microphone) return true;
      await open('connections','voice');
    } else {
      if (status.hermes_ready && status.ai_verified) return true;
      await open('wizard','ai');
    }
    return false;
  };
  let started = false;
  let starting = false;
  async function start() {
    if(started || starting || typeof window.pywebview?.api?.invoke !== 'function') return;
    starting=true;
    try {
      await refreshRuntime();
      started=true;
      document.body.dataset.setupReady='true';
      prepareRuntime();
      refresh().catch(error=>toast(error.message,true));
    } catch(error) {
      document.querySelector('#first-setup').hidden = false;
      toast(error.message,true);
    } finally {starting=false;}
  }
  addEventListener('pywebviewready',start);
  if(window.pywebview?.api) start();
  let pollingSetup = false;
  let pollingRuntime = false;
  setInterval(async () => {
    if(!started || document.hidden || pollingRuntime) return;
    pollingRuntime = true;
    try { await refreshRuntime(); } catch {} finally { pollingRuntime = false; }
  }, 850);
  setInterval(async () => {
    if(!started || document.hidden || pollingSetup || pending ||
       (!dialog.open && state.page !== 'settings' && status?.hermes_ready)) return;
    pollingSetup = true;
    try { await refresh(); } catch {} finally { pollingSetup = false; }
  }, 1100);
})();
