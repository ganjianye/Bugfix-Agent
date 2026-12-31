<script setup lang="ts">
import {computed,ref,onMounted,nextTick} from 'vue'
import {Bot, LayoutDashboard,History,GitCompareArrows,BookOpen,Download,Play,ChevronDown,Boxes,
  FileText,Minus,Plus,FolderOpen,FileCheck2,CodeXml,Paperclip,ArrowUpRight,X,ChevronRight,RotateCcw,LoaderCircle,Database,Check,FlaskConical} from 'lucide-vue-next'
import { useWorkbench, diagnosis, labels, modes,type Run } from './api'
import PathGraph from './PathGraph.vue'
import Details from './Details.vue'

const {cases,history,current,chosen,group,budget,dirty,busy,error,online,run,select,load,title,download}=useWorkbench()
const tabs=[{name:'工作台',icon:LayoutDashboard},{name:'运行历史',icon:History},{name:'对比实验',icon:GitCompareArrows}]
const tab=ref(0),query=ref(''),dialog=ref<HTMLDialogElement>(),detail=ref({title:'',body:''})
const state=computed(()=>current.value?.state)
const report=computed(()=>state.value && diagnosis(state.value))
const source=computed(()=>state.value?.observations.find(o=>o.source)?.source)
const matches=computed(()=>history.value.filter(r=>[title(r.state.case),r.state.runId,modes[r.group]].join(' ').toLowerCase().includes(query.value.toLowerCase())))
const comparison=ref<Run[]>([])
function inspect(title:string,data:unknown){
  detail.value={title,body:typeof data==='string'?data:JSON.stringify(data,null,2)}
  nextTick(()=>dialog.value?.showModal())
}
function help(){
  inspect('使用说明','本工作台运行六个合成案例，不访问公司系统或外部模型。首次打开自动运行一张示例工单。\n\n1. 选择案例、执行模式和工具预算，点击「运行诊断」。\n2. 点击路径节点或工具行查看参数和观察，使用「回放」重看调用顺序。\n3. 在 Agent 模式运行「证据不足」，点击「补采日志并继续」，观察新的判断。\n4. 对比实验会独立执行四种模式，用同一案例和预算观察差异。\n\n历史记录仅保留在本地服务内存中，最多 50 条，重启清空。请导出有用的报告或 JSON。')
}
function openRun(r:Run){select(r);tab.value=0;window.scrollTo(0,0)}
const comparing=ref(false)
async function compare(){
  comparing.value=true
  const saved=current.value
  const target=chosen.value,limit=budget.value
  const results:Run[]=[]
  try{
    for(const key of ['A','B','C','D'] as const){
      group.value=key;await run()
      if(error.value||!current.value)break
      results.push(current.value)
    }
    comparison.value=results
  }finally{
    if(saved)select(saved)
    chosen.value=target;budget.value=limit;comparing.value=false
  }
}
onMounted(load)
</script>
<template>
<header class="top"><div class="wrap nav">
  <div class="brand"><span><Bot/></span>BugFix Agent</div>
  <nav><button v-for="(t,i) in tabs" :key="t.name" @click="tab=i" :disabled="busy||comparing" :class="{selected:tab===i}"><component :is="t.icon"/>{{t.name}}</button></nav>
  <div class="grow"></div>
  <div class="live" :class="{off:!online}"><i/>{{online?'本地服务在线':'未连接'}}</div><span class="divide"></span>
  <button class="ghost help" @click="help"><BookOpen/>使用说明</button>
