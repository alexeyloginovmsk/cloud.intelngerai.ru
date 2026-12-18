(() => {
  const settings = document.querySelector('#settings');
  const settingsMenu = document.querySelector('#settings-menu');
  const welcome = document.querySelector('#welcome');
  if (welcome) {
    const hour = new Date().getHours();
    welcome.textContent = hour < 5 ? 'Доброй ночи' : hour < 12 ? 'Доброе утро' : hour < 18 ? 'Добрый день' : 'Добрый вечер';
  }
  async function loadTeam(target) {
    if (target.hasAttribute('aria-busy') || target.querySelector('[data-team]')) return;
    target.setAttribute('aria-busy','true');
    target.textContent = 'Загрузка…';
    try {
      const response = await fetch('/team', {cache:'no-store'});
      if (!response.ok || response.redirected) throw Error();
      const page = new DOMParser().parseFromString(await response.text(),'text/html');
      const section = page.querySelector('[data-team="'+target.dataset.loadTeam+'"]');
      if (!section || page.documentElement.dataset.orgId !== document.documentElement.dataset.orgId) throw Error();
      section.querySelector("h2")?.remove();
      target.replaceChildren(section);
    } catch {
      const link = document.createElement('a');
      link.href = '/team';
      link.textContent = 'Не удалось загрузить данные. Открыть команду →';
      target.replaceChildren(link);
    } finally { target.removeAttribute('aria-busy'); }
  }
  const openSettings = (tab='profile') => {
    if (settingsMenu) settingsMenu.value = tab;
    document.querySelectorAll('[data-settings-panel]').forEach(p => p.hidden = p.dataset.settingsPanel !== tab);
    document.querySelectorAll('[data-settings-tab]').forEach(b => {
      const current = b.dataset.settingsTab === tab;
      b.classList.toggle('selected', current);
      if (current) b.setAttribute('aria-current','page');
      else b.removeAttribute('aria-current');
    });
    if (!settings.open) {
      settings.showModal();
      settings.querySelector('#close-settings').focus({preventScroll:true});
    }
    settings.querySelector('.settings-body').scrollTop = 0;
    settings.querySelectorAll('[data-load-team]').forEach(el => {
      if (!el.closest('[hidden]')) loadTeam(el);
    });
  };
  document.querySelectorAll('[data-open-settings]').forEach(b => b.addEventListener('click', e => {e.preventDefault();closeMobile();openSettings(b.dataset.openSettings || 'profile')}));
  document.querySelectorAll('[data-settings-tab]').forEach(b => b.addEventListener('click', () => openSettings(b.dataset.settingsTab)));
  settingsMenu?.addEventListener('change', () => {
    if (settingsMenu.value === 'integrations') location.assign('/integrations');
    else openSettings(settingsMenu.value);
  });
  const photo = document.querySelector('#avatar-file');
  const photoStatus = document.querySelector('#photo-status');
  const photoSave = document.querySelector('#avatar-save');
  if (photo && photoSave) {
    const syncPhoto = () => {
      const file = photo.files[0];
      const invalid = file && (file.size > 5 * 1024 * 1024 || !/image\/(jpeg|png|webp)$/.test(file.type));
      const message = invalid ? 'Выберите JPEG, PNG или WebP размером до 5 МБ.' : '';
      photo.setCustomValidity(message);
      photoSave.hidden = !file;
      photoSave.disabled = Boolean(invalid);
      photo.setAttribute('aria-invalid', invalid ? 'true' : 'false');
      photoStatus.hidden = !file;
      photoStatus.classList.toggle('danger', Boolean(invalid));
      photoStatus.textContent = message || (file ? file.name : '');
    };
    photo.addEventListener('change', syncPhoto);
    syncPhoto();
  }
  settings.querySelectorAll('form[action^="/account/"]').forEach(form => form.addEventListener('submit', event => {
    if (event.defaultPrevented) return;
    const submit = form.querySelector('button:not([type]),button[type="submit"]');
    if (!submit) return;
    submit.disabled = true;
    form.setAttribute('aria-busy','true');
    // Retain original text when returning through the browser history.
    submit.dataset.originalLabel = submit.textContent;
    submit.textContent = 'Сохраняем…';
  }));
  window.addEventListener('pageshow', () => {
    settings.querySelectorAll('button[data-original-label]').forEach(button => {
      button.disabled = false;
      button.textContent = button.dataset.originalLabel;
      button.form?.removeAttribute('aria-busy');
      delete button.dataset.originalLabel;
    });
  });
  let closingTimer;
  function closeSettings() {
    if (!settings.open || settings.classList.contains('closing')) return;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {settings.close();return;}
    settings.classList.add('closing');
    closingTimer = setTimeout(() => {if(settings.open)settings.close()},180);
  }
  document.querySelector('#close-settings').addEventListener('click',closeSettings);
  settings.addEventListener('cancel',e => {e.preventDefault();closeSettings()});
  settings.addEventListener('close',() => {
    clearTimeout(closingTimer);settings.classList.remove('closing');
    if (['#settings','#security'].includes(location.hash)) history.replaceState(null,'',location.pathname+location.search);
  });

  const nav = document.querySelector('.app-sidebar'), shell = document.querySelector('.shell');
  const menu = document.querySelector('#menu-toggle'), backdrop = document.querySelector('#mobile-backdrop');
  function closeMobile(){nav.classList.remove('visible');backdrop.hidden=true;menu.setAttribute('aria-expanded','false')}
  menu.addEventListener('click',() => {const visible=nav.classList.toggle('visible');backdrop.hidden=!visible;menu.setAttribute('aria-expanded',String(visible))});
  document.querySelector('#menu-close').addEventListener('click',closeMobile);
  backdrop.addEventListener('click',closeMobile);
  matchMedia('(min-width:851px)').addEventListener('change',closeMobile);

  const collapse=document.querySelector('#sidebar-collapse');
  const applyCollapsed = value => {
    shell.classList.toggle('sidebar-collapsed',value);
    collapse.setAttribute('aria-expanded',String(!value));
    collapse.setAttribute('aria-label',value?'Развернуть боковую панель':'Свернуть боковую панель');
  };
  try {applyCollapsed(localStorage.getItem('intelenger-sidebar')==='collapsed')} catch {}
  collapse.addEventListener('click',() => {
    const value=!shell.classList.contains('sidebar-collapsed');applyCollapsed(value);
    try {localStorage.setItem('intelenger-sidebar',value?'collapsed':'expanded')} catch {}
  });
  requestAnimationFrame(() => shell.classList.add('motion-ready'));

  const orgButton = document.querySelector('#org-switcher-open'), orgDialog = document.querySelector('#organization-switcher');
  function openOrganizations(anchor=orgButton) {
    if (orgDialog.open) return;
    const rect=anchor.getBoundingClientRect();
    const top = Math.min(Math.max(12,rect.bottom+8),Math.max(12,innerHeight-280));
    orgDialog.style.setProperty('--dialog-left',Math.max(12,Math.min(rect.left,innerWidth-374))+'px');
    orgDialog.style.setProperty('--dialog-top',top+'px');
    orgDialog.showModal();
    orgButton.setAttribute('aria-expanded','true');
  }
  orgButton.addEventListener('click',() => openOrganizations());
  const switchCompany = document.querySelector('#settings-switch');
  switchCompany.addEventListener('click',() => openOrganizations(switchCompany));
  orgDialog.addEventListener('close',() => {
    orgButton.setAttribute('aria-expanded','false');
    if(location.hash==='#organizations')history.replaceState(null,'',location.pathname+location.search);
  });
  document.querySelectorAll('[data-organization-form]').forEach(form => form.addEventListener('submit',() => {
    // Don't carry AI draft context across organizations.
    try {sessionStorage.removeItem('intelenger-draft')} catch {}
  }));

  const searchDialog=document.querySelector('#workspace-search-dialog'), search=document.querySelector('#search');
  const sections=document.querySelector('#search-sections'), results=document.querySelector('#search-results'), status=document.querySelector('#search-status');
  const navItems=[...nav.querySelectorAll('[data-searchable]')];
  let searchTimer, searchController, searchVersion=0;
  function copySections(q='') {
    sections.replaceChildren();
    navItems.filter(item=>item.textContent.trim().toLowerCase().includes(q.toLowerCase())).forEach(item=>{
      const el=document.createElement(item.tagName==='A'?'a':'button');el.className='search-result-button';el.textContent=item.textContent.trim();
      if(item.tagName==='A')el.href=item.href;
      else {el.type='button';el.addEventListener('click',()=>{searchDialog.close();openSettings(item.dataset.openSettings||'profile')})}
      sections.append(el);
    });
  }
  function searchNow() {
    clearTimeout(searchTimer);searchController?.abort();const version=++searchVersion;
    const q=search.value.trim();copySections(q);results.replaceChildren();status.textContent='';
    if(!q)return;
    status.textContent='Поиск…';
    searchTimer=setTimeout(async()=>{
      searchController=new AbortController();
      try {
        const response=await fetch('/workspace/search?'+new URLSearchParams({q}),{signal:searchController.signal,cache:'no-store'});
        if(!response.ok)throw Error();
        const data=await response.json();
        if(version!==searchVersion)return;
        for(const item of data.results){
          const a=document.createElement('a'), name=document.createElement('span'), type=document.createElement('small');
          // Server only returns local URLs and escaped display text.
          if(!item.href.startsWith('/') || item.href.startsWith('//'))continue;
          a.href=item.href;name.textContent=item.name;type.textContent=item.kind;a.append(name,type);results.append(a);
        }
        status.textContent=data.results.length ? 'Результаты' : (sections.children.length ? '' : 'Ничего не найдено');
      }catch(error){if(version===searchVersion && error.name!=='AbortError')status.textContent='Не удалось выполнить поиск.'}
    },200);
  }
  function openSearch(){closeMobile();if(!searchDialog.open)searchDialog.showModal();search.focus();searchNow()}
  document.querySelector('#search-open').addEventListener('click',openSearch);
  search.addEventListener('input',searchNow);
  searchDialog.addEventListener('close',()=>{clearTimeout(searchTimer);searchController?.abort();++searchVersion;search.value=''});
  document.addEventListener('keydown',e => {
    if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k' && !settings.open && !orgDialog.open){e.preventDefault();openSearch()}
    if(e.key==='Escape' && !document.querySelector('dialog[open]'))closeMobile();
  });
  [orgDialog,searchDialog].forEach(dialog=>{
    // Search inputs may consume Escape to clear their value instead of closing a modal.
    dialog.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();dialog.close();}},true);
    dialog.querySelector('[data-dialog-close]').addEventListener('click',()=>dialog.close());
    dialog.addEventListener('click',e=>{if(e.target===dialog){const rect=dialog.getBoundingClientRect();if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)dialog.close()}});
  });
  if(location.hash==='#settings'||location.hash==='#security')openSettings(location.hash==='#security'?'security':'profile');
  if(location.hash==='#organizations')openOrganizations();
})();
