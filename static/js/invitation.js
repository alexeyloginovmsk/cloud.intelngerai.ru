(() => {
  const button = document.querySelector('#copy-invite');
  const code = document.querySelector('#invite-code code');
  const status = document.querySelector('#invite-copy-status');
  if (!button || !code || !status) return;
  button.hidden = false;
  button.addEventListener('click', async () => {
    try {
      if (!navigator.clipboard) throw Error();
      await navigator.clipboard.writeText(code.textContent.trim());
      status.textContent = 'Код скопирован.';
    } catch {
      const selection = window.getSelection(), range = document.createRange();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = 'Код выделен. Скопируйте его вручную.';
    }
  });
})();
