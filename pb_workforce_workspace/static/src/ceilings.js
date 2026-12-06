/** @odoo-module **/
import { Component, onWillStart, onWillUnmount, useState, useExternalListener, useRef, useEffect } from '@odoo/owl';
import { _t } from "@web/core/l10n/translation";
import { registry } from '@web/core/registry';
import { patch } from '@web/core/utils/patch';
import { useService } from '@web/core/utils/hooks';
import { useSetupAction } from '@web/search/action_hook';
import { ConfirmationDialog } from '@web/core/confirmation_dialog/confirmation_dialog';
import { formatFloat } from '@web/core/utils/numbers';
import { WfDrawer } from '@pb_wf_kit/js/wf_drawer';
import { HubBackChip, hubBack, openHub } from '@pb_hub/js/hub_nav';
import { ic } from '@pb_import_kit/js/import_icons';
import { WorkspaceSettings } from '@pb_settings/js/workspace_settings';
import { menuSettingsLabel } from '@pb_settings/js/settings_studio';
import { PbSettingsHub } from '@pb_settings/js/settings_hub';
import { WorkforcePanel } from './workspace';

const MODEL='pb.workforce.workspace';
const TAG='pb_overtime_ceilings';
const OLD_ACTION='pb_hr_workforce.action_pb_ot_ceiling';

export class OvertimeCeilings extends Component {
    static template='pb_workforce_workspace.Ceilings';
    static components={WfDrawer,HubBackChip};
    static props=['*'];
    setup(){
        this.orm=useService('orm');this.dialog=useService('dialog');this.notify=useService('notification');
        this.state=useState({loading:true,error:'',data:null,edit:null,saving:false,editError:'',dirty:false});
        this.back=hubBack(this.props)||{xmlid:'pb_mission.action_pb_workforce',label:menuSettingsLabel(_t('Workforce')),lensKey:'pb_shell_lens',lens:'workspace_settings'};
        this.editorRef=useRef('editor');
        useEffect(()=>{if(this.state.edit)this.editorRef.el?.querySelector('input')?.focus();},()=>[!!this.state.edit]);
        this.leaveGuard=()=>this.guard();
        if(this.env.pbWorkforce)this.env.pbWorkforce.guard=this.leaveGuard;
        onWillUnmount(()=>{if(this.env.pbWorkforce?.guard===this.leaveGuard)this.env.pbWorkforce.guard=null;});
        useSetupAction({beforeLeave:this.leaveGuard});
        useExternalListener(window,'beforeunload',ev=>{if(this.state.dirty){ev.preventDefault();ev.returnValue='';}});
        onWillStart(()=>this.load());
    }
    ic(n,s=18){return ic(n,s);}
    get periods(){return [
        {key:'daily_cap',label:_t('Daily'),help:_t('Each working date'),icon:'sun'},
        {key:'weekly_cap',label:_t('Weekly'),help:_t('Monday to Sunday'),icon:'calendar'},
        {key:'biweekly_cap',label:_t('Fortnightly'),help:_t('ISO week pairs: 1–2, 3–4 and so on'),icon:'calendar'},
        {key:'monthly_cap',label:_t('Monthly'),help:_t('Each calendar month'),icon:'calendar'},
        {key:'annual_cap',label:_t('Annual'),help:_t('Each calendar year'),icon:'calendar'},
        {key:'annual_cap_special',label:_t('Annual · special sector'),help:_t('Replaces the annual limit for flagged employees'),icon:'users'},
    ];}
    hours(value){return formatFloat(Number(value)||0,{digits:[false,2],trailingZeros:false});}
    get sourceLabel(){return this.state.data.source==='company'?_t('Company limits'):_t('Using default limits');}
    get scopeText(){return this.state.data.source==='company'
        ?_t('These limits apply to %s.',this.state.data.company)
        :_t('These are the defaults currently used by %s. Saving creates limits for this company only.',this.state.data.company);}
    async load(){
        this.state.loading=true;this.state.error='';
        try{this.state.data=await this.orm.call(MODEL,'ceiling_settings',[]);}
        catch(e){this.state.error=e.data?.message||e.message;}
        finally{this.state.loading=false;}
    }
    edit(){this.state.edit={...this.state.data.values};this.state.editError='';this.state.dirty=false;}
    input(key,ev){this.state.edit[key]=key==='name'?ev.target.value:ev.target.value===''?'':Number(ev.target.value);this.state.dirty=true;}
    async guard(){
        if(this.state.saving)return false;
        if(!this.state.dirty)return true;
        return new Promise(resolve=>this.dialog.add(ConfirmationDialog,{
            body:_t('Your overtime limits have not been saved. Discard these changes?'),
            confirmLabel:_t('Discard changes'),confirm:()=>{this.state.dirty=false;resolve(true);},cancel:()=>resolve(false),
        },{onClose:()=>resolve(false)}));
    }
    async close(){if(await this.guard()){this.state.edit=null;this.state.dirty=false;}}
    async save(){
        if(this.state.saving)return;
        if(!this.state.edit.name.trim() || this.periods.some(p=>typeof this.state.edit[p.key]!=='number'||!Number.isFinite(this.state.edit[p.key])||this.state.edit[p.key]<0)){
            this.state.editError=_t('Enter a name and a number of hours for every limit. Use zero for no limit.');return;
        }
        this.state.saving=true;this.state.editError='';
        try{
            this.state.data=await this.orm.call(MODEL,'save_ceiling_settings',[this.state.data.company_id,this.state.data.revision,{...this.state.edit}]);
            this.state.edit=null;this.state.dirty=false;
            this.notify.add(_t('Overtime limits saved for %s.',this.state.data.company),{type:'success'});
        }catch(e){this.state.editError=e.data?.message||e.message;}
        finally{this.state.saving=false;}
    }
}
registry.category('actions').add(TAG,OvertimeCeilings);
registry.category('pb_mission_lens').add('ceilings',{
    key:'ceilings',get label(){return _t('Overtime ceilings');},icon:'sliders',Component:OvertimeCeilings,
    groups:['hr_attendance.group_hr_attendance_officer'],features:{department:false,week:false,person:false,day:false,search:false},
},{force:true});
patch(WorkspaceSettings.prototype,{
    open(card){if(card.xmlid===OLD_ACTION)return openHub(this.action,{tag:TAG,back:this.props.back,clearBreadcrumbs:false});return super.open(...arguments);},
});
patch(PbSettingsHub.prototype,{
    openCard(card){if(card.xmlid===OLD_ACTION)return super.openCard({...card,xmlid:undefined,tag:TAG});return super.openCard(...arguments);},
});
patch(WorkforcePanel.prototype,{
    async go(key){if(key==='ceilings'){if(await this.guard())return openHub(this.action,{tag:TAG,back:{xmlid:'pb_mission.action_pb_workforce',label:_t('Workforce'),lensKey:'pb_shell_lens',lens:'overview'}});return;}return super.go(...arguments);},
});
