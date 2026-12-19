const fs=require('fs'),assert=require('assert/strict');
const {JSDOM}=require(process.env.STUDIO_NODE_MODULES+'/jsdom');
const w=new JSDOM('<html><body><div id="app"></div></body></html>',{runScripts:'outside-only',pretendToBeVisual:true}).window;
const read=p=>fs.readFileSync(p,'utf8');w.eval(read('web/static/lib/owl/owl.js'));const o=w.owl;
class Dummy extends o.Component{};Dummy.template=o.xml`<div/>`;Dummy.props=['*'];
let data={company_id:1,company:'Test company',source:'shared',revision:'r1',can_edit:true,active_company_rules:0,values:{name:'Limits',daily_cap:4,weekly_cap:0,biweekly_cap:0,monthly_cap:40,annual_cap:200,annual_cap_special:300}};
let reject=false;const calls=[];
const orm={call:async(model,method,args)=>{calls.push([method,args]);if(method==='ceiling_settings')return structuredClone(data);if(reject)throw {data:{message:'Limits changed: refresh.'}};data={...data,source:'company',revision:'r2',values:args[2]};return structuredClone(data);}};
let guard;
const source=read('pb_workforce_workspace/static/src/ceilings.js').replace(/import\s*\{[^}]+\}\s*from\s*['"][^'"]+['"];?/g,'').replace('export class','class');
const drawerSource=read('pb_wf_kit/static/src/js/wf_drawer.js').replace(/import\s*\{[^}]+\}\s*from\s*['"][^'"]+['"];?/g,'').replace('export class','class');
const drawer=w.Function('Component','useExternalListener','ic',drawerSource+';return WfDrawer;')(o.Component,o.useExternalListener,()=>o.markup(''));
const registry={category:()=>({add:()=>{}})};
const built=w.Function('Component','onWillStart','onWillUnmount','useRef','useEffect','useState','useExternalListener','_t','registry','patch','useService','useSetupAction','ConfirmationDialog','formatFloat','WfDrawer','HubBackChip','hubBack','openHub','ic','WorkspaceSettings','PbSettingsHub','WorkforcePanel',source+';return OvertimeCeilings;')(
 o.Component,o.onWillStart,o.onWillUnmount,o.useRef,o.useEffect,o.useState,o.useExternalListener,(s,...args)=>s.replace('%s',args[0]||''),registry,()=>{},
 key=>({orm,notification:{add:()=>{}},dialog:{add:(_,p)=>p.confirm()}})[key],p=>guard=p.beforeLeave,Dummy,n=>String(n),drawer,Dummy,()=>null,()=>{},()=>o.markup(''),Dummy,Dummy,Dummy);
const tick=()=>new Promise(r=>w.setTimeout(r,35));
(async()=>{
 const templates=read('pb_workforce_workspace/static/src/ceilings.xml');
 const app=new o.App(built,{templates});app.addTemplates(read('pb_wf_kit/static/src/xml/wf_kit.xml'));await app.mount(w.document.getElementById('app'));
 const button=s=>[...w.document.querySelectorAll('button')].find(b=>b.textContent.trim()===s);
 assert.equal(w.document.querySelectorAll('.pbwceil-card').length,6);assert(w.document.body.textContent.includes('Using default limits'));
 button('Edit limits').click();await tick();assert(w.document.querySelector('[role="dialog"]'));
 const change=(el,v)=>{el.value=v;el.dispatchEvent(new w.Event('input',{bubbles:true}));};
 change(w.document.querySelector('input[type=number]'),'-1');w.document.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await tick();
 assert.equal(calls.filter(c=>c[0]==='save_ceiling_settings').length,0);assert(w.document.querySelector('[role=alert]'));
 change(w.document.querySelector('input[type=number]'),'5');reject=true;w.document.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await tick();
 assert(w.document.body.textContent.includes('Limits changed: refresh.'));assert(w.document.querySelector('[role=dialog]'));
 reject=false;w.document.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));await tick();
 assert(!w.document.querySelector('[role=dialog]'));assert.equal(data.values.daily_cap,5);assert.equal(calls.at(-1)[1][0],1);
 button('Edit limits').click();await tick();change(w.document.querySelector('input[type=number]'),'6');button('Cancel').click();await tick();assert(!w.document.querySelector('[role=dialog]'));assert.equal(data.values.daily_cap,5);
 assert(await guard());app.destroy();w.close();console.log('PASS ceilings UI: real drawer, all six periods, validation, failed save, successful save, cancel and leave guard');
})().catch(e=>{console.error(e);process.exitCode=1;w.close();});
