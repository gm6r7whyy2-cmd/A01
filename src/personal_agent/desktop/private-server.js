(() => {
  const dialog = document.querySelector('#private-server-dialog');
  const form = document.querySelector('#private-server-form');
  const status = document.querySelector('#private-server-status');
  const controls = [...form.querySelectorAll('button[type=submit]')];
  let trigger;
  let busy = false;
  const local = (action, data) => rpc(action, {environment: 'local', ...data});
  document.addEventListener('click', async event => {
    const button = event.target.closest('[data-private-server]');
    if (!button || dialog.open) return;
    trigger = button;
    form.reset();
    status.textContent = '';
    dialog.showModal();
    try {
      const settings = await local('server-settings');
      if (dialog.open && !form.elements.alias.value) {
        form.elements.alias.value = settings.alias;
        form.elements.wrapper.value = settings.wrapper;
      }
    } catch (error) {
      status.textContent = error.message;
    }
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy) return;
    const mode = event.submitter?.value || 'install';
    const alias = form.elements.alias.value.trim();
    const fields = {alias, copy_profile: form.elements.copy_profile.checked,
                    copy_projects: form.elements.copy_projects.checked};
    if (mode === 'link') fields.wrapper = form.elements.wrapper.value;
    busy = true;
    controls.forEach(control => { control.disabled = true; });
    status.textContent = 'Serverga ulanilmoqda…';
    try {
      const result = await local('server-' + mode, fields);
      if (result.queued) toast('Server o‘rnatilmoqda. Holati yuqorida ko‘rinadi.');
      if (result.configured) {
        toast('Server ulandi.');
        state.env = 'server';
        render();
        dispatchEvent(new Event('a01-environment-change'));
      }
      dialog.close();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
      controls.forEach(control => { control.disabled = false; });
    }
  });
  document.querySelector('#private-server-close').onclick = () => dialog.close();
  dialog.addEventListener('close', () => trigger?.focus());
})();
