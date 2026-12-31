import { computed, ref } from 'vue'

export type Group = 'A'|'B'|'C'|'D'
export interface Source {file:string;line:number;lines:string[]}
export interface Observation { callId:string; tool:string; status:string; summary:string; evidence:string[]; source?:Source }
export interface Call { callId?:string; name:string; status:string; args:Record<string,string>; code?:string }
export interface Trace {seq:number;node:string;event:string;step:number;budgetCalls:number;attempt?:string;tool?:string;code?:string;callId?:string}
export interface State {
  case:string; mode:string; requestedMode:string; engine:string; runId:string
  budgetCalls:number; status:string; stopReason:string|null; supplemental?:boolean
  diagnosisType:string|null; diagnosisReason:string|null; toolCalls:Call[]; plan?:string[]
  observations:Observation[]; trace:Trace[]; evidenceIds:string[]; replans:number; handoffs:number
}
export interface Run {state:State; group:Group;budget:number;created:string;elapsedMs:number}
interface Workspace {cases:{id:string;title:string}[]; groups:Record<Group,[string,string]>; history:Run[]}
export const modes:Record<Group,string> = {A:'原生 Python · Workflow',B:'LangGraph · Workflow',C:'LangGraph · Agent',D:'LangGraph · Auto'}
export const labels:Record<string,string> = {
  capture_network:'采集请求',find_trace:'关联日志',read_version:'核对版本',locate_code:'定位代码',
  read_logs:'补采日志',read_contract:'读取契约',read_ticket:'读取工单'
}
const stops:Record<string,string> = {
  NEEDS_HUMAN:'未找到对应的请求日志，需要补采后再判断故障类型。',
  MODEL_TIMEOUT:'模型回放触发超时。已保留采集到的请求，未提交诊断结论。',
  REPLAN_BUDGET_EXHAUSTED:'调用预算或重规划次数已用尽。可调高预算后重新诊断。',
  EVIDENCE_GAP:'当前阶段缺少关键证据，已暂停推进。',
}
export function diagnosis(s:State) {
  if (s.stopReason) return {title:s.stopReason==='NEEDS_HUMAN'?'等待补采':'诊断暂停',reason:stops[s.stopReason]||s.stopReason}
  if(s.diagnosisType==='CODE_SUSPECTED') return {title:'代码嫌疑',reason:s.diagnosisReason||'需要复核代码位置'}
  return {title:s.diagnosisType==='DATA_SUSPECTED'?'数据嫌疑':'待核实', reason:s.diagnosisReason||'证据不足'}
}
async function request<T>(path:string, body?:object):Promise<T> {
  const res=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  if(!res.headers.get('content-type')?.includes('application/json')) throw Error('请检查本地 API 服务是否启动')
  const value=await res.json()
  if(!res.ok) throw Error(value.error || '执行失败')
  return value
}
export function useWorkbench(){
  const cases=ref<Workspace['cases']>([]),history=ref<Run[]>([])
  const chosen=ref('code-suspect'),group=ref<Group>('C'),budget=ref(12)
  const current=ref<Run>(),busy=ref(false),error=ref(''),online=ref(false)
  const dirty=computed(()=>current.value && (current.value.state.case!==chosen.value||current.value.group!==group.value||current.value.budget!==budget.value))
  function title(key:string){return cases.value.find(c=>c.id===key)?.title||key}
  function select(r:Run){
    current.value=r; chosen.value=r.state.case;group.value=r.group;budget.value=r.budget
  }
  async function run(resume=false){
    if(busy.value)return
    busy.value=true;error.value=''
    try{
      const next=resume?await request<Run>('resume',{runId:current.value?.state.runId}):
        await request<Run>('run',{case:chosen.value,group:group.value,budget:budget.value})
      history.value=[next,...history.value.filter(r=>r.state.runId!==next.state.runId)].slice(0,50)
      online.value=true;select(next)
    }catch(e){error.value=String(e);if(e instanceof TypeError) online.value=false}
    finally{busy.value=false}
  }
  async function load(){
    error.value=''
    try{
      const workspace=await request<Workspace>('workspace')
      online.value=true;cases.value=workspace.cases;history.value=workspace.history
      if(history.value.length)select(history.value[0])
      else await run()
    }catch{error.value='无法连接本地服务，请启动 python workbench.py 后重试。';online.value=false}
  }
  function download(raw=false){
    if(!current.value)return
    const r=current.value,s=r.state,d=diagnosis(s)
    const text=raw?JSON.stringify(r,null,2):[
      '# '+title(s.case),'','离线模拟诊断 · '+s.runId+' · '+modes[r.group], '',
      '## '+d.title,'',d.reason,'','## 采集记录','',
      ...s.observations.map(o=>'- '+o.tool+' ['+o.evidence.join(', ')+'] '+o.summary),
      '', '## 执行信息','', s.status+' · '+(s.stopReason||'')+' · '+r.elapsedMs+' ms',
      '工具预算 '+(r.budget-s.budgetCalls)+' / '+r.budget+' · 重规划 '+s.replans+' · 移交 '+s.handoffs,
      '', '本报告来自合成案例，仅用于离线验证。'
    ].join('\n')
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([text],{type:raw?'application/json':'text/markdown;charset=utf-8'}))
    a.download=s.runId+(raw?'.json':'.md');a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  return {cases,history,current,chosen,group,budget,dirty,busy,error,online,run,select,load,title,download}
}
