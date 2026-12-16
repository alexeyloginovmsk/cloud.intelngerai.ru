const dialog=document.querySelector('#settings');
const openSettings=(tab='profile')=>{document.querySelectorAll('[data-settings-panel]').forEach(p=>p.hidden=p.dataset.settingsPanel!==tab);document.querySelectorAll('[data-settings-tab]').forEach(b=>b.classList.toggle('selected',b.dataset.settingsTab===tab));if(!dialog.open)dialog.showModal();};
document.querySelectorAll('[data-open-settings]').forEach(b=>b.addEventListener('click',()=>openSettings()));
document.querySelectorAll('[data-settings-tab]').forEach(b=>b.addEventListener('click',()=>openSettings(b.dataset.settingsTab)));
let closingTimer;
function closeSettings(){
    if(!dialog.open || dialog.classList.contains('closing'))return;
    if(window.matchMedia('(prefers-reduced-motion: reduce)').matches){dialog.close();return;}
    dialog.classList.add('closing');
    closingTimer=window.setTimeout(()=>{if(dialog.open)dialog.close();},180);
}
document.querySelector('#close-settings').addEventListener('click',closeSettings);
dialog.addEventListener('cancel',e=>{e.preventDefault();closeSettings();});
dialog.addEventListener('close',()=>{window.clearTimeout(closingTimer);dialog.classList.remove('closing');});
dialog.addEventListener('close',()=>{history.replaceState(null,'',location.pathname);});
if(location.hash==='#settings'||location.hash==='#security')openSettings(location.hash==='#security'?'security':'profile');
const nav=document.querySelector('.sidebar');
document.querySelector('#menu-toggle').addEventListener('click',()=>nav.classList.toggle('visible'));
const search=document.querySelector('#search');
search.addEventListener('input',()=>{const q=search.value.trim().toLowerCase();document.querySelectorAll('[data-searchable]').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(q));});
document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key==='k'){e.preventDefault();search.focus();}});

const collapse=document.querySelector('#sidebar-collapse'),shell=document.querySelector('.shell');
if(collapse&&shell){const applyCollapsed=value=>{shell.classList.toggle('sidebar-collapsed',value);collapse.setAttribute('aria-expanded',String(!value));collapse.setAttribute('aria-label',value?'Развернуть боковую панель':'Свернуть боковую панель');};nav.querySelectorAll('nav a,nav button').forEach(el=>{const label=el.querySelector('span:not(.material-symbols-rounded)');if(label){el.setAttribute('aria-label',label.textContent.trim());el.title=label.textContent.trim()}});try{applyCollapsed(localStorage.getItem('intelenger-sidebar')==='collapsed')}catch{}collapse.addEventListener('click',()=>{const value=!shell.classList.contains('sidebar-collapsed');applyCollapsed(value);try{localStorage.setItem('intelenger-sidebar',value?'collapsed':'expanded')}catch{}})}

// Restore saved layout before enabling transitions to avoid a startup slide.
requestAnimationFrame(()=>{shell?.classList.add('motion-ready')});
