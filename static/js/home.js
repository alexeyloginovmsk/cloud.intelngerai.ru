// Display the actual availability of configured models, not guessed status.
(() => {
  const elements = [...document.querySelectorAll('[data-connection]')];
  async function check(element) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6500);
    let status = 'Не удалось проверить', online = false;
    try {
      const response = await fetch('/studio/status?' + new URLSearchParams({
        provider: element.dataset.provider, model: element.dataset.model
      }), {cache:'no-store', signal:controller.signal});
      if (!response.ok) throw new Error('status');
      const result = await response.json();
      online = result.available === true;
      status = online ? 'Доступна' : 'Недоступна';
    } catch {}
    finally {clearTimeout(timeout);}
    element.dataset.state = online ? 'online' : 'offline';
    element.querySelector('[data-connection-label]').textContent = status;
    const setup = document.querySelector('[data-setup-model]');
    if (setup && element === elements[0]) setup.textContent = status;
  }
  // Serialize checks rather than creating a burst of health requests.
  (async () => {for (const el of elements) await check(el);})();
})();
