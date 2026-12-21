
'use strict';
const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
const esc = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const svg = (id, cls = 'ic') => `<svg aria-hidden="true" class="${cls}"><use href="#${id}"/></svg>`;
const i = (name, cls = '') => svg('i-' + name, 'ic ' + cls);
const btn = (action, body, cls = 'btn', label = '') =>
  `<button type="button" data-act="${esc(action)}" class="${cls}" ${label ? 'aria-label="' + esc(label) + '" title="' + esc(label) + '"' : ''}>${body}</button>`;
const icon = (a, n, t, cls = 'icon') => btn(a, i(n), cls, t);
const statuses = ['New', 'In progress', 'Waiting on client', 'Resolved'],
  states = ['circle-dashed', 'clock-3', 'circle-pause', 'circle-check'];
const channels = ['WhatsApp', 'Client portal', 'Email', 'Excel', 'Phone'];
const priorities = ['Urgent', 'High', 'Normal', 'Low'];
const topics = ['Payroll', 'Time off', 'Attendance', 'Access', 'Reports', 'Other'];
const articles = [
  [
    'Why is overtime missing?',
    'Check that the shift was approved and falls inside the current pay period. Compare the approved hours with the overtime rules for the employee’s group. If the hours still look wrong, tell us the pay period and which rule you expected.',
  ],
  [
    'How do I check my leave balance?',
    'Open Time off and choose the leave type. Look at the balance on the first day of your planned leave. Check for requests you already booked. If the total looks wrong, include the leave type and date in your ticket.',
  ],
  [
    'What should I include in a support ticket?',
    'Tell us what you were doing, what happened and what you expected. Include the deadline if a pay run is blocked. Hide employee names, pay amounts, bank details and passwords in any screenshots.',
  ],
  [
    'I can’t sign in. What can I try?',
    'Use the link your company gave you and check that you entered your work email. Try the password reset option and check your spam folder. If that fails, contact your administrator or tell us the error text. Never share a password or sign-in code.',
  ],
];
const minute = 60000,
  now = () => Date.now(),
  targets = [60, 240, 480, 1440];
const roles = ['HR lead', 'Administrator', 'Employee'];
function defaultAccess() {
  return { raise: [true, true, false], company: [true, true, false] };
}
const params = new URLSearchParams(location.search);
const viewMode = params.get('view');
let page = 'Tickets',
  view = '',
  tab = 0,
  mode = 'list',
  pg = 0,
  order = 0,
  query = '',
  filters = {},
  client = viewMode !== 'team',
  cid = 0,
  uid = 0,
  companyView = false,
  current = 0,
  chosen = new Set(),
  note = false;
const panel = $('#panel'),
  modal = $('#modal'),
  app = $('#app'),
  live = $('#live');
let toastTimer;
function toast(t) {
  live.textContent = t;
  live.showPopover?.();
  live.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    live.classList.remove('show');
    live.hidePopover?.();
  }, 3200);
}
const meta = $('#desk-token');
const embedded = window.parent !== window && !!window.frameElement?.classList.contains('pbd-frame');
let snapshot, data, agents, agentIds, busy = false;
const names = c => data.clients[c].slice(1);
const requester = t => t.reporter;
const canRaise = () => !client || snapshot.rights.raiseTicket;
const canBrowse = () => client && snapshot.rights.browse;
const canConfigure = () => client && snapshot.rights.configure;
const activeScreen = () => {
  const module = (embedded && window.frameElement.dataset.module) || 'Helpdesk';
  const screen = (embedded && window.frameElement.dataset.screen) || portalLabel();
  const topic = topics.findIndex(value => (module+' '+screen).toLowerCase().includes(value.toLowerCase()));
  return {module, screen, topic: topic < 0 ? 5 : topic};
};
function failure(error) {
  toast(error.message || 'Unable to save the change. Please try again.');
}
async function request(op, fields = {}) {
  const body = new FormData();
  body.set('csrf_token', meta.content);
  body.set('cid', meta.dataset.company);
  body.set('payload', JSON.stringify({...fields, uid:+meta.dataset.uid, team:!client, op}));
  const response = await fetch('/my/helpdesk/command', {method:'POST', body});
  const value = await response.json().catch(()=>null);
  if(!response.ok || !value || value.error){
    if(response.status===403 && snapshot && op==='snapshot') location.reload();
    throw Error(value?.error || 'Could not complete your request. Refresh the page and try again.');
  }
  return value;
}
function load(result) {
  snapshot = result;
  agentIds = [0, result.uid, ...Object.keys(result.agents).map(Number).filter(id=>id!==result.uid)];
  agents = agentIds.map(id=>id ? result.agents[id]||'Support' : 'Unassigned');
  const clients = result.clients.map(c => [c.name,...c.people.map(u=>u.name)]);
  const tickets = result.tickets.map(t=>{
    const c = result.clients[t.c];
    // Keep the public number local to its site. The inbox needs a separate
    // identity so two customers can both have a ticket numbered 42.
    t.id = t.ref + c.source * 4294967296;
    t.u = c.people.findIndex(u=>u.id===t.user);
    if(t.u<0) {
      t.u = clients[t.c].indexOf(t.reporter, c.people.length+1)-1;
      if(t.u<0) t.u = clients[t.c].push(t.reporter)-2;
    }
    if(t.a && !agentIds.includes(t.a)){
      agentIds.push(t.a);
      agents.push(t.owner || 'Former agent');
    }
    t.a = Math.max(0,agentIds.indexOf(t.a));
    for(const msg of t.msgs) for(const f of msg.files||[]){
      f.url = '/my/helpdesk/file/'+c.source+'/'+c.company+'/'+f.id+'?team='+Number(!client);
    }
    return t;
  });
  data = {tickets, clients};
}
function target(index){
  const {company,source} = snapshot.clients[index];
  return {company,source};
}
async function commit(op, fields){
  if(busy) throw Error('Please wait while the change is saved.');
  busy = true;
  try {
    const saved = await request(op,fields);
    const next = await request('snapshot').catch(()=>null);
    if (!next) {
      location.reload();
      throw Error('Saved. Refreshing tickets…');
    }
    load(next);
    return saved;
  } finally { busy = false; }
}
async function update(ts,op,fields={}){
  if(!ts.length || ts.some(t=>t.c!==ts[0].c)) throw Error('Choose tickets for one company at a time.');
  const items = ts.map(({ref,rev})=>({ref,rev}));
  if ('a' in fields) fields.a = agentIds[fields.a];
  return commit(op,{...target(ts[0].c),items,...fields});
}
function finish(message){
  modal.close();
  chosen.clear();
  draw();
  if(panel.open) detail(current,true);
  toast(message);
}
async function submitTickets(form, rows, existing){
  const c=client?cid:+rows[0].c, u=client?uid:+rows[0].u;
  const person = snapshot.clients[c].people[u];
  if(!person) throw Error('Select a person who can raise tickets for this company.');
  if(existing){
    const t = ticket(existing);
    if(!t||!canAppend(t,c,u)) throw Error('Choose an open ticket from this person.');
    await update([t],'append',{user:person.id,body:rows[0].body,files:rows[0].files,
      context:rows[0].context,ch:+rows[0].ch});
    return ticket(existing);
  }
  const dest=target(c);
  form.dataset.receipt ||= crypto.randomUUID();
  const result = await commit('create',{...dest, user:person.id, receipt:form.dataset.receipt,
    rows:rows.map(row=>({title:row.title,body:row.body,ch:+row.ch,p:+row.p,topic:+row.topic,
      context:row.context, files:row.files}))});
  return ticket(result.ids[0]+dest.source*4294967296);
}

