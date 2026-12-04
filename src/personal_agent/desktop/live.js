(() => {
  const chat = document.querySelector('#hud-chat-form');
  const composer = document.querySelector('#hud-chat-text');
  const submit = chat.querySelector('button[type=submit]');
  const record = $('#chat-record');
  const chatStatus = chat.querySelector('[role=status]');
  let recording = false, recordingTimer;
  let playback;

  function stopChatPlayback() {
    if (!playback) return;
    playback.player.pause();
    URL.revokeObjectURL(playback.url);
    playback.button.textContent = 'Tinglash';
    playback = null;
  }

  document.addEventListener('click', async event => {
    const button = event.target.closest('.chat-listen');
    if (!button) return;
    const playing = playback?.button === button;
    stopChatPlayback();
    if (playing) return;
    const status = button.closest('#subagent-dialog') ? $('#subagent-message-status') : chatStatus;
    button.disabled = true;
    status.textContent = 'Ovoz tayyorlanmoqda…';
    try {
      const {audio} = await rpc('chat-speak',{text:button.previousElementSibling.textContent});
      const bytes = Uint8Array.from(atob(audio), character => character.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes],{type:'audio/mpeg'}));
      const player = new Audio(url);
      stopChatPlayback();
      playback = {button, player, url};
      player.addEventListener('ended',() => {if (playback?.player===player) stopChatPlayback();}, {once:true});
      await player.play();
      if (playback?.player===player) button.textContent = 'To‘xtatish';
      status.textContent = '';
    } catch (error) {
      if (playback?.button===button) stopChatPlayback();
      status.textContent = error.message;
    } finally { button.disabled = false; }
  });

  record.addEventListener('click', async () => {
    if (state.env !== 'local') {
      chatStatus.textContent = 'Ovoz yozish uchun shu kompyuter muhitini tanlang.';
      return;
    }
    record.disabled = true;
    try {
      if (!recording) {
        stopChatPlayback();
        const {seconds} = await rpc('chat-voice-start');
        recording = true;
        record.textContent = 'Yozishni tugatish';
        record.setAttribute('aria-pressed','true');
        chatStatus.textContent = 'Ovoz yozilmoqda…';
        recordingTimer = setTimeout(() => record.click(),seconds*1000);
        return;
      }
      clearTimeout(recordingTimer);
      recording = false;
      chatStatus.textContent = 'Ovoz matnga aylantirilmoqda…';
      const {text} = await rpc('chat-voice-finish');
      composer.value = [composer.value.trim(), text].filter(Boolean).join(' ').slice(0, composer.maxLength);
      composer.focus();
      chatStatus.textContent = '';
    } catch (error) { chatStatus.textContent = error.message; }
    finally {
      record.disabled = false;
      if (!recording) {
        record.textContent = 'Ovoz yozish';
        record.setAttribute('aria-pressed','false');
      }
    }
  });
  const pick = chat.querySelector('#hud-chat-pick');
  const clear = chat.querySelector('#hud-chat-clear');
  const fileName = chat.querySelector('#hud-chat-file');
  let attachment = null;
  function setAttachment(file) {
    attachment = file;
    fileName.textContent = file?.name || '';
    clear.hidden = !file;
  }
  clear.addEventListener('click', () => setAttachment(null));
  pick.addEventListener('click', async () => {
    if (state.env !== 'local') {
      chatStatus.textContent = 'Fayl biriktirish uchun mahalliy muhitni tanlang.';
      return;
    }
    pick.disabled = true;
    try {
      const file = await rpc('pick-file');
      if (!file.cancelled) setAttachment(file);
      chatStatus.textContent = '';
    } catch (error) {
      chatStatus.textContent = error.message;
    } finally {
      pick.disabled = false;
    }
  });
  chat.querySelectorAll('[data-prompt]').forEach(button => {
    button.addEventListener('click', () => {
      if (composer.value.trim()) {
        composer.focus();
        return;
      }
      composer.value = button.dataset.prompt;
      composer.focus();
    });
  });
  chat.addEventListener('submit', async event => {
    event.preventDefault();
    const text = composer.value.trim();
    const file = attachment;
    const environment = state.env;
    if ((!text && !file) || submit.disabled || pick.disabled) return;
    const answer = chatStatus;
    submit.disabled = true;
    pick.disabled = true;
    clear.disabled = true;
    answer.textContent = 'A01 javob tayyorlamoqda…';
    try {
      if (state.env === 'local' && !await window.requireDesktopSetup('ai')) {
        answer.textContent = 'A01’ga yozish uchun AI hisobini ulang.';
        return;
      }
      const result = await rpc('hud-chat', {text, file_token: file?.token});
      if (result.error || (!result.text && !result.files?.length)) {
        answer.textContent = result.error || 'Javob olinmadi.';
        return;
      }
      const history = chat.querySelector('#agent-chat-history');
      for (const [author, value] of [['Siz',[text, file?.name].filter(Boolean).join('\n')],
                                     ['A01',result.text || 'Fayllar tayyor.']]) {
        const row = document.createElement('li');
        const title = document.createElement('strong');
        const body = document.createElement('p');
        title.textContent = author;
        body.textContent = value;
        row.append(title,body);
        if (author==='A01' && environment==='local' && result.text) {
          const listen = document.createElement('button');
          listen.type = 'button';
          listen.className = 'button chat-listen';
          listen.textContent = 'Tinglash';
          row.append(listen);
        }
        if (author === 'A01' && result.files?.length) {
          const files = document.createElement('div');
          files.className = 'office-files';
          for (const output of result.files) {
            if (environment !== 'local') {
              const path = document.createElement('span');
              path.textContent = output.path;
              files.append(path);
              continue;
            }
            const save = document.createElement('button');
            save.type = 'button';
            save.className = 'button';
            save.textContent = output.name + ' — saqlash';
            save.addEventListener('click', async () => {
              save.disabled = true;
              try {
                const saved = await rpc('office-save-file', {environment, path: output.path});
                if (!saved.cancelled) answer.textContent = 'Saqlandi · ' + saved.path;
              } catch (error) {
                answer.textContent = error.message;
              } finally {
                save.disabled = false;
              }
            });
            files.append(save);
          }
          row.append(files);
        }
        history.append(row);
      }
      while (history.childElementCount > 24) history.firstElementChild.remove();
      history.hidden = false;
      $('#agent-chat-empty').hidden = true;
      const scroll = history.parentElement;
      scroll.scrollTop = scroll.scrollHeight;
      if (composer.value.trim() === text) composer.value = '';
      setAttachment(null);
      answer.textContent = '';
    } catch (error) { answer.textContent = error.message; }
    finally { submit.disabled = false; pick.disabled = false; clear.disabled = false; }
  });
  const status = document.querySelector('#live-status');
  const stage = document.querySelector('#assistant-stage');
  const toggle = document.querySelector('#live-toggle');
  const stop = document.querySelector('#ongoing-live');
  const error = document.querySelector('#live-error');
  const events = document.querySelector('#live-events');
  const labels = {idle:'Suhbatga tayyor', connecting:'Ulanmoqda…', live:'A01 tinglayapti',
    stopping:'Yakunlanmoqda…', error:'Ulanish yakunlandi'};
  const kinds = {user:'Siz', assistant:'Yordamchi', action:'Amal', error:'Xato'};
  const actions = {point:'Kursor bilan ko‘rsatildi', click:'Bosildi', double_click:'Ikki marta bosildi',
    right_click:'Kontekst menyusi ochish buyrug‘i', scroll:'Sahifa aylantirildi', drag:'Sudrash buyrug‘i',
    type:'Matn kiritildi', shortcut:'Tugmalar bosildi', open_app:'Dastur ochish buyrug‘i Windows yoki Mac’ga yuborildi',
    open_url:'Sayt brauzerga yuborildi', search_web:'Qidiruv brauzerga yuborildi'};
  let active = false, busy = false, polling = false, lastEvents = '';
  let revision = 0;
  let shownMark = 0;
  let streamActive = false, framePending = false, generation = 0, mouthTimer = 0;
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let lastVoice = -Infinity, restingLabel = labels.idle;
  const trace = document.querySelector('#voice-trace');
  const pen = trace.getContext('2d');
  const levels = new Float32Array(57);
  function drawTrace() {
    pen.clearRect(0,0,trace.width,trace.height);
    pen.beginPath();
    levels.forEach((v,i) => { const x=i*4, amp=v*12;
      if (!i) pen.moveTo(x,14);
      pen.lineTo(x+1,14-amp); pen.lineTo(x+2,14+amp); pen.lineTo(x+3,14);
    });
    pen.strokeStyle='#82d9ff'; pen.lineWidth=1.35; pen.stroke();
  }
  function resetFace() {
    generation++; lastVoice = -Infinity;
    window.voiceAvatar.setPose(0,0); levels.fill(0); drawTrace(); updateStatus();
  }
  function updateStatus() {
    // Keep the caption steady across short gaps between syllables.
    const speaking = streamActive && performance.now() - lastVoice < 220;
    stage.toggleAttribute('data-speaking', speaking);
    const label = speaking ? 'A01 gapiryapti' : restingLabel;
    if (status.textContent !== label) status.textContent = label;
  }
  drawTrace();
  function scheduleMouth() {
    if (mouthTimer || framePending || !streamActive || state.page !== 'agent' || document.hidden) return;
    mouthTimer = setTimeout(readMouth, reducedMotion.matches ? 100 : 33);
  }
  async function readMouth() {
    mouthTimer = 0;
    if (!streamActive || state.page !== 'agent' || document.hidden) return;
    const epoch=generation;
    framePending=true;
    try {
      const [open, spread]=await rpc('live-mouth');
      if (epoch!==generation || !streamActive) return;
      if (!reducedMotion.matches) window.voiceAvatar.setPose(open,spread);
      if (open > 0) lastVoice = performance.now();
      updateStatus();
      levels.copyWithin(0,1);levels[levels.length-1]=open;drawTrace();
    } catch { resetFace(); }
    finally { framePending=false; scheduleMouth(); }
  }
  function refreshMouth() {
    clearTimeout(mouthTimer);
    mouthTimer = 0;
    resetFace();
    scheduleMouth();
  }
  document.addEventListener('visibilitychange', refreshMouth);
  window.addEventListener('hashchange', refreshMouth);
  reducedMotion.addEventListener('change', refreshMouth);
  const mark = document.querySelector('#live-mark');
  async function displayMark(id) {
    if (id === shownMark) return;
    shownMark = id;
    mark.hidden = true;
    const image = mark.querySelector('img');
    image.removeAttribute('src');
    if (!id) return;
    try {
      const annotation = await rpc('live-mark');
      if (id !== shownMark || annotation.id !== id) return;
      image.src = annotation.image;
      const pin = mark.querySelector('i');
      pin.style.left = annotation.x / 10 + '%';
      pin.style.top = annotation.y / 10 + '%';
      mark.querySelector('figcaption').textContent = annotation.label;
      mark.hidden = false;
    } catch (e) { toast(e.message, true); }
  }

  const mic = document.querySelector('#live-mute');
  const cutIn = document.querySelector('#live-cut-in');
  const headphones = document.querySelector('#live-headphones');
  const floating = document.querySelector('#live-float');
  const audioDialog = $('#live-audio-dialog');
  const audioStatus = $('#live-audio-status');
  const audioInputs = {input:$('#live-microphone'), output:$('#live-speaker')};
  $('#live-audio-open').addEventListener('click', async () => {
    audioDialog.showModal();
    audioStatus.textContent = 'Qurilmalar aniqlanmoqda…';
    const selects = Object.values(audioInputs);
    selects.forEach(select => select.disabled = true);
    try {
      const devices = await rpc('live-audio-devices');
      for (const [type, select] of Object.entries(audioInputs)) {
        const previous = select.selectedOptions[0];
        select.replaceChildren(new Option('Tizim tanlovi', ''), ...devices[type].map(device =>
          new Option(`${device.name.replace(/\s+/g, ' ')} · ${device.host}`, device.id)));
        const choice = [...select.options].find(option => option.value === previous.value && option.text === previous.text);
        if (choice) select.value = choice.value;
      }
      audioStatus.textContent = active ? 'Qurilmani almashtirish uchun suhbatni yakunlang.' : 'Tanlov keyingi suhbatda ishlatiladi.';
      selects.forEach(select => select.disabled = active);
    } catch (error) { audioStatus.textContent = error.message; }
  });
  mic.addEventListener('click', async () => {
    try { paint(await rpc('live-mute', {muted:mic.getAttribute('aria-pressed') !== 'true'})); }
    catch (e) { toast(e.message, true); }
  });
  cutIn.addEventListener('click', async () => {
    try {
      revision++;
      paint(await rpc('live-cut-in'));
      resetFace();
    } catch (e) { toast(e.message, true); }
  });
  floating.addEventListener('click', async () => {
    const enabled = !document.body.classList.contains('floating');
    try {
      await rpc('live-float', {enabled});
      document.body.classList.toggle('floating', enabled);
      floating.textContent = enabled ? 'To‘liq oyna' : 'Oynalar ustida';
    } catch (e) { toast(e.message, true); }
  });
  document.querySelector('#save-live-key').addEventListener('click', async event => {
    const button = event.currentTarget, input = document.querySelector('#live-key'), message = document.querySelector('#key-state');
    button.disabled = true;
    message.textContent = 'Tekshirilmoqda…';
    try {
      await rpc('live-key', {key:input.value, environment:'local'});
      message.textContent = 'Kalit saqlandi.';
    } catch (e) {
      message.textContent = e.message;
    } finally {
      input.value = '';
      button.disabled = false;
    }
  });
  function paint(result) {
    if (streamActive && result.phase !== 'live') resetFace();
    streamActive=result.phase==='live';
    scheduleMouth();
    active = ['connecting','live','stopping'].includes(result.phase);
    displayMark(result.mark_id || 0);
    restingLabel = (labels[result.phase] || labels.idle) + (active ? (result.environment === 'server' ? ' · VPS' : ' · Shu kompyuter') : '');
    const mode = active ? result.mode : result.suggested_mode;
    document.querySelector('#live-detail').textContent = result.wake_listening && !active
      ? 'Qarsak chaling va «Salom, Agent 01» deng.'
      : mode === 'control' ? 'Kompyuter boshqaruvi yoqilgan.'
      : mode === 'screen' ? 'Ekran ko‘rinadi. Boshqaruvni ruxsatlardan yoqing.'
      : 'Ovoz rejimi. Kompyuterni boshqarish uchun ruxsat bering.';
    stage.dataset.phase = result.phase;
    if (streamActive && result.muted) restingLabel = 'Mikrofon o‘chiq';
    else if (streamActive && result.echo_blocked) restingLabel = 'Mikrofon vaqtincha pauzada';
    updateStatus();
    document.querySelector('#live-input').hidden = !streamActive;
    document.querySelector('#live-mic-level').value = Math.min(100, Math.sqrt(result.input_peak || 0) * 150);
    document.querySelector('#live-mic-hint').hidden = !result.input_quiet;
    headphones.disabled = active || busy;
    stop.hidden = !active;
    mic.hidden = result.phase !== 'live';
    cutIn.hidden = result.phase !== 'live';
    mic.setAttribute('aria-pressed', String(result.muted === true));
    mic.textContent = result.muted ? 'Mikrofonni yoqish' : 'Mikrofonni o‘chirish';
    toggle.disabled = busy || result.phase === 'stopping';
    toggle.textContent = active ? 'Suhbatni yakunlash' : 'Suhbatni boshlash';
    error.hidden = !(result.error || result.wake_error);
    error.textContent = result.error || result.wake_error || '';
    const transcript = result.events || [];
    const snapshot = JSON.stringify(transcript);
    if (snapshot !== lastEvents) {
      const bottom = events.scrollTop + events.clientHeight >= events.scrollHeight - 16;
      lastEvents = snapshot;
      events.replaceChildren(...transcript.map(event => {
        const row = document.createElement('li'), who = document.createElement('strong'), line = document.createElement('span');
        who.textContent = kinds[event.kind] || event.kind;
        line.textContent = event.kind === 'action' ? actions[event.text] || event.text : event.text;
        row.append(who, line);
        return row;
      }));
      if (bottom) events.scrollTop = events.scrollHeight;
    }
    document.querySelector('#live-empty').hidden = transcript.length > 0;
  }
  async function change(end) {
    if (busy) return;
    busy = true;
    if (!end) stopChatPlayback();
    if (end) { streamActive=false;resetFace(); }
    revision++;
    toggle.disabled = stop.disabled = true;
    try {
      if (!end && state.env === 'local' && !await window.requireDesktopSetup('voice')) {
        error.hidden = false;
        error.textContent = 'Jonli suhbat uchun ovoz xizmatini va mikrofonni sozlang.';
        return;
      }
      const result = await rpc(end ? 'live-stop' : 'live-start', {
        mode:null, headphones:headphones.checked,
        input_device:audioInputs.input.value === '' ? null : Number(audioInputs.input.value),
        output_device:audioInputs.output.value === '' ? null : Number(audioInputs.output.value)
      });
      busy = false;
      paint(result);
    } catch (e) {
      error.hidden = false;
      error.textContent = e.message;
    } finally {
      busy = false;
      toggle.disabled = stop.disabled = false;
    }
  }
  toggle.addEventListener('click', () => change(active));
  stop.addEventListener('click', () => change(true));
  document.querySelector('#live-control-setup').addEventListener('click', () => {
    dispatchEvent(new Event('setup-permissions'));
  });
  setInterval(async () => {
    if (!window.pywebview?.api || busy || polling || (!active && state.page !== 'agent')) return;
    const version = revision;
    polling = true;
    try {
      const result = await rpc('live-status');
      if (version === revision) paint(result);
    } catch (e) {
      error.textContent = e.message;
      error.hidden = false;
    } finally { polling = false; }
  }, 550);
})();
