(()=>{
const input=document.querySelector('#home-idea'),form=document.querySelector('#home-prompt');
document.querySelectorAll('[data-home-prompt]').forEach(b=>b.addEventListener('click',()=>{input.value=b.dataset.homePrompt;input.focus()}));
const project=document.querySelector('#home-project'),brand=document.querySelector('#home-brand'),model=document.querySelector('#home-model');
project.addEventListener('change',()=>{const id=project.selectedOptions[0]?.dataset.brand||'';if(id){brand.value=id;brand.disabled=true}else{brand.disabled=false}});
form.addEventListener('submit',e=>{e.preventDefault();if(!input.value.trim())return;try{sessionStorage.setItem('intelenger-draft',JSON.stringify({prompt:input.value,project:project.value,brand:brand.value,provider:model.selectedOptions[0]?.dataset.provider||'local',model:model.value}));location.assign(form.action)}catch{alert('Не удалось сохранить черновик. Откройте AI Studio напрямую.')}});
const invite=document.querySelector('#invite-dialog');document.querySelector('#invite-open')?.addEventListener('click',()=>invite.showModal());document.querySelector('#invite-close')?.addEventListener('click',()=>invite.close());
const overview=document.querySelector('#home-overview'),list=document.querySelector('#home-project-list'),count=document.querySelector('#home-brand-count'),status=document.querySelector('#overview-status');
const skeletons=[...overview.querySelectorAll('.home-skeleton')];
function loading(on){overview.setAttribute('aria-busy',String(on));list.hidden=count.hidden=on;skeletons.forEach(x=>x.hidden=!on)}
const labels={draft:'Черновик',active:'В работе',review:'На согласовании',done:'Завершён'};
function el(tag,cls,txt){const node=document.createElement(tag);node.className=cls;node.textContent=txt;return node}
loading(true);
const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),10000);
fetch('/workspace/overview',{cache:'no-store',signal:controller.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(data=>{
if(!Array.isArray(data.projects)||!Number.isInteger(data.brand_count))throw Error();
if(data.projects.length){const rows=data.projects.map(p=>{const a=el('a','brand-row','');a.href='/projects/'+encodeURIComponent(p.id);const icon=el('span','brand-monogram','');icon.append(el('span','material-symbols-rounded','folder'));const text=el('span','brand-row-text','');text.append(el('strong','',p.name),el('small','',labels[p.status]||p.status));a.append(icon,text,el('span','material-symbols-rounded','chevron_right'));return a});list.replaceChildren(...rows)}
count.querySelector('strong').textContent=String(data.brand_count);
}).catch(()=>{status.textContent='Не удалось обновить данные. Показаны данные при открытии страницы.';status.hidden=false}).finally(()=>{clearTimeout(timeout);loading(false)});
})();