const own = t => t.c === cid && t.user === snapshot.uid;
const hasDesk = () => canRaise() || canBrowse();
const canRead = t => !client || (t.c === cid && (canBrowse() || (canRaise() && own(t))));
const canReply = t => !client || (canRaise() && own(t));
const portalLabel = () => canBrowse() ? 'Company tickets' : 'My tickets';
const canAppend = (t,c,u) => t.s !== 3 && t.c === +c && t.u === +u && canReply(t);
const ticket = (id) => data.tickets.find((t) => t.id === +id);
function age(d) {
  let m = Math.floor((now() - d) / minute);
  return m < 1
    ? 'Just now'
    : m < 60
      ? m + 'm ago'
      : m < 1440
        ? Math.floor(m / 60) + 'h ago'
        : Math.floor(m / 1440) + 'd ago';
}
const date = (d) =>
  new Date(d).toLocaleString('en-AU', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const label = (s) => (client ? ['Received', 'In progress', 'Your reply needed', 'Resolved'][s] : statuses[s]);
const status = (s) => `<span class="status s${s}">${i(states[s])}${label(s)}</span>`;
const priority = (p) =>
  `<span class="priority p${p}"><b><u></u><u></u><u></u><u></u></b>${priorities[p]}</span>`;
const channelIcon = (ch) =>
  ch === 0 || ch === 3 ? svg(ch ? 'excel' : 'whatsapp', 'ic') : i(['', 'globe', 'mail', '', 'phone'][ch]);
const channel = (ch) => `<span class="channel ch${ch}">${channelIcon(ch)}${channels[ch]}</span>`;
function logo(c) {
  const paths = [
    '<circle cx="12" cy="12" r="7" fill="none" stroke="currentColor" stroke-width="3"/><ellipse cx="12" cy="12" rx="12" ry="4" transform="rotate(-40 12 12)" fill="none" stroke="currentColor" stroke-width="1.8"/>',
    '<path d="M11 21C2 20 0 12 2 7q10 1 9 14M12 16Q8 4 22 2q1 13-10 14"/>',
    '<path d="m1 20 11-17 11 17h-6l-5-8-5 8z"/>',
    '<rect width="8" height="22" x="8" y="1" rx="3"/><rect width="22" height="8" x="1" y="8" rx="3"/>',
    '<path d="M1 9q5-6 11-2t11-2v6q-5 5-11 2T1 15zm0 8q5-5 11-2t11-2v5q-5 6-11 2T1 23z"/>',
    '<path d="M12 1 1 21l11-5 11 5z"/><circle cx="12" cy="12" r="2" fill="white"/>',
  ];
  return `<span class="company l${c % 6}"><svg viewBox="0 0 24 24" aria-hidden="true">${paths[c % 6]}</svg></span>`;
}

function avatar(a) {
  return `<span class="avatar letters">${a?esc(agents[a]?.[0]||'P'):i('user-round')}</span>`;
}
const person = (a) =>
  `<span title="${esc(agents[a])}" class="person ${a ? '' : 'muted'}">${avatar(a)}<span>${esc(agents[a].split(' ')[0])}</span></span>`;
const company = (c, u = 0, showRole = false) =>
  `<span class="person">${logo(c)}<span class="truncate">${esc(data.clients[c][0])}<small>${esc(names(c)[u]||'')}</small></span></span>`;
const needs = (t) => t.s < 2 && !t.msgs.filter((m) => !m.event && !m.note).at(-1).by;
const late = (t) => t.s < 2 && t.due < now(),
  soon = (t) => t.s < 2 && !late(t) && t.due - now() <= 60 * minute;
const views = {
  'My tickets': (t) => t.a === 1 && t.s !== 3,
  Unassigned: (t) => !t.a && t.s !== 3,
  'Due soon': soon,
  Starred: (t) => t.star,
};
const count = (fn, ts = data.tickets) => ts.filter(fn).length;
const options = (items, n) =>
  items.map((v, k) => `<option value="${k}" ${k === +n ? 'selected' : ''}>${esc(v)}</option>`).join('');
const select = (name, items, n, title, empty = '') =>
  `<label>${title}<select name="${name}" aria-label="${title}">${empty ? '<option value="">' + empty + '</option>' : ''}${options(items, n ?? -1)}</select></label>`;
function reset() {
  companyView = false;
  query = '';
  view = '';
  tab = pg = order = 0;
  filters = {};
  chosen.clear();
}
function navigate(p = 'Tickets', v = '') {
  reset();
  page = p;
  companyView = canBrowse() && page === 'Tickets';
  view = v;
  draw();
  scrollTo(0, 0);
}
function nav(n, ico, num, action = 'nav:' + n) {
  return btn(
    action,
    ico + '<span>' + n + '</span>' + (num != null ? '<b>' + num + '</b>' : ''),
    'nav ' + ((view || page) === n ? 'active' : ''),
  );
}
const brand = `<div class="brand">${svg('brand', 'mark')}Payobook</div>`;
function sidebar() {
  return `<aside>${brand}<nav><h4>Workspace</h4>
 ${nav('Tickets', i('inbox'), data.tickets.length)}${nav('Clients', i('users-round'))}${nav('Reports', i('chart-no-axes-column'))}${nav('Help centre', i('book-open'))}
 <h4>Views</h4>${Object.keys(views)
   .map((n, j) =>
     nav(n, i(['user-round-check', 'user-round-x', 'timer', 'star'][j]), count(views[n]), 'view:' + n),
   )
   .join('')}
 <h4>Channels</h4>${[0, 2, 1, 3, 4]
   .filter((ch) => ch !== 4 || count((t) => t.ch === 4))
   .map((ch) => nav(channels[ch], channelIcon(ch), null, 'channel:' + ch))
   .join('')}
 </nav><footer>${nav('Back to Payobook', i('arrow-left'), null, 'back')}
 <div class="profile"><span class="online">${avatar(1)}</span><div>${esc(snapshot.name)}<small>Support admin</small></div></div></footer></aside>${btn('menu', '', 'shade', 'Close menu')}`;
}
function screenContext(){
  const {module,screen}=activeScreen();
  const navigation=embedded ? window.frameElement.dataset.navigation : module+' › '+screen;
  return {module,screen,navigation,company:data.clients[cid][0],reporter:names(cid)[uid]};
}
function contextCard(context){
  const timestamp = context.at ? new Date(context.at).toLocaleString('en-AU',{
    day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'
  }) : 'Recorded when you send';
  return `<section class="contextCard">
    <h3>${i('panels-top-left')}${context.at?'Reported from Payobook':'Included automatically'}</h3>
    <dl>${[['Module',context.module],['Screen',context.screen],
      ...(context.navigation ? [['Navigation',context.navigation]] : []),['Company',context.company],
      ['Reported by',context.reporter],['Date and time',timestamp]].map(([label,value])=>
        `<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
  </section>`;
}
function fileLink(f){
  const image=f.image;
  return `<a class="link${image?' attachedImage':''}" href="${esc(f.url)}" download="${esc(f.name)}">
    ${image?`<img src="${esc(f.url)}" alt="Attached screenshot">`:''}
    <span>${i('paperclip')} ${esc(f.name)}</span></a>`;
}
// Both client forms use the same attachment and editing path.
const editor = $('#editor');
let capturing=false;
function shotControls(){
  return `<div class="shotBox">
    <div id="shotLabel">
      ${btn('takeShot',i('monitor-smartphone')+'Take screenshot','btn take')}
      <label class="uploadShot">${i('upload')}Upload image<input id="screenshot" type="file" accept="image/png,image/jpeg,image/webp"></label>
    </div>
    <div id="shotPreview"></div>
    <small id="shotError" role="alert"></small>
    <small>Only the visible Payobook page is captured. You can also paste an image up to 2 MB.</small>
    <div id="fallback" hidden>${btn('nativeShot','Try browser capture','link')}<small>Choose this tab only. Your browser will ask for permission.</small></div>
  </div>`;
}
async function shotFiles(file){
  if(!file)return [];
  try { await $('#shotPreview img').decode() }
  catch { throw Error('Check the screenshot or remove it before sending.'); }
  const [image]=await attachment(file,true);
  if (!/\.(png|jpe?g|webp)$/i.test(image.name)) image.name='Screenshot.'+file.type.split('/')[1];
  image.url=image.url.replace('application/octet-stream',file.type);
  image.image=true;
  return [image];
}
function surface(w,h){
  const canvas=document.createElement('canvas');
  canvas.width=w; canvas.height=h;
  return canvas;
}
async function imageFile(canvas){
  // Lossless PNG first. Use WebP only when needed to fit the upload limit.
  const encode=(type,q)=>new Promise(resolve=>canvas.toBlob(resolve,type,q));
  let blob=await encode('image/png');
  for(const quality of [.94,.83,.68]){
    if(blob && blob.size<=2000000)break;
    blob=await encode('image/webp',quality);
  }
  if(!blob||blob.size>2000000)throw Error('The image is too large. Try a smaller area.');
  return new File([blob],'Payobook-'+Date.now()+'.'+blob.type.split('/')[1],{type:blob.type});
}
async function visiblePage(){
  // Render only the visible application. Never include the reporting frame,
  // password fields, nested browsing contexts or cross-origin images.
  const host = embedded ? parent : window;
  if (!window.html2canvas) {
    await new Promise((resolve,reject)=>{
      const script=document.createElement('script');
      script.src='/pb_helpdesk/static/lib/html2canvas-pro.min.js';
      script.onload=resolve;
      script.onerror=reject;
      document.head.append(script);
    });
  }
  const canvas = await window.html2canvas(host.document.body,{
    backgroundColor:'#ffffff', logging:false, allowTaint:false, useCORS:false,
    width:host.innerWidth, height:host.innerHeight, x:host.scrollX, y:host.scrollY,
    scale:Math.min(host.devicePixelRatio||1,2,3200/Math.max(host.innerWidth,host.innerHeight)),
    ignoreElements: el=>el.matches('dialog,iframe,video,input[type=password],#live,[data-private]')
  });
  const pixels = canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data;
  let ink=0;
  for(let n=0;n<pixels.length;n+=32)if(pixels[n+3]>200 && pixels[n]<160)ink++;
  if(ink<25)throw Error('Empty image');
  return canvas;
}

function supportsVerifiedTab(){
  return !!parent.navigator.mediaDevices?.getDisplayMedia &&
    !!navigator.mediaDevices.setCaptureHandleConfig && !!window.MediaStreamTrack?.prototype.getCaptureHandle;
}
async function verifiedTab(){
  // Fallback for desktop browsers that can prove this is the current tab.
  const devices=parent.navigator.mediaDevices, handle=crypto.randomUUID();
  let stream;
  const video=document.createElement('video');
  try{
    devices.setCaptureHandleConfig({handle,permittedOrigins:['*']});
    stream=await devices.getDisplayMedia({audio:false,video:{displaySurface:'browser'},
      preferCurrentTab:true,selfBrowserSurface:'include',monitorTypeSurfaces:'exclude',surfaceSwitching:'exclude'});
    const [track]=stream.getVideoTracks();
    const verify=()=>track.getSettings().displaySurface==='browser' && track.getCaptureHandle()?.handle===handle;
    if(!verify())throw Error('Choose the current Payobook tab.');
    video.muted=true;
    video.srcObject=stream;
    let timer;
    try {
      await Promise.race([video.play(),new Promise((_,reject)=>{
        timer=setTimeout(()=>reject(Error('No frame available')),5000);
      })]);
    } finally { clearTimeout(timer); }
    const canvas=surface(video.videoWidth,video.videoHeight);
    if(!verify()||!canvas.width||!canvas.height)throw Error('This tab could not be verified.');
    canvas.getContext('2d').drawImage(video,0,0);
    return canvas;
  }finally{
    stream?.getTracks().forEach(track=>track.stop());
    video.srcObject=null;
    devices.setCaptureHandleConfig({});
  }
}
modal.addEventListener('cancel',e=>{if(capturing)e.preventDefault()});
async function awaitCapture(native){
  if(capturing || !client || !canRaise() || !modal.open || !$('#screenshot'))return;
  capturing=true;
  const draft=modal.querySelector('form');
  const active=document.activeElement;
  $('#shotError').textContent='';
  modal.classList.add('capturing');
  live.hidePopover?.();
  try{
    if(!native)await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    const canvas=await (native?verifiedTab():visiblePage());
    const result=await imageFile(canvas);
    if(modal.open && draft.isConnected){
      selectShot(result);
      $('#fallback').hidden=true;
    }
  }catch(error){
    if(modal.open && draft.isConnected){
      $('#shotError').textContent=native?
        'No image added. Only the current Payobook tab can be used.':
        'This browser could not capture the page. Upload or paste an image instead.';
      $('#fallback').hidden=!supportsVerifiedTab();
    }
  }finally{
    modal.classList.remove('capturing');
    capturing=false;
    if(modal.open && draft.isConnected){
      const target=$('#shotPreview button')||active;
      target?.focus({preventScroll:true});
      $('.shotBox').scrollIntoView({block:'nearest'});
    }
  }
}

let edits=[], originalImage=null, tool='mask', drag=null, selection=null;
function editScreenshot(){
  if(!shot || !previewUrl || editor.open)return;
  originalImage=$('#shotPreview img');
  if(!originalImage?.naturalWidth)return;
  edits=[]; drag=selection=null;
  editor.innerHTML=`<div class="cap between"><h2>Edit screenshot</h2>${icon('closeEditor','x','Cancel editing')}</div>
    <div class="editTools">
      ${btn('mask',i('lock-keyhole')+'Hide details','btn compact')}
      ${btn('crop',i('crop')+'Crop','btn compact')}
      ${btn('undoShot',i('undo-2')+'Undo','btn compact')}
    </div>
    <p id="editTip" aria-live="polite"></p>
    <div class="stage"><canvas id="work" aria-label="Drag across the screenshot to select an area"></canvas></div>
    <div class="actions">${btn('closeEditor','Cancel')}${btn('saveShot','Save changes','btn primary')}</div>`;
  editor.showModal();
  const work=$('#work');
  work.addEventListener('pointerdown',e=>{
    if(drag || e.button!==0)return;
    e.preventDefault();
    drag={...position(e),id:e.pointerId};
    work.setPointerCapture(e.pointerId);
  });
  work.addEventListener('pointermove',e=>{
    if(drag?.id!==e.pointerId)return;
    selection=rect(position(e));
    paintEdits();
  });
  work.addEventListener('pointerup',e=>{
    if(drag?.id!==e.pointerId)return;
    const r=rect(position(e));
    drag=selection=null;
    if(r.w>=3 && r.h>=3)edits.push({...r,tool});
    paintEdits();
  });
  work.addEventListener('lostpointercapture',()=>{drag=selection=null;paintEdits()});
  setTool('mask');
}
function position(e){
  const canvas=$('#work'), b=canvas.getBoundingClientRect();
  return {x:Math.min(canvas.width,Math.max(0,Math.round((e.clientX-b.left)*canvas.width/b.width))),
    y:Math.min(canvas.height,Math.max(0,Math.round((e.clientY-b.top)*canvas.height/b.height)))};
}
function rect(end){
  return {x:Math.min(drag.x,end.x),y:Math.min(drag.y,end.y),w:Math.abs(end.x-drag.x),h:Math.abs(end.y-drag.y)};
}
function setTool(name){
  tool=name;
  for(const button of $$('.editTools button:not([data-act=undoShot])'))
    button.setAttribute('aria-pressed',String(button.dataset.act===name));
  $('#editTip').textContent=tool==='mask'?
    'Drag over each private detail to cover it in black. Save to remove the covered pixels.':
    'Drag a box around the part to keep. Use Undo to try again.';
  paintEdits();
}
function paintEdits(){
  const canvas=$('#work');
  if(!canvas||!originalImage)return;
  // Coordinates are relative to the crop visible when each edit was made.
  let x=0,y=0,w=originalImage.naturalWidth,h=originalImage.naturalHeight;
  const masks=[];
  for(const action of edits){
    if(action.tool==='crop'){x+=action.x;y+=action.y;w=action.w;h=action.h}
    else masks.push({...action,x:x+action.x,y:y+action.y});
  }
  if(canvas.width!==w || canvas.height!==h){canvas.width=w;canvas.height=h}
  const ctx=canvas.getContext('2d');
  ctx.clearRect(0,0,w,h);
  ctx.drawImage(originalImage,x,y,w,h,0,0,w,h);
  ctx.fillStyle='#000';
  masks.forEach(m=>ctx.fillRect(m.x-x,m.y-y,m.w,m.h));
  if(selection){
    const r=selection;
    if(tool==='crop'){
      ctx.fillStyle='#10152c99';
      ctx.beginPath();ctx.rect(0,0,w,h);ctx.rect(r.x,r.y,r.w,r.h);ctx.fill('evenodd');
      ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.strokeRect(r.x,r.y,r.w,r.h);
    }else ctx.fillRect(r.x,r.y,r.w,r.h);
  }
  $('[data-act=undoShot]').disabled=!edits.length;
  $('[data-act=saveShot]').disabled=!edits.length || !!drag;
}
async function saveEdits(){
  if(!editor.open||drag||!edits.length)return;
  const work=$('#work');
  try{
    // Only the flattened result is attached. Never persist the raw capture or edit history.
    const result=await imageFile(work);
    if(!editor.open||!work.isConnected)return;
    selectShot(result);
    editor.close();
  }catch(e){$('#editTip').textContent=e.message}
}
editor.addEventListener('close',()=>{
  originalImage=drag=selection=null;
  edits=[];
  editor.replaceChildren();
  $('#shotPreview button')?.focus({preventScroll:true});
});

let shot=null, previewUrl='';
function clearShot(){
  shot=null;
  if(previewUrl)URL.revokeObjectURL(previewUrl);
  previewUrl='';
  if($('#screenshot')) {
    $('#screenshot').value='';
    $('#shotPreview').replaceChildren();
    $('#shotError').textContent='';
    $('#shotLabel').hidden=false;
  }
}
function selectShot(file){
  if(!file)return;
  clearShot();
  if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>2000000||!file.size){
    $('#shotError').textContent='Choose a PNG, JPG or WebP image up to 2 MB.';
    return;
  }
  shot=file;
  previewUrl=URL.createObjectURL(file);
  $('#shotPreview').innerHTML=`<div>
    <button type="button" data-act="editShot" class="shotThumb" aria-label="Review screenshot"><img alt="Screenshot preview" src="${previewUrl}"></button>
    <div class="shotActions"><strong>${esc(file.name)}</strong><div>${btn('editShot','Edit','link')}${btn('takeShot','Retake','link')}${btn('removeShot','Remove','link')}</div></div></div>`;
  $('#shotLabel').hidden=true;
  $('#shotPreview').scrollIntoView({block:'nearest'});
  $('#shotPreview img').onerror=()=>{
    if(shot!==file)return;
    clearShot();
    $('#shotError').textContent='This image could not be opened. Please choose another screenshot.';
  };
}
modal.addEventListener('close',()=>{if(!modal.open)clearShot()});
modal.addEventListener('paste',e=>{
  if(!modal.open||!$('#screenshot')||editor.open||capturing)return;
  const file=[...e.clipboardData.files].find(f=>f.type.startsWith('image/'));
  if(file){e.preventDefault();selectShot(file)}
});
function reportProblem(){
  if(!client||!canRaise())return;
  clearShot();
  pop('Add Ticket',`<div class="reportBody">
    ${related(cid,uid)}
    ${area('body','What went wrong?','Tell us what you tried and what happened.')}
    ${shotControls()}
    ${contextCard(screenContext())}
    <small class="privacy">${i('shield-check')}Screenshots are optional. Check for private details before sending.</small>
  </div>${actions('Create ticket')}`,'screenReport');
  $('#screenReport textarea').focus({preventScroll:true});
  const existing=$('#screenReport [name=existing]');
  if(existing){
    const button=$('#screenReport .primary');
    existing.onchange=()=>button.textContent=existing.value?'Add reply':'Create ticket';
    existing.closest('details').ontoggle=e=>{
      if(!e.target.open){existing.value='';existing.onchange()}
    };
  }
}
async function sendReport(f,d){
  if(!client||!canRaise())throw Error('Your account cannot create tickets.');
  const c=cid,u=uid,context=screenContext(),topic=activeScreen().topic;
  const file=shot;
  const files=await shotFiles(file);
  if(!modal.open||!f.isConnected||c!==cid||u!==uid||!canRaise())return;
  if(file!==shot)throw Error('The screenshot changed. Check it before sending again.');
  const body=d.body.trim();
  const summary=body.split(/\r?\n/)[0].trim();
  const title=summary.length>86?summary.slice(0,85).trimEnd()+'…':summary;
  let t;
  t = await submitTickets(f,[{body,title,context,topic,p:2,ch:1,files}],d.existing);
  clearShot();
  if(!embedded) render();
  pop(d.existing?'Reply added':'Ticket created',`<div class="receipt">
    ${i('circle-check')}<h3>Ticket #${t.ref}</h3><p>${esc(t.title)}</p>
    <small>${esc(context.module)} · ${esc(context.screen)}</small>
    <div class="actions">${btn('resume','Back to screen')}${btn('reviewTicket:'+t.id,'View ticket','btn primary')}</div>
  </div>`);
}

function header() {
  if(client) return `<header class="productHeader">${btn('back',i('arrow-left')+'My Payobook','btn compact')}<strong>Helpdesk</strong>
 <div class="row deskIdentity"><span>${esc(snapshot.name)}</span>${canRaise()?btn('report',i('circle-help')+'Add Ticket','btn switch'):''}</div></header>`;
  return `<header>${icon('menu', 'panel-left', 'Toggle menu') + '<span class="divider"></span><strong>Helpdesk</strong>'}
 <div class="search">${i('search')}<input id="search" aria-label="Search tickets" placeholder="Search tickets..." value="${esc(query)}"><kbd>⌘ K</kbd></div>
 <div class="row">${icon('updates', 'bell', 'Recent updates', 'icon bell' + (count(needs) ? ' ping' : ''))}<span class="divider"></span>
 ${btn('back', i('arrow-left')+'Payobook', 'btn switch')}</div></header>`;
}
function draw() {
  document.body.classList.toggle('client', client);
  app.innerHTML = (!client ? sidebar() : '') + `<div id="workspace">${header()}<main></main></div>`;
  render();
}
function render() {
  $('main').innerHTML =

    (client ? (portal()) : page === 'Tickets' ? desk() : other());
}
function base() {
  const q = query.toLowerCase().trim().replace(/^#/, '');
  return data.tickets.filter(
    (t) =>
      (!client || (canRead(t) && (own(t) || companyView))) &&
      (!view || views[view]?.(t) || channels[t.ch] === view) &&
      Object.entries(filters).every(([k, n]) => +n === t[k]) &&
      (!q ||
        [
          t.title,
          t.ref,
          data.clients[t.c][0], requester(t),
          channels[t.ch], t.context?.module, t.context?.screen,
          ...t.msgs.flatMap(m=>[m.context?.screen,m.context?.module]),
          ...t.msgs.filter((m) => !client || (!m.note && !m.private)).map((m) => m.text),
        ]
          .join(' ')
          .toLowerCase()
          .includes(q)),
  );
}
const sorts = ['Last updated', 'Oldest first', 'Priority', 'Due first'];
const ordered = (ts) =>
  ts.sort(
    [
      (a, b) => b.updated - a.updated || b.id - a.id,
      (a, b) => a.created - b.created,
      (a, b) => a.p - b.p || a.due - b.due,
      (a, b) => (a.s < 2 ? a.due : Infinity) - (b.s < 2 ? b.due : Infinity),
    ][order],
  );
const pool = () => ordered(base().filter((t) => !tab || (tab === 1 ? needs(t) : late(t))));
const filterCount = () => Object.keys(filters).length;
function desk() {
  const ts = base(),
    shown = pool(),
    any = view || query || filterCount();
  chosen = new Set([...chosen].filter((id) => shown.some((t) => t.id === id)));
  return `<div class="heading"><h1>${esc(view || 'Tickets')} <span class="count">${ts.length}</span></h1>
 <div class="row">${btn('import', i('upload') + 'Import' + i('chevron-down', 'small'))}${btn('new', i('plus') + 'New ticket', 'primary btn')}</div></div>
 <div class="cards">${statuses.map((s, j) => btn('metric:' + j, `<span><span class="cardlabel">${s}</span><strong>${count((t) => t.s === j, ts)}</strong></span><span class="metric-symbol">${i('pb-'+['inbox','clock','messageSquare','checkCircle'][j])}</span>`, 'metric m' + j + (filters.s === j ? ' on' : ''))).join('')}</div>
 ${
   any
     ? `<div class="chips">${[
         view,
         query ? '“' + query + '”' : '',
         ...Object.keys(filters).map(
           (k) =>
             ({
               c: data.clients.map(c => c[0]),
               s: statuses,
               a: agents,
               p: priorities,
               ch: channels,
             })[k][filters[k]],
         ),
       ]
         .filter(Boolean)
         .map((v) => '<span>' + esc(v) + '</span>')
         .join('')}${btn('clear', 'Clear all', 'link')}</div>`
     : ''
 }
 <section class="box"><div class="toolbar"><div class="tabs">${['All tickets', 'Needs reply', 'Overdue'].map((n, k) => btn('tab:' + k, n + (k ? ' <b>' + count(k === 1 ? needs : late, ts) + '</b>' : ''), tab === k ? 'active' : '')).join('')}</div>
 <div class="row tools">${btn('filter', i('sliders-horizontal') + 'Filter' + (filterCount() ? ' · ' + filterCount() : ''), 'btn compact')}${btn('sort', i('arrow-down-up') + '<span>' + sorts[order] + '</span>', 'btn compact', 'Sort tickets')}
 <div class="seg">${['list', 'columns-3'].map((n, k) => icon('mode:' + k, n, k ? 'Board view' : 'List view', 'icon ' + ((mode === 'list') === !k ? 'active' : ''))).join('')}</div></div></div>
 ${chosen.size ? `<div class="bulk">${chosen.size} selected ${btn('bulk', 'Assign or move', 'link')}${btn('deselect', 'Clear', 'link')}</div>` : ''}
 ${!shown.length ? empty() : mode === 'list' ? list(shown) : board(shown)}</section>`;
}
function empty() {
  const helpText = client && !canRaise() ? 'Try another filter or search term.' : 'Try a different view or create a ticket.';
  return `<div class="empty">${i('pb-inbox','emptyIcon')}<h2>No tickets here</h2><p>${helpText}</p>${btn('clear',client?'Clear filters':'Show all tickets')} ${canRaise()?btn('new','New ticket','btn primary'):''}</div>`;
}
function subject(t) {
  return `<span class="subject">${btn('ticket:' + t.id, esc(t.title), 'title')}<small>#${t.ref}<em></em>${channel(t.ch)}${t.msgs.some((m) => m.files?.length) ? i('paperclip', 'small') : ''}${t.star ? i('star', 'gold small') : ''}</small></span>`;
}
function list(ts) {
  pg = Math.min(pg, Math.floor((ts.length - 1) / 10));
  const slice = ts.slice(pg * 10, pg * 10 + 10);
  return `<div class="grid thead"><input type="checkbox" id="all" aria-label="Select this page" ${slice.every((t) => chosen.has(t.id)) ? 'checked' : ''}>${['Ticket', 'Client', 'Status', 'Priority', 'Assignee', 'Updated', ''].map((n) => '<span>' + n + '</span>').join('')}</div>
 ${slice
   .map(
     (
       t,
     ) => `<div class="grid ticket ${chosen.has(t.id) ? 'picked' : ''}" data-ticket="${t.id}"><input type="checkbox" aria-label="Select ticket ${t.id}" value="${t.id}" ${chosen.has(t.id) ? 'checked' : ''}>
 ${subject(t)}${company(t.c,t.u)}${status(t.s)}${priority(t.p)}${person(t.a)}<span class="time" title="${date(t.updated)}">${age(t.updated)}</span>${icon('more:' + t.id, 'ellipsis', 'Actions for ticket ' + t.id)}</div>`,
   )
   .join('')}
 <div class="pager">Showing ${pg * 10 + 1}–${pg * 10 + slice.length} of ${ts.length} tickets<div class="row">${pg ? icon('prev', 'chevron-left', 'Previous page') : ''}${Array.from({ length: Math.ceil(ts.length / 10) }, (_, j) => btn('page:' + j, j + 1, 'icon ' + (j === pg ? 'active' : ''))).join('')}${pg * 10 + slice.length < ts.length ? icon('next', 'chevron-right', 'Next page') : ''}</div></div>`;
}
function board(ts) {
  return `<div class="board">${statuses
    .map(
      (s, k) =>
        `<div class="lane" data-lane="${k}"><div class="between">${status(k)}<b>${count((t) => t.s === k, ts)}</b></div>${
          ts
            .filter((t) => t.s === k)
            .map(
              (t) =>
                `<div class="tile" data-ticket="${t.id}" draggable="true">${company(t.c,t.u)}${subject(t)}<div class="between">${priority(t.p)}${person(t.a)}</div></div>`,
            )
            .join('') || '<div class="drop">Drop a ticket here</div>'
        }</div>`,
    )
    .join('')}</div>`;
}
function clientStatus(t) {
  return !canReply(t) && t.s === 2 ? status(t.s).replace('Your reply needed','Waiting for reply') : status(t.s);
}
function portal() {
  if (!hasDesk()) return `<section class="box empty"><h2>Helpdesk settings</h2>${btn('access','Ticket access','btn primary')}</section>`;
  const all = base().sort((a,b)=>publicTime(b)-publicTime(a)),
    ts = all.filter(t=>!tab || (tab === 1 ? t.s !== 3 : t.s === 3));
  const title = companyView ? 'Company tickets' : 'My tickets';
  const access = canConfigure() ? btn('access',i('sliders-horizontal')+'Ticket access','btn') : '';
  return `<section class="hero">${svg('sky','sky')}<div>
  <h1>Hi ${esc(names(cid)[uid].split(' ')[0])}, how can we help?</h1>
  <p>${canRaise()? 'Ask our team or check an existing ticket.' : 'You can read tickets from everyone in your company.'}</p>
  <div class="heroActions">${canRaise()?btn('new',i('plus')+'New ticket','btn primary'):''}${access}</div></div></section>

  <div class="portal"><div><div class="heading"><h2>${title} <span class="count">${all.length}</span></h2>
  ${canBrowse()?btn('scope',i(companyView?'user-round':'users-round')+(companyView?'My tickets':'Company tickets'),'link scope'):''}</div>
  <section class="box"><div class="toolbar"><div class="tabs">${['All','Open','Resolved'].map((n,k)=>btn('tab:'+k,n,tab===k?'active':'')).join('')}</div>
  <input id="portalSearch" placeholder="Search tickets" aria-label="Search ${title.toLowerCase()}" value="${esc(query)}"></div>
  ${ts.map(t=>btn('ticket:'+t.id,`<span><strong>${esc(t.title)}</strong><small>#${t.ref} · ${companyView?esc(requester(t))+' · ':''}${topics[t.topic]} · ${age(publicTime(t))}</small></span>${clientStatus(t)}${i('chevron-right')}`,'portalitem')).join('')||empty()}</section></div>
  <div><div class="heading"><h2>Quick answers</h2></div>${help()}</div></div>`;
}
let overrides = {};
function accessSettings(policy=snapshot.rules) {
  if(!canConfigure()) return;
  overrides={};
  const rows = roles.map((name,k)=>`<div class="ruleRow"><strong>${name}</strong>${['raise','company'].map((key,j)=>`<label><input type="checkbox" name="${key}${k}" aria-label="${name} · ${j?'View all tickets':'Raise tickets'}" ${policy[key][k]?'checked':''}></label>`).join('')}</div>`).join('');
  const choices=snapshot.people.map(person=>person.name+' · '+roles[person.role]);
  pop('Ticket access', `<div class="studio">
    <section><h3>${esc(data.clients[cid][0])}</h3><p>Only administrators can change ticket access.</p>
      <small>With both boxes off, people see no tickets, including past ones.</small>
      <p>Choose a person to check access or make an exception.</p></section>
    <div><div class="ruleRow headings"><span>Role</span><span>Raise tickets</span><span>View all tickets</span></div>${rows}
    <p class="muted">Raise tickets lets people open and reply to their own tickets. View all tickets lets them read company tickets and files. They cannot reply to someone else’s ticket.</p>
    ${btn('defaults','Use default settings','link')}<small>Role defaults keep individual exceptions.</small></div>
    <section class="example"><h3>Check a person</h3>${select('example',choices,Math.max(0,snapshot.people.findIndex(person=>person.id===snapshot.uid)),'Person')}
      <div id="personOverride"></div><div id="result" aria-live="polite"></div></section></div>
    ${actions('Save access')}`,'accessForm');
  previewAccess();
}
function readAccess(f) {
  const flags=key=>roles.map((_,k)=>f.elements[key+k].checked);
  return {raise:flags('raise'),company:flags('company')};
}
function previewAccess(target) {
  const f=$('#accessForm'), rules=readAccess(f);
  const person=snapshot.people[+f.elements.example.value];
  if(!person)return;
  const id=person.id;
  const defaults={raise:rules.raise[person.role],company:rules.company[person.role]};
  let flags=id in overrides ? overrides[id] : snapshot.rules.people?.[id];
  if(target?.name==='custom') flags=overrides[id]=target.checked?{...defaults}:null;
  if(['ownRaise','ownView'].includes(target?.name)) flags=overrides[id]={raise:f.elements.ownRaise.checked,company:f.elements.ownView.checked};
  const opt=(key,label,v)=>`<label class="personal"><input type="checkbox" name="${key}" ${v?'checked':''}>${label}</label>`;
  if(!target || ['example','custom'].includes(target.name)){
    $('#personOverride').innerHTML=opt('custom','Set an exception',flags)+(flags?opt('ownRaise','Raise tickets',flags.raise)+opt('ownView','View all tickets',flags.company):'');
    if(target?.name==='custom')f.elements.custom.focus();
  }
  flags ||= defaults;
  $('#result').innerHTML=`<strong>${roles[person.role]}</strong><p>${flags.raise?'Can raise tickets.':'Cannot raise tickets.'}</p><p>${flags.company?'Can see all company tickets.':flags.raise?'Can see personal tickets only.':'No ticket access.'}</p>`;
}

function publicMsgs(t) {
  return t.msgs.filter((m) => !m.note && !m.private);
}
function publicTime(t) {
  return publicMsgs(t).at(-1).at;
}
function help() {
  return `<div class="box help">${articles.filter((_,j)=>canRaise()||j!==2).map(([q, a]) => `<details><summary>${i('book-text')}${q}${i('chevron-down')}</summary><p>${a}</p></details>`).join('')}</div>`;
}
function other() {
  let ts = data.tickets;
  const report = page === 'Reports';
  const bars = (names, fn) =>
    names
      .map((n, k) => {
        const num = count((t) => fn(t, k), ts);
        return `<div class="bars"><span>${esc(n)}</span><div><b style="width:${(100 * num) / (ts.length || 1)}%"></b></div>${num}</div>`;
      })
      .join('');
  let replies = ts
    .map((t) => {
      const m = publicMsgs(t).find((m) => m.by && !m.event);
      return m ? (m.at - t.created) / minute : null;
    })
    .filter((n) => n !== null);
  const score = count((t) => t.score > 0),
    ratings = count((t) => !!t.score);
  return (
    `<div class="heading"><h1>${page}</h1>${report ? btn('export', i('download') + 'Export CSV') : page === 'Clients' ? '' : btn('new', i('plus') + 'New ticket', 'btn primary')}</div>` +
    (page === 'Clients'
      ? `<div class="directory">${data.clients.map((c, k) => btn('account:' + k, company(k) + '<span>' + count((t) => t.c === k && t.s !== 3) + ' open</span>' + i('chevron-right'), 'box portalitem')).join('')}</div>`
      : !report
        ? help()
        : `<div class="reports"><div class="box"><h2>Ticket status</h2>${bars(statuses, (t, k) => t.s === k)}</div>
 <div class="box"><h2>Where tickets come from</h2>${bars(channels, (t, k) => t.ch === k)}</div>
 <div class="box"><h2>Open tickets by owner</h2>${bars(agents, (t, k) => t.s !== 3 && t.a === k)}</div>
 <div class="box"><h2>Client experience</h2><h1>${replies.length ? Math.round(replies.reduce((a, b) => a + b, 0) / replies.length) + ' min' : '—'}</h1><p>Average time to first public reply · ${replies.length} answered</p><h1>${ratings ? Math.round((100 * score) / ratings) + '%' : '—'}</h1><p>Helpful resolutions · ${ratings} rated</p></div></div><p class="muted">All ${ts.length} tickets · Bars show each group’s share of all tickets. Times include nights and weekends.</p>`)
  );
}
const formData = (f) => Object.fromEntries(new FormData(f));
const input = (name, title, hint = '', value = '', req = true, max = 120) =>
  `<label>${title}<input name="${name}" value="${esc(value)}" placeholder="${esc(hint)}" maxlength="${max}" ${req ? 'required pattern=".*\\S.*"' : ''}></label>`;
const area = (name, title, hint = '', value = '', req = true) =>
  `<label>${title}<textarea name="${name}" placeholder="${esc(hint)}" maxlength="8000" ${req ? 'required' : ''}>${esc(value)}</textarea></label>`;
const actions = (txt, back = 'close') =>
  `<div class="actions">${btn(back, 'Cancel')}<button class="btn primary">${txt}</button></div>`;
function pop(title, content, form = '') {
  modal.innerHTML = `<div class="between cap"><h2>${esc(title)}</h2>${icon('close', 'x', 'Close')}</div><div class="inner">${form ? '<form id="' + form + '">' : ''}${content}${form ? '</form>' : ''}</div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  const start = modal.querySelector('summary, input:not([type=file]),textarea,select') || modal.querySelector('button');
  start.focus({preventScroll:true});
}
const choice = (a, n, t, desc = '') =>
  btn(
    a,
    i(n) + `<span>${esc(t)}${desc ? '<small>' + esc(desc) + '</small>' : ''}</span>` + i('chevron-right'),
    'choice',
  );
const userField = (c,u=0)=>snapshot.clients[c].people.length?select('u',snapshot.clients[c].people.map(p=>p.name),u,'Raised by'):'<p class=muted>No one here can raise tickets. Check Ticket access.</p>';
const clientSelect = (c=Math.max(0,snapshot.clients.findIndex(x=>x.people.length)),u=0) =>
  select('c',data.clients.map(x=>x[0]),c,'Company') + '<div id="requester">'+userField(c,u)+'</div>';
const fileBox = () =>
  `<label class="attach">${i('paperclip')}<span>Attach file</span><input type="file" name="file" accept=".jpg,.jpeg,.png,.pdf,.txt,.csv"></label>`;
const safety = '<small>JPG, PNG, PDF, TXT or CSV up to 500 KB.</small>';
function related(c,u) {
  const items = data.tickets.filter(t=>canAppend(t,c,u));
  if (!items.length) return '';
  return `<details class="thread"><summary>${client?'Is this about one of your open tickets?':'Is this about an open ticket?'} (${items.length})</summary>
  <label>${client?'My open tickets':'Open tickets'}<select name="existing"><option value="">Choose an open ticket</option>${items.map(t=>`<option value="${t.id}">#${t.ref} · ${esc(t.title)}</option>`).join('')}</select></label>
  <p>Choose a ticket to add a reply instead of opening a new one.</p></details>`;
}
function create(ch=1,draft={}) {
  if(!canRaise())return;
  clearShot();
  const c=client?cid:+(draft.c??filters.c??Math.max(0,snapshot.clients.findIndex(x=>x.people.length))), u=client?uid:+(draft.u??0);
  pop('New ticket', `${client?company(cid,uid):`<div class="fields">${clientSelect(c,u)}</div>${select('ch',channels,draft.ch??ch,'Source')}`}
 <div id="related">${related(c,u)}</div>
 <div id="newSubject">${input('title','What do you need help with?','Example: Overtime missing from pay run',draft.title)}
 <div id="similar"></div></div>
 ${area('body','Details','What happened? What did you expect?',draft.body)}
 <div class="fields" id="newFields">${select('topic',topics,draft.topic??5,'Topic')}${select('p',priorities,draft.p??2,'Priority')}</div>
 ${client?shotControls():''}<div>${fileBox()}${safety}</div>
 ${client?contextCard(screenContext()):''}${actions('Create ticket')}`,'create');
  duplicateHint();
  syncForm();
}
function syncForm() {
  const f=$('#create');
  const append=!!f.elements.existing?.value;
  const details=f.querySelector('.thread');
  if(details && !details.dataset.ready){
    details.dataset.ready='1';
    details.ontoggle=()=>{
      if(!details.open&&f.elements.existing?.value){
        f.elements.existing.value='';
        syncForm();
      }
    };
  }
  $('#newSubject').hidden=$('#newFields').hidden=append;
  f.elements.namedItem('title').required=!append;
  f.querySelector('.primary').textContent=append?'Add reply':'Create ticket';
  f.elements.body.placeholder=append?'What would you like to add?':'What happened? What did you expect?';
  f.elements.existing?.closest('details').querySelector('summary')?.setAttribute('aria-label',append?'Selected ticket #'+f.elements.existing.value:'Choose an open ticket');
}
function match(c,u,title) {
  const norm = s=>s.toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
  return data.tickets.find(t=>canAppend(t,c,u)&&norm(t.title)===norm(title));
}
function duplicateHint() {
  const f=$('#create');
  if(!f)return;
  const d=formData(f),dupe=match(d.c??cid,d.u??uid,d.title);
  $('#similar').innerHTML=dupe?btn('existing:'+dupe.id,'Already open · View #'+dupe.ref,'link'):'';
}
async function attachment(f, screenshot=false) {
  if (!f?.size) return [];
  if (screenshot && (f.size > 2000000 || !['image/png','image/jpeg','image/webp'].includes(f.type)))
    throw Error('Choose a PNG, JPG or WebP image up to 2 MB.');
  if (!screenshot && (f.size > 500000 || !/\.(jpg|jpeg|png|pdf|txt|csv)$/i.test(f.name)))
    throw Error('Choose a JPG, PNG, PDF, TXT or CSV under 500 KB.');
  return [
    {
      name: f.name,
      url: await new Promise((ok, bad) => {
        const reader = new FileReader();
        reader.onload = () => ok('data:application/octet-stream;base64,' + reader.result.split(',')[1]);
        reader.onerror = () => bad(Error('Could not read the file.'));
        reader.readAsDataURL(f);
      }),
    },
  ];
}
let batch = [];
function sheet() {
  pop(
    'Import from Excel',
    clientSelect() +
      area('sheet', 'Paste rows from Excel', 'Subject → Details → Priority') +
      '<small>Copy up to 100 rows for one client. Use columns in this order — Subject, Details, Priority. Only the first column is required. Use tabs between columns.</small>' +

      actions('Review tickets', 'import'),
    'sheet',
  );
}
function parseSheet(raw) {
  let rows = [[]],
    cell = '',
    quoted = false;
  for (let k = 0; k < raw.length; k++) {
    const ch = raw[k];
    if (ch === '"' && (!cell || quoted)) {
      if (quoted && raw[k + 1] === '"') {
        cell += '"';
        k++;
      } else quoted = !quoted;
    } else if (!quoted && (ch === '\n' || ch === '\t')) {
      rows.at(-1).push(cell.trim());
      cell = '';
      if (ch === '\n') rows.push([]);
    } else cell += ch;
  }
  if (quoted) throw Error('Check the quotation marks in the pasted rows.');
  rows.at(-1).push(cell.trim());
  return rows.filter((r) => r.some(Boolean));
}
function review(d) {
  const rows = parseSheet(d.sheet);
  if (/^(subject|title|ticket)$/i.test(rows[0]?.[0])) rows.shift();
  if (!rows.length || rows.length > 100) throw Error('Paste between 1 and 100 ticket rows.');
  const seen = new Set();
  batch = rows.map(([title, body, p, ...extra], j) => {
    if (!title || extra.some(Boolean) || title.length > 120)
      throw Error(
        'Check row ' + (j + 1) + '. Use a subject of up to 120 characters and at most three columns.',
      );
    const level = p ? priorities.findIndex((n) => n.toLowerCase() === p.toLowerCase()) : 2;
    if (level < 0) throw Error('Row ' + (j + 1) + ' needs Urgent, High, Normal or Low.');
    const dupe = match(d.c, d.u, title) || seen.has(title.toLowerCase());
    seen.add(title.toLowerCase());
    return { c: d.c, u: d.u, ch: 3, title, body: body || title, p: level, topic: 5, dupe };
  });
  pop(
    'Review import',
    company(+d.c,+d.u) +
      '<small>Untick any rows you want to skip. Possible duplicates start unticked.</small>' +
      batch
        .map(
          (r, k) =>
            `<label class="choice"><input type="checkbox" name="r${k}" ${r.dupe ? '' : 'checked'}><span>${esc(r.title)}<small>${esc(r.body)}${r.dupe ? ' · Possible duplicate' : ''}</small></span>${priority(r.p)}</label>`,
        )
        .join('') +
      actions('Create selected tickets'),
    'review',
  );
}
let pendingMove = [],
  pendingAgent = -1;
function move(ts, s, a = -1) {
  if (s === 3 || s === 2) {
    if (panel.open && $('#reply input').files.length && !note) {
      toast('Send the attachment as a reply before changing status.');
      return;
    }
    pendingMove = ts;
    pendingAgent = a;
    const done = s === 3;
    pop(
      done ? 'Resolve ticket' + (ts.length > 1 ? 's' : '') : 'Ask the client',
      area(
        'text',
        done ? 'What fixed the issue?' : 'What do you need from the client?',
        done ? 'Explain what changed and how to check the result.' : 'Which dates did you select?',
        ts.length === 1 && !note ? $('#reply textarea')?.value : '',
      ) +
        `<small>This message will appear on ${ts.length === 1 ? 'the client’s ticket' : ts.length + ' tickets. Leave out personal details'}.</small>` +
        actions(done ? 'Send and resolve' : 'Send and wait'),
      'move' + s,
    );
    return;
  }
  saveMove(ts,s,a).catch(failure);
}
async function saveMove(ts,s,a,body){
  const fields={};
  if(a>=0) fields.a=a;
  if(s>=0) fields.s=s;
  if(body) fields.body=body;
  await update(ts,'change',fields);
  finish(s===3?'Resolution shared':s===2?'Waiting on client':'Tickets updated');
}

function timeline(t) {
  return (client ? publicMsgs(t) : t.msgs)
    .map((m) =>
      m.event
        ? `<div class="event">${i('circle-dot', 'small')}${esc(m.state != null ? 'Status changed to ' + label(m.state) : m.text)} · ${date(m.at)}</div>`
        : `<article class="${m.note ? 'note' : ''}">${m.by ? avatar(m.by) : logo(t.c)}<div><strong>${esc(m.by ? m.author || 'Support' : requester(t))}</strong> ${m.note ? '<b>Private note</b>' : ''}<small>${date(m.at)}${m.source != null ? ' · ' + channels[m.source] : ''}</small><p>${esc(m.text)}</p>${m.context?contextCard(m.context):''}${(m.files || []).map(fileLink).join('')}</div></article>`,
    )
    .join('');
}
function detail(id, keep = false) {
  const t = ticket(id);
  if (!t || !canRead(t)) return;
  const readOnly = !canReply(t);
  current = t.id;
  note = false;
  const done = t.s === 3,
    waiting = t.s === 2;
  panel.innerHTML = `<div class="cap between"><div class="row">${icon('dismiss', 'arrow-left', 'Back to tickets')}<strong>#${t.ref}</strong>${channel(t.ch)}</div><div class="row">${client ? '' : icon('star:' + id, 'star', t.star ? 'Remove star' : 'Star ticket', t.star ? 'icon gold' : 'icon')}${icon('dismiss', 'x', 'Close ticket')}</div></div>
 <div class="scroll"><h2>${esc(t.title)}</h2>
 <div class="between meta">${company(t.c,t.u)}${client ? clientStatus(t) : status(t.s)}</div>
 ${
   readOnly ? `<p class="hint">${i('lock-keyhole')} Read only. ${esc(requester(t))} opened this ticket.</p>` : client
     ? `<div class="progress">${['Received', waiting ? 'Reply needed' : 'In progress', 'Resolved'].map((n, j) => `<span class="${(done ? 2 : t.s ? 1 : 0) >= j ? 'passed' : ''}">${n}</span>`).join('')}</div>
 <p class="hint">${done ? 'If you still need help, reply below to reopen this ticket.' : waiting ? 'Please reply below so we can continue.' : t.owner ? esc(t.owner) + ' is looking after your ticket.' : 'Your ticket is with the support team.'}</p>`
     : `<div class="fields three">${select('s', statuses, t.s, 'Status')}${select('a', agents, t.a, 'Assignee')}${select('p', priorities, t.p, 'Priority')}</div>
 <div class="deadline ${late(t) ? 'red' : ''}">${i('clock-3')}${done ? 'Resolved' : waiting ? 'Waiting for a reply' : (late(t) ? 'Update overdue' : 'Next update due') + ' · ' + date(t.due)} · ${topics[t.topic]}</div>`
 }
 ${t.context?contextCard(t.context):''}
 <h3>Conversation</h3>${timeline(t)}
 ${client && !readOnly && done ? `<div class="hint">${t.score ? 'Thanks for your feedback.' : 'Was this helpful? ' + btn('rate:1', i('thumbs-up') + 'Yes', 'btn compact') + ' ' + btn('rate:-1', i('thumbs-down') + 'No', 'btn compact')}</div>` : ''}</div>
 <div class="compose"><form id="reply"><div class="between">${client ? '<strong>' + (done ? 'Reopen this ticket' : 'Your reply') + '</strong>' : `<div class="tabs">${btn('public', i('reply') + 'Reply', 'active')}${btn('private', i('lock-keyhole') + 'Private note', '')}</div>${icon('saved', 'zap', 'Saved replies')}`}</div>
 <textarea name="text" aria-label="Reply" maxlength="8000" placeholder="${client ? 'Write to support…' : 'Write to ' + esc(requester(t)) + '…'}" required></textarea>
 <div class="between">${fileBox()}<div class="row">${client || done ? '' : btn('resolve', 'Resolve', 'btn compact')}<button class="btn primary compact">${i('send')}${client && done ? 'Reopen' : 'Send reply'}</button></div></div></form></div>`;
  if (readOnly) panel.querySelector('.compose').remove();
  if (!panel.open) panel.showModal();
  if (keep) panel.querySelector('.scroll').scrollTop = 1e7;
}
const replies = [
  'Thanks for reporting this. I’m checking it now and will update you here.',
  'Could you share the dates affected and the exact error message? Please hide any personal details.',
  'I’ve made the change. Please refresh the page and let me know if that fixed it.',
];
function exportCSV() {
  const quote = (v) =>
    '"' +
    String(v)
      .replace(/^[\s]*[=+@\-\t\r]/, (s) => "'" + s)
      .replaceAll('"', '""') +
    '"';
  const rows = [
    ['ID', 'Subject', 'Client', 'Contact', 'Source', 'Status', 'Priority', 'Assignee', 'Updated'],
    ...data.tickets.map((t) => [
      t.ref,
      t.title,
      data.clients[t.c][0], requester(t),
      channels[t.ch],
      statuses[t.s],
      priorities[t.p],
      agents[t.a],
      new Date(t.updated).toISOString(),
    ]),
  ];
  const a = document.createElement('a');
  a.href = URL.createObjectURL(
    new Blob(['\ufeff' + rows.map((row) => row.map(quote).join(',')).join('\r\n')], {
      type: 'text/csv;charset=utf-8',
    }),
  );
  a.download = 'tickets.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
async function act(action) {
  const [a, arg] = action.split(':'),
    n = +arg,
    t = ticket(current);
  document.body.classList.remove('mobile-open');
  switch (a) {
    case 'answers':
      pop('Quick answers',help());
      break;
    case 'portal':
      if(hasDesk()) navigate();
      break;
    case 'report':
      reportProblem();
      break;
    case 'takeShot': awaitCapture(false); break;
    case 'nativeShot': awaitCapture(true); break;
    case 'editShot': editScreenshot(); break;
    case 'closeEditor': editor.close(); break;
    case 'mask': case 'crop': setTool(a); break;
    case 'undoShot': edits.pop(); paintEdits(); break;
    case 'saveShot': saveEdits(); break;
    case 'removeShot':
      clearShot();
      break;
    case 'back': location.assign(client?'/my':'/odoo');break;
    case 'reviewTicket':
      if(embedded){parent.location.assign('/my/helpdesk?cid='+meta.dataset.company+'&ticket='+ticket(n).ref);return;}
      modal.close();
      detail(n);
      break;
    case 'resume':
      modal.close();
      break;
    case 'nav':
      navigate(arg);
      break;
    case 'view':
      navigate('Tickets', arg);
      break;
    case 'channel':
      navigate('Tickets', channels[n]);
      break;
    case 'scope':
      if(!canBrowse())return;
      companyView = canBrowse() && !companyView;
      query='';tab=0;render();
      break;
    case 'access':
      accessSettings();
      break;
    case 'defaults':
      accessSettings(defaultAccess());
      break;
    case 'account':
      reset();
      page = 'Tickets';
      filters.c = n;
      draw();
      break;
    case 'clear':
      navigate();
      break;
    case 'mode':
      mode = n ? 'board' : 'list';
      chosen.clear();
      render();
      break;
    case 'metric':
      if (filters.s === n) delete filters.s;
      else filters.s = n;
      tab = pg = 0;
      chosen.clear();
      render();
      break;
    case 'tab':
      tab = n;
      pg = 0;
      chosen.clear();
      render();
      break;
    case 'page':
    case 'next':
    case 'prev':
      pg = a === 'page' ? n : pg + (a === 'next' ? 1 : -1);
      render();
      $('.box').scrollIntoView({ block: 'start' });
      break;
    case 'sort':
      pop(
        'Sort tickets',
        sorts.map((s, k) => choice('order:' + k, k === order ? 'check' : 'arrow-down-up', s)).join(''),
      );
      break;
    case 'order':
      order = n;
      pg = 0;
      render();
      modal.close();
      break;
    case 'filter':
      pop(
        'Filter tickets',
        Object.entries({
          c: ['Client', data.clients.map(c => c[0])],
          a: ['Assignee', agents],
          s: ['Status', statuses],
          p: ['Priority', priorities],
          ch: ['Source', channels],
        })
          .map(([k, [title, list]]) => select(k, list, filters[k], title, 'All'))
          .join('') + actions('Apply filters'),
        'filter',
      );
      break;
    case 'updates':
      pop(
        'Recent updates',
        ordered([...data.tickets])
          .slice(0, 8)
          .map((x) =>
            choice(
              'ticket:' + x.id,
              needs(x) ? 'message-circle' : 'clock-3',
              x.title,
              (needs(x) ? 'Needs reply' : 'Updated') + ' · #' + x.ref + ' · ' + age(x.updated),
            ),
          )
          .join(''),
      );
      break;
    case 'deselect':
      chosen.clear();
      render();
      break;
    case 'bulk':
      pop(
        'Update ' + chosen.size + ' tickets',
        select('a', agents, null, 'Assignee', 'No change') +
          select('s', statuses, null, 'Status', 'No change') +
          actions('Continue'),
        'bulk',
      );
      break;
    case 'more': {
      let x = ticket(n);
      pop(
        'Ticket #' + x.ref,
        choice('ticket:' + n, 'ticket', 'Open ticket') +
          choice('star:' + n, 'star', x.star ? 'Remove star' : 'Star ticket') +
          choice('take:' + n, 'user-round-check', 'Assign to me'),
      );
      break;
    }
    case 'take':
      await update([ticket(n)],'change',{a:1});
      finish('Assigned to you');
      break;
    case 'star':
      await update([ticket(n)],'star');
      finish(ticket(n).star?'Starred':'Star removed');
      break;
    case 'rate':
      await update([t],'rate',{score:n});
      finish('Feedback saved');
      break;

    case 'ticket':
    case 'existing':
      if(embedded){parent.open('/my/helpdesk?cid='+meta.dataset.company+'&ticket='+ticket(n).ref,'_blank','noopener');return;}
      modal.close();
      detail(n);
      break;
    case 'new':
      create(channels.includes(view) ? channels.indexOf(view) : 1);
      break;
    case 'import':
      pop(
        'Import tickets',
        choice('whatsapp', 'message-circle', 'WhatsApp', 'Paste a message and review the ticket') +
          choice('excel', 'file-spreadsheet', 'Excel', 'Paste rows and check for duplicates') +
          choice('email', 'mail', 'Email', 'Copy an email into a ticket') +
          '<p class="muted">Manual import only. No accounts are connected.</p>',
      );
      break;
    case 'email':
      create(2);
      break;
    case 'whatsapp':
      pop(
        'From WhatsApp',
        clientSelect() +
          area('paste', 'Paste a message', 'Paste one conversation about one issue') +

          actions('Review ticket', 'import'),
        'paste',
      );
      break;
    case 'excel':
      sheet();
      break;
    case 'close':
      modal.close();
      break;
    case 'dismiss':
      panel.close();
      break;
    case 'resolve':
      move([t], 3);
      break;
    case 'public':
    case 'private': {
      if (note === (a === 'private')) break;
      const field = $('#reply textarea');
      field.dataset[note ? 'internal' : 'public'] = field.value;
      note = a === 'private';
      field.value = field.dataset[note ? 'internal' : 'public'] || '';
      document.querySelector('.compose').classList.toggle('private', note);
      $$('#reply .tabs button').forEach((b, k) => b.classList.toggle('active', !!k === note));
      field.placeholder = note ? 'Only your team can see this note…' : 'Write to the client…';
      $('#reply .primary').innerHTML = note ? 'Save note' : i('send') + 'Send reply';
      for (const b of $$('#reply [data-act=resolve],#reply [data-act=saved]')) b.hidden = note;
      $('#reply input').value = '';
      $('#reply .attach span').textContent = 'Attach file';
      field.focus();
      break;
    }
    case 'saved':
      pop('Saved replies', replies.map((s, k) => choice('insert:' + k, 'message-square', s)).join(''));
      break;
    case 'insert':
      modal.close();
      $('#reply textarea').value += replies[n];
      $('#reply textarea').focus();
      break;
  }
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act]'),
    row = e.target.closest('[data-ticket]');
  if (b) {
    if (b.dataset.act === 'menu') {
      document.body.classList.toggle(matchMedia('(max-width:960px)').matches ? 'mobile-open' : 'collapsed');
      return;
    }
    act(b.dataset.act).catch(failure);
  } else if (row && !e.target.closest('input,button')) detail(row.dataset.ticket);
  else if (e.target.matches('dialog')) {
    const r = e.target.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
      e.target.close();
  }
});
document.addEventListener('input', (e) => {
  if (e.target.id === 'portalSearch') {
    query = e.target.value;
    const cursor = e.target.selectionStart;
    render();
    $('#portalSearch').focus();
    $('#portalSearch').setSelectionRange(cursor, cursor);
  }
  if (e.target.id === 'search') {
    if (page !== 'Tickets' || view) {
      reset();
      page = 'Tickets';
      $('aside').outerHTML = sidebar().split('</aside>')[0] + '</aside>';
    }
    query = e.target.value;
    chosen.clear();
    pg = 0;
    render();
  }
  if (e.target.closest('#create') && e.target.name==='title') duplicateHint();
});
document.addEventListener('change', async (e) => {

  if(e.target.closest('#accessForm')) previewAccess(e.target);
  if(e.target.name==='c' && $('#requester')) $('#requester').innerHTML=userField(+e.target.value);
  if(e.target.closest('#create')){
    const f=$('#create');
    if(['c','u'].includes(e.target.name)){
      $('#related').innerHTML=related(f.elements.c.value,f.elements.u?.value);
      duplicateHint();
    }
    syncForm();
  }
  const b = e.target;
  if (b.type === 'checkbox' && b.closest('main')) {
    for (const box of b.id === 'all' ? $$('.ticket input') : [b]) {
      if (b.checked) chosen.add(+box.value);
      else chosen.delete(+box.value);
    }
    render();
  }
  if (b.id === 'screenshot') {
    selectShot(b.files[0]);
    return;
  }
  if (b.type === 'file')
    b.closest('label').querySelector('span').textContent = b.files[0]?.name || 'Attach file';
  if (b.matches('#panel select')) {
    const t = ticket(current),
      v = +b.value,
      k = b.name;
    b.value = t[k];
    if (k === 's' && (v === 2 || v === 3)) move([t], v);
    else {
      try{
        await update([t],'change',{[k]:v});
        const old=$('#reply'), scroll=$('.scroll').scrollTop, internal=note;
        draw();
        detail(current);
        $('#reply').replaceWith(old);
        note=internal;
        $('.compose').classList.toggle('private',note);
        $('.scroll').scrollTop=scroll;
        panel.querySelector('[name='+k+']').focus({preventScroll:true});
        toast('Ticket updated');
      } catch(error){failure(error)}
    }
  }
});

document.addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target,
    d = formData(f),
    submit = f.querySelector('.primary');
  if (submit?.disabled) return;
  const err = f.querySelector('.error');
  if (err) err.remove();
  try {
    if (f.querySelector('textarea[required]') && !f.querySelector('textarea').value.trim())
      throw Error('Please enter a message.');
    if(capturing || editor.open) return;
    if (submit) submit.disabled = true;
    switch (f.id) {
      case 'screenReport':
        await sendReport(f,d);
        break;
      case 'accessForm':
        await commit('policy',{rules:readAccess(f),changes:overrides,revision:snapshot.revision});
        companyView=canBrowse();
        finish('Ticket access saved for '+data.clients[cid][0]);
        break;
      case 'create': {
        const preview = shot;
        const files = [...await attachment(d.file), ...await shotFiles(preview)];
        if(!modal.open || !f.isConnected || preview!==shot) return;
        const t = await submitTickets(f,[{...d,files,context:client?screenContext():undefined}],d.existing);
        if(embedded){
          pop(d.existing?'Reply added':'Ticket created',`<div class="receipt">${i('circle-check')}<h3>Ticket #${t.ref}</h3><p>${esc(t.title)}</p><div class="actions">${btn('resume','Back to screen')}${btn('reviewTicket:'+t.id,'View ticket','btn primary')}</div></div>`);
        }else{
          modal.close();
          navigate();
          detail(t.id,true);
          toast(d.existing?'Reply added':'Ticket created');
        }
        break;
      }

      case 'filter':
        filters = Object.fromEntries(
          Object.entries(d)
            .filter(([k, v]) => v !== '')
            .map(([k, v]) => [k, +v]),
        );
        chosen.clear();
        pg = 0;
        modal.close();
        render();
        break;
      case 'bulk':
        if (!d.a && !d.s) throw Error('Choose a change first.');
        move([...chosen].map(ticket), d.s === '' ? -1 : +d.s, d.a === '' ? -1 : +d.a);
        break;
      case 'move2':
      case 'move3':
        await saveMove(pendingMove,+f.id.at(-1),pendingAgent,d.text.trim());
        break;
      case 'reply':
        await update([ticket(current)],'reply',{body:d.text.trim(),files:await attachment(d.file),note:!client&&note});
        finish(note?'Private note saved':'Reply saved');
        break;

      case 'paste': {
        const body = d.paste.trim(),
          title = body
            .replace(/^\[.*?\]\s*/, '')
            .replace(/^[^:\n]{1,30}:\s*/, '')
            .split(/[.!?\n]/)[0]
            .slice(0, 120);
        create(0, { title, body, c: d.c, u: d.u });
        break;
      }
      case 'sheet':
        review(d);
        break;
      case 'review': {
        const rows = batch.filter((r, k) => d['r' + k]);
        if (!rows.length) throw Error('Select at least one row.');
        await submitTickets(f,rows);
        modal.close();
        navigate();
        toast(rows.length+' tickets created');
        break;
      }
    }

  } catch (ex) {
    const el = document.createElement('div');
    el.className = 'error';
    el.setAttribute('role', 'alert');
    el.textContent = ex.message;
    if(f.id==='screenReport') f.querySelector('.reportBody').append(el);
    else f.append(el);
    el.scrollIntoView({ block: 'nearest' });
  } finally {
    if (submit) submit.disabled = false;
  }
});
document.addEventListener('keydown', (e) => {
  if (modal.open || panel.open || e.target.matches('input,select,textarea')) return;
  if (!client && (e.key === '/' || ((e.metaKey || e.ctrlKey) && e.key === 'k'))) {
    e.preventDefault();
    $('#search').focus();
  }
  if (!e.metaKey && !e.ctrlKey && e.key === 'n') {
    e.preventDefault();
    if(!canRaise())return;
    create();
  }
});
let dragging;
document.addEventListener('dragstart', (e) => {
  const b = e.target.closest('.tile');
  if (b) {
    dragging = ticket(b.dataset.ticket);
    e.dataTransfer.setData('text/plain', dragging.id);
  }
});
document.addEventListener('dragover', (e) => {
  const b = e.target.closest('.lane');
  if (b && dragging) {
    e.preventDefault();
    b.classList.add('over');
  }
});
document.addEventListener('dragleave', (e) => e.target.closest('.lane')?.classList.remove('over'));
document.addEventListener('drop', (e) => {
  const b = e.target.closest('.lane');
  if (b && dragging) {
    e.preventDefault();
    if (dragging.s !== +b.dataset.lane) move([dragging], +b.dataset.lane);
  }
});
document.addEventListener('dragend', () => {
  dragging = null;
  $$('.over').forEach((el) => el.classList.remove('over'));
});
function leaveFrame(){
  parent.postMessage('pb-desk-close', location.origin);
}
async function start(){
  if(embedded){
    document.documentElement.classList.add('embedded');
    modal.addEventListener('close',()=>{if(!modal.open)leaveFrame()});
  }
  try{
    load(await request('snapshot'));
    companyView=canBrowse();
    if(embedded) app.replaceChildren();
    else draw();
    if(viewMode==='new')create();
    else if(viewMode==='report')reportProblem();
    else if(viewMode==='access')accessSettings();
    else if(params.get('ticket'))detail(+params.get('ticket'));
  }catch(error){
    pop('Could not open Helpdesk',`<p>${esc(error.message)}</p><div class="actions">${btn('back','My Payobook')}</div>`);
  }
}
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()});
setInterval(async()=>{
  const idle=()=>!embedded && !busy && !panel.open && !modal.open && !dragging &&
    !chosen.size && !document.hidden && document.activeElement===document.body;
  if(snapshot && idle()){
    const previous=snapshot;
    try {
      const result=await request('snapshot');
      if(previous!==snapshot||!idle())return;
      const offset=$('nav')?.scrollTop;
      load(result);
      if(!canBrowse())companyView=false;
      draw();
      if($('nav')) $('nav').scrollTop=offset||0;
    }catch(error){failure(error)}
  }
},60000);
start();
