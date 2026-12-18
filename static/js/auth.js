(() => {
  const create = document.querySelector('#create-organization');
  const join = document.querySelector('#join-organization');
  const company = document.querySelector('#company-name');
  const code = document.querySelector('#invite-code');
  if (!create || !join) return;
  const sync = () => {
    const inviting = document.querySelector('input[name="join_mode"]:checked')?.value === 'invite';
    create.hidden = inviting; join.hidden = !inviting;
    company.disabled = inviting; company.required = !inviting;
    code.disabled = !inviting; code.required = inviting;
    create.querySelectorAll('input[name="edition"]').forEach(r => r.disabled = inviting);
  };
  document.querySelectorAll('input[name="join_mode"]').forEach(r => r.addEventListener('change', sync));
  sync();
})();
