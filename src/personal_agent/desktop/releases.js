(() => {
  const banner = document.querySelector('#desktop-update');
  const message = banner.querySelector('[role=status]');
  const install = banner.querySelector('button');
  const campaign = document.querySelector('#desktop-campaign');
  const privacy = document.querySelector('#installation-privacy');
  const optIn = document.querySelector('#installation-opt-in');
  const privacyStatus = document.querySelector('#installation-status');
  let busy = false;
  let checking = false;
  let started = false;
  const local = (action, args) => rpc(action, {environment:'local', ...args});

  async function check(manual = false) {
    if (checking || busy) return;
    checking = true;
    try {
      const result = await local('release-check');
      banner.hidden = !result.available;
      if (result.available) message.textContent = 'A01 ' + result.available + ' tayyor. Sizda ' + result.installed + ' o‘rnatilgan.';
      else if (manual) toast(result.supported ? 'A01 ' + result.installed + ' — eng yangi versiya.' :
        'A01 ' + result.installed + '. Avtomatik o‘rnatish uchun desktop paketini ishga tushiring.');
      if (result.error) toast(result.error, true);
    } catch (error) {
      if (manual) toast('Relizni tekshirib bo‘lmadi. Internetni tekshiring.', true);
    } finally { checking = false; }
  }

  install.addEventListener('click', async () => {
    if (busy) return;
    busy = true;
    install.disabled = true;
    const label = message.textContent;
    message.textContent = 'Paket yuklanmoqda va tekshirilmoqda…';
    try { await local('release-install'); }
    catch (error) { message.textContent = label; toast(error.message, true); }
    finally { busy = false; install.disabled = false; }
  });
  document.addEventListener('click', e => {
    if (e.target.closest('[data-check-release]')) check(true);
    if (e.target.closest('[data-installation-privacy]')) {
      privacy.showModal();
      optIn.disabled = true;
      privacyStatus.textContent = '';
      local('installation-status').then(result => { optIn.checked = result.enabled; })
        .catch(error => { privacyStatus.textContent = error.message; })
        .finally(() => { optIn.disabled = false; });
    }
  });
  optIn.addEventListener('change', async () => {
    optIn.disabled = true;
    try {
      const result = await local('installation-save', {enabled: optIn.checked});
      privacyStatus.textContent = result.enabled ? 'Statistika yoqildi.' : 'Statistika o‘chirildi.';
    } catch (error) {
      optIn.checked = !optIn.checked;
      privacyStatus.textContent = error.message;
    } finally { optIn.disabled = false; }
  });

  let expiry, items = [];
  const storageKey = 'a01-dismissed-campaigns';
  function dismissed() {
    try {
      const records = JSON.parse(localStorage.getItem(storageKey) || '[]');
      return Array.isArray(records) ? records : [];
    } catch { return []; }
  }
  function renderCampaign() {
    clearTimeout(expiry);
    const selected = items.find(item => item.ends * 1000 > Date.now() && !dismissed().includes(item.id) &&
      localStorage.getItem('a01-dismissed-campaign') !== item.id);
    campaign.hidden = !selected;
    if (!selected) return;
    campaign.querySelector('[data-kind]').textContent = selected.kind === 'ad' ? 'Reklama' : 'Xabar';
    campaign.querySelector('[data-title]').textContent = selected.title;
    campaign.querySelector('[data-copy]').textContent = selected.text;
    campaign.querySelector('[data-open]').hidden = !selected.url;
    campaign.dataset.id = selected.id;
    expiry = setTimeout(renderCampaign, Math.min(selected.ends * 1000 - Date.now() + 10, 2147483647));
  }
  async function showCampaign() {
    try {
      const result = await local('campaign-check');
      items = Array.isArray(result?.items) ? result.items : result?.ad ? [result.ad] : [];
    } catch { /* Keep the last campaign until its own expiry if the connection drops. */ }
    renderCampaign();
  }
  campaign.querySelector('[data-open]').addEventListener('click', () =>
    local('campaign-open', {id: campaign.dataset.id}).catch(e=>toast(e.message,true)));
  campaign.querySelector('[data-dismiss]').addEventListener('click', () => {
    localStorage.setItem(storageKey, JSON.stringify([...dismissed(), campaign.dataset.id].slice(-100)));
    renderCampaign();
  });
  function start() {
    if (started) return;
    started = true;
    check();
    showCampaign();
    local('installation-report').catch(() => {});
    setInterval(showCampaign, 5 * 60 * 1000);
    setInterval(() => { check(); local('installation-report').catch(() => {}); }, 6 * 60 * 60 * 1000);
  }
  addEventListener('pywebviewready', start);
  if (window.pywebview?.api) start();
})();
