(() => {
  const banner = document.querySelector('#desktop-update');
  const message = banner.querySelector('[role=status]');
  const install = banner.querySelector('button');
  const campaign = document.querySelector('#desktop-campaign');
  let busy = false;
  let checking = false;
  let started = false;
  const local = action => rpc(action, {environment:'local'});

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
  });

  let expiry;
  async function showCampaign() {
    try {
      const {ad} = await local('campaign-check');
      clearTimeout(expiry);
      campaign.hidden = !ad || localStorage.getItem('a01-dismissed-campaign') === ad.id;
      if (campaign.hidden) return;
      campaign.querySelector('[data-copy]').textContent = ad.text;
      campaign.dataset.id = ad.id;
      // Re-evaluate at expiry even if the next scheduled check is offline.
      expiry = setTimeout(() => { campaign.hidden = true; }, Math.min(ad.ends * 1000 - Date.now(), 2147483647));
    } catch { campaign.hidden = true; }
  }
  campaign.querySelector('[data-open]').addEventListener('click', () => local('campaign-open').catch(e=>toast(e.message,true)));
  campaign.querySelector('[data-dismiss]').addEventListener('click', () => {
    campaign.hidden = true;
    localStorage.setItem('a01-dismissed-campaign', campaign.dataset.id);
  });
  function start() {
    if (started) return;
    started = true;
    check();
    showCampaign();
    setInterval(() => { check(); showCampaign(); }, 6 * 60 * 60 * 1000);
  }
  addEventListener('pywebviewready', start);
  if (window.pywebview?.api) start();
})();