</div></header>
<main class="wrap">
  <div class="toolbar">
    <h1>{{['诊断工作台','运行历史','对比实验'][tab]}}</h1>
    <span class="badge"><FlaskConical/>离线回放</span>
    <div class="grow"></div>
    <div class="actions" v-if="tab!==1">
      <button class="btn" v-if="!tab" :disabled="!current||busy" @click="download()"><Download/>导出报告</button>
      <button class="btn primary" :disabled="busy||comparing||!online" @click="tab===2?compare():run()">
        <LoaderCircle class="spin" v-if="busy||comparing"/><Play v-else fill="currentColor"/>{{busy||comparing?'执行中…':tab===2?'运行四组对比':'运行诊断'}}
      </button>
    </div>
    <input v-else v-model="query" class="search" placeholder="搜索案例、模式或编号" aria-label="搜索历史">
  </div>
  <div v-if="error" role="alert" class="error">{{error}} <button class="btn" @click="load">重新连接</button></div>
  <fieldset class="card config" v-if="tab!==1" :disabled="busy||comparing">
    <label><span><FolderOpen/>诊断案例</span><div class="select"><select v-model="chosen" aria-label="诊断案例"><option v-for="c in cases" :key="c.id" :value="c.id">{{c.title}}</option></select><ChevronDown/></div></label>
    <label v-if="!tab"><span><Boxes/>执行模式</span><div class="select"><select v-model="group" aria-label="执行模式"><option v-for="(name,key) in modes" :key="key" :value="key">{{name}}</option></select><ChevronDown/></div></label>
    <label><span><Database/>工具预算</span><div class="stepper"><button aria-label="减少预算" @click="budget--" :disabled="budget<=1"><Minus/></button><strong>{{budget}}</strong><button aria-label="增加预算" @click="budget++" :disabled="budget>=24"><Plus/></button></div></label>
  </fieldset>
  <template v-if="!tab&&state&&current&&report">
    <div v-if="dirty" class="notice">配置已更改，以下保留上次运行结果 · {{title(state.case)}} / {{modes[current.group]}} / 预算 {{current.budget}} <button @click="select(current)"><RotateCcw/>还原配置</button></div>
    <div class="columns">
      <div class="left">
        <PathGraph :run="current" @inspect="inspect"/>
        <Details :state="state" @inspect="inspect" @download="download(true)" :key="state.runId"/>
      </div>
      <aside class="card report">
        <header class="panelHead"><h2><FileCheck2/>诊断报告</h2><span class="grow"></span><code class="runID">{{state.runId}}</code></header>
        <div class="reportContent">
          <h3><span class="issue" :class="{pause:state.stopReason}"><component :is="source?CodeXml:FileText"/>{{report.title}}</span></h3>
          <p>{{report.reason}}</p>
          <button class="btn primary resume" v-if="state.stopReason==='NEEDS_HUMAN'&&state.mode==='agent'&&state.budgetCalls>0" @click="run(true)" :disabled="busy||dirty">补采日志并继续<ArrowUpRight/></button>
          <div v-if="source" class="snippet">
            <div><span class="java">J</span>{{source.file}}<span class="grow"></span><code>L{{source.line}}</code></div>
            <div class="lines"><div v-for="(line,i) in source.lines" :key="i" :class="{highlight:i===1}"><span>{{source.line+i-1}}</span><code><b>{{line.split(' ')[0]}}</b>{{line.slice(line.indexOf(' '))}}</code></div></div>
          </div>
          <div class="section"><h3><Paperclip/>关联证据 <small>{{state.evidenceIds.length}}</small></h3>
            <template v-for="o of state.observations" :key="o.callId">
              <button class="evidence" v-for="id of o.evidence" :key="id" @click="inspect(labels[o.tool],o)"><code>{{id}}</code><span>{{labels[o.tool]}}</span><ChevronRight/></button>
            </template>
            <p v-if="!state.evidenceIds.length">暂无关联证据</p>
          </div>
          <div class="section suggestion" v-if="!state.stopReason"><h3><Check/>建议下一步</h3><p>{{source?'核对分类字段的空值处理，补充全选与单选两组回归用例。':'核对测试数据与实际写入路径，修正异常记录后重新采集请求。'}}</p></div>
        </div>
      </aside>
    </div>
  </template>
  <div v-else-if="tab===1||tab===2" class="card listing">
    <header class="panelHead"><h2>{{tab===1?'最近运行':'同案例对比'}}</h2><span class="grow"></span><small>{{tab===1?'仅保留最近 50 次运行':comparison.length?title(comparison[0].state.case)+' · 预算 '+comparison[0].budget:'同一输入 · 四种执行策略'}}</small></header>
    <div class="scroll" v-if="(tab===1?matches:comparison).length">
      <div class="listRow head"><span>案例 / 时间</span><span>执行模式</span><span>诊断结果</span><span>工具执行</span><span>重规划</span><span>耗时</span></div>
      <button v-for="r in (tab===1?matches:comparison)" class="listRow" :key="r.state.runId" @click="openRun(r)">
        <span>{{title(r.state.case)}}<small>{{new Date(r.created).toLocaleString()}}</small></span>
        <span>{{modes[r.group]}}</span><span><span class="tag" :class="{warn:r.state.stopReason}">{{diagnosis(r.state).title}}</span></span>
        <span>{{r.state.observations.length}}</span><span>{{r.state.replans}}</span><span>{{r.elapsedMs.toFixed(2)}} ms</span><ChevronRight/>
      </button>
    </div>
    <div class="empty" v-else>{{tab===1?'没有符合条件的运行记录':'选择一个案例，点击「运行四组对比」查看每条执行路径。'}}</div>
  </div>
  <div v-else-if="!error" class="empty">正在加载本地回放…</div>
</main>
<dialog ref="dialog" @click.self="dialog?.close()">
  <article><header class="panelHead"><h2>{{detail.title}}</h2><div class="grow"></div><button class="iconBtn" aria-label="关闭" @click="dialog?.close()"><X/></button></header>
  <pre>{{detail.body}}</pre></article>
</dialog>
</template>
