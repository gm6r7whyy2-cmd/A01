(() => {
  const panel = $('#home-cameras');
  const dialog = $('#agent-camera-dialog');
  const grid = $('#home-camera-grid');
  const form = $('#home-camera-form');
  const status = $('#home-camera-status');
  const analysis = $('#home-camera-analysis');
  const question = $('#home-camera-question');
  const answer = $('#home-camera-answer');
  const submit = question.querySelector('[type=submit]');
  const cards = new Map();
  const inView = new Set();
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) inView.add(entry.target);
      else inView.delete(entry.target);
    }
  }, {root: grid, rootMargin: '48px'});
  let rows = [], selected = '', editing = null, provider = '', busy = false, asking = false, loaded = false;
  let generation = 0;

  function visible() {
    return dialog.open && !document.hidden && state.page === 'agent' && !document.body.classList.contains('floating');
  }

  function when(at) {
    return new Date(at).toLocaleTimeString('uz-UZ', {timeZone: 'Asia/Tashkent', hour: '2-digit',
      minute: '2-digit', second: '2-digit', hour12: false});
  }

  function cameraCard(row) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'home-camera-card';
    const viewport = document.createElement('span');
    viewport.className = 'home-camera-viewport';
    const image = document.createElement('img');
    image.alt = '';
    image.hidden = true;
    const unavailable = document.createElement('span');
    unavailable.textContent = 'Kadr kutilmoqda…';
    viewport.append(image, unavailable);
    const caption = document.createElement('span');
    caption.className = 'home-camera-caption';
    const name = document.createElement('strong');
    name.textContent = row.name;
    const stamp = document.createElement('small');
    caption.append(name, stamp);
    button.append(viewport, caption);
    button.addEventListener('click', () => {
      select(row.id);
      window.dispatchEvent(new CustomEvent('home-camera-preview', {detail: row}));
      updatePreview(row.id);
    });
    return {button, image, unavailable, stamp, frame: ''};
  }

  function selection() {
    const row = rows.find(camera => camera.id === selected);
    analysis.hidden = !row;
    for (const [id, card] of cards) card.button.setAttribute('aria-pressed', String(id === selected));
    if (!row) return;
    $('#home-camera-target').textContent = row.name + ' kamerasi haqida savol';
    $('#home-camera-provider').textContent = provider
      ? 'Savol yuborilganda joriy kadr ' + (provider === 'gemini' ? 'Gemini' : 'OpenAI') + '’ga uzatiladi.'
      : 'Savol berish uchun bu kompyuterda Gemini yoki OpenAI API kalitini sozlang.';
    submit.disabled = asking || !provider;
  }

  function updatePreview(id) {
    const card = cards.get(id);
    if (!card) return;
    const image = $('#home-camera-image');
    if (card.frame && image.getAttribute('src') !== card.image.getAttribute('src')) image.src = card.image.src;
    image.hidden = !card.frame;
    $('#home-camera-frame-status').textContent = card.frame ? card.stamp.textContent : card.unavailable.textContent;
  }

  async function select(id) {
    if (selected !== id && !asking) answer.hidden = true;
    selected = id;
    selection();
    try {
      await rpc('camera-select', {id});
    } catch (error) {
      toast(error.message, true);
    }
  }

  function render(data) {
    rows = data.cameras;
    provider = data.provider;
    selected = data.selected || rows[0]?.id || '';
    generation++;
    observer.disconnect();
    inView.clear();
    cards.clear();
    for (const row of rows) cards.set(row.id, cameraCard(row));
    grid.replaceChildren(...Array.from(cards.values(), card => card.button));
    for (const card of cards.values()) observer.observe(card.button);
    status.textContent = rows.length ? rows.length + ' ta kamera' : 'Kamerani IP manzili yoki oqim havolasi orqali ulang.';
    selection();
    if (selected && !data.selected) select(selected);
  }

  async function poll() {
    if (!visible() || busy) return;
    busy = true;
    try {
      if (!loaded) {
        render(await rpc('camera-list'));
        loaded = true;
      }
      if (!cards.size || !visible()) return;
      const request = generation;
      const known = Object.fromEntries(Array.from(cards)
        .filter(([id, card]) => id === selected || inView.has(card.button))
        .map(([id, card]) => [id, card.frame]));
      const frames = await rpc('camera-frames', {known});
      if (request !== generation || !visible()) return;
      for (const frame of frames) {
        const card = cards.get(frame.id);
        if (!card) continue;
        if (frame.jpeg) {
          card.frame = frame.frame_id;
          card.image.src = 'data:image/jpeg;base64,' + frame.jpeg;
        }
        card.image.hidden = !frame.at;
        card.unavailable.hidden = !!frame.at;
        card.unavailable.textContent = frame.error || 'Kadr kutilmoqda…';
        card.stamp.textContent = frame.at ? 'Kadr · ' + when(frame.at) : frame.error ? 'Ulanishda xato' : 'Ulanmoqda';
        if (frame.id === selected && $('#media-dialog').open && !$('#home-camera-monitor').hidden) updatePreview(frame.id);
      }
      status.textContent = rows.length + ' ta kamera';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
    }
  }

  function updateForm() {
    const kind = form.elements.kind.value;
    const onvif = kind === 'onvif';
    const address = form.elements.url;
    $('#home-camera-url-label').textContent = onvif ? 'IP manzil' : 'Kamera havolasi';
    address.required = !editing || editing.kind !== kind;
    address.placeholder = !address.required ? 'Saqlangan manzilni ishlatish' : {
      onvif: '192.168.1.20', stream: 'rtsp://192.168.1.20:554/oqim', snapshot: 'http://192.168.1.20/snapshot.jpg'
    }[kind];
    $('#home-camera-help').textContent = onvif
      ? 'Kamerada ONVIF yoqilgan bo‘lsin. Kerak bo‘lsa IP manzilga port va ONVIF loginini qo‘shing.'
      : 'Kamera yoki videoregistrator bergan havolani kiriting. Login va parol talab qilinsa, shu yerda yozing.';
    if (editing) $('#home-camera-help').textContent += ' Ulanishni o‘zgartirish uchun manzilni qayta kiriting.';
  }

  function editor(row) {
    editing = row || null;
    form.reset();
    $('#home-camera-form-error').hidden = true;
    $('#home-camera-form-title').textContent = row ? row.name + ' kamerasini tahrirlash' : 'Kamera qo‘shish';
    form.elements.name.value = row?.name || '';
    form.elements.kind.value = row?.kind || 'onvif';
    updateForm();
    form.hidden = false;
    $('#home-camera-add').setAttribute('aria-expanded', 'true');
    form.elements.name.focus();
  }

  function closeEditor() {
    form.hidden = true;
    form.reset();
    $('#home-camera-add').setAttribute('aria-expanded', 'false');
    $('#home-camera-add').focus();
  }

  $('#home-camera-add').addEventListener('click', () => {
    if (form.querySelector('[type=submit]').disabled) return;
    if (form.hidden || editing) editor();
    else closeEditor();
  });
  $('#hud-home-camera-add').addEventListener('click', () => {
    navigate('agent');
    openCameras();
    if (form.hidden || editing) editor();
    else form.elements.name.focus();
  });
  $('#home-camera-manage').addEventListener('click', () => {
    const dialog = $('#media-dialog');
    dialog.close();
    requestAnimationFrame(() => $('#home-camera-edit').focus());
  });
  $('#home-camera-edit').addEventListener('click', () => {
    if (!form.querySelector('[type=submit]').disabled) editor(rows.find(row => row.id === selected));
  });
  $('#home-camera-cancel').addEventListener('click', closeEditor);
  form.elements.kind.addEventListener('change', updateForm);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const save = event.submitter || form.querySelector('[type=submit]');
    const cancel = $('#home-camera-cancel');
    const error = $('#home-camera-form-error');
    const data = Object.fromEntries(new FormData(form));
    if (editing) data.id = editing.id;
    save.disabled = cancel.disabled = true;
    save.textContent = 'Saqlanmoqda…';
    error.hidden = true;
    try {
      render(await rpc('camera-save', data));
      loaded = true;
      answer.hidden = true;
      closeEditor();
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
    } finally {
      save.disabled = cancel.disabled = false;
      save.textContent = 'Saqlash';
      poll();
    }
  });

  $('#home-camera-remove').addEventListener('click', async () => {
    const row = rows.find(camera => camera.id === selected);
    if (!row || !await confirmAction('Kamerani o‘chirish', row.name + ' paneldan olib tashlanadi.')) return;
    try {
      render(await rpc('camera-remove', {id: row.id}));
      answer.hidden = true;
      if (!form.hidden) closeEditor();
      $('#home-camera-add').focus();
    } catch (error) {
      toast(error.message, true);
    }
  });

  question.addEventListener('submit', async event => {
    event.preventDefault();
    if (asking || !selected || !provider) return;
    const row = rows.find(camera => camera.id === selected);
    asking = true;
    submit.disabled = true;
    answer.hidden = false;
    answer.textContent = row.name + ' kamerasining kadri tahlil qilinmoqda…';
    try {
      const result = await rpc('camera-ask', {id: row.id, question: question.elements.question.value});
      const meta = document.createElement('small');
      meta.textContent = result.frames.map(frame => frame.name + ' · ' + when(frame.at) + ' (Toshkent)').join(', ');
      const text = document.createElement('p');
      text.textContent = result.answer;
      answer.replaceChildren(meta, text);
      answer.hidden = false;
    } catch (error) {
      answer.textContent = row.name + ' · ' + error.message;
      answer.hidden = false;
    } finally {
      asking = false;
      selection();
    }
  });

  function openCameras() {
    if (!dialog.open) dialog.showModal();
    poll();
  }
  $('#agent-camera-jump').addEventListener('click', openCameras);
  $('#agent-cameras-close').addEventListener('click', () => dialog.close());
  setInterval(poll, 850);
})();
