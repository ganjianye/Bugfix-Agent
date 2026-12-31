<script setup lang="ts">
import {computed,onUnmounted,ref,watch} from 'vue'
import {Activity, Braces, Check, ClipboardList, FileCheck2, GitBranch, Globe2, Maximize2, Minimize2, Pause, RotateCcw, Search, TriangleAlert, FileSearch, CircleStop} from 'lucide-vue-next'
import type {Run} from './api'
import {labels} from './api'
const props=defineProps<{run:Run}>()
const emit=defineEmits<{inspect:[title:string,detail:unknown]}>()
const state=computed(()=>props.run.state)
const icons:Record<string,typeof Globe2>={capture_network:Globe2,find_trace:FileSearch,read_version:GitBranch,locate_code:Braces,read_logs:Search}
const colors:Record<string,string>={capture_network:'blue',find_trace:'orange',read_version:'cyan',locate_code:'violet'}
const steps=computed(()=>{
  const s=state.value
  const parts:{label:string;code:string;icon:typeof Globe2;tone:string;detail:unknown;warning?:boolean}[]=[
    {label:s.requestedMode==='agent'?'规划诊断':'初始化',code:s.requestedMode==='agent'?'plan':'workflow',icon:ClipboardList,tone:'purple',
     detail:{case:s.case,mode:s.requestedMode,plan:s.trace.find(t=>t.event==='planned')||'固定工作流',budget:props.run.budget}}]
  let index=0
  s.trace.forEach(event=>{
    if(['replanned','mode_switch','resumed'].includes(event.event)){
      parts.push({label:event.event==='replanned'?'重规划':event.event==='resumed'?'继续诊断':'移交 Agent',
        code:event.node,icon:RotateCcw,tone:'purple',detail:event})
    }
    if(!['tool','rejected'].includes(event.event))return
    const c=s.toolCalls[index++]
    if(!c)return
    const o=s.observations.find(o=>o.callId===c.callId)
    parts.push({label:c.code?'拒绝调用':labels[c.name]||c.name,code:c.name,icon:icons[c.name]||Activity,
      tone:c.code?'orange':colors[c.name]||'cyan',detail:{call:c,observation:o},warning:!!c.code||o?.status==='empty'})
  })
  parts.push({label:s.stopReason?'暂停诊断':'生成报告',code:s.stopReason?'pause':'report',
    icon:s.stopReason?CircleStop:FileCheck2,tone:s.stopReason?'orange':'green',
    detail:{status:s.status,stopReason:s.stopReason,diagnosis:s.diagnosisType,evidence:s.evidenceIds},warning:!!s.stopReason})
  return parts
})
const full=ref(false),position=ref(0)
let timer:number|undefined
function stop(){window.clearInterval(timer);position.value=0}
function replay(){
  if(position.value){stop();return}
  position.value=1
  timer=window.setInterval(()=>{ if(position.value>=steps.value.length)stop();else position.value++ },650)
}
function close(event:KeyboardEvent){if(event.key==='Escape')full.value=false}
window.addEventListener('keydown',close)
watch(()=>props.run,stop)
onUnmounted(()=>{stop();window.removeEventListener('keydown',close)})
</script>
<template>
<section class="card path" :class="{full}">
  <header class="panelHead">
    <h2><Activity/>执行路径</h2>
    <span class="tag" :class="{warn:state.stopReason}"><i/>{{state.stopReason?'已暂停':'已完成'}}</span>
    <div class="grow"></div>
    <button class="ghost" @click="replay"><component :is="position?Pause:RotateCcw"/>{{position?'停止':'回放'}}</button>
    <span class="divide"></span>
    <button class="iconBtn" @click="full=!full" :aria-label="full?'退出全屏':'展开路径'"><component :is="full?Minimize2:Maximize2"/></button>
  </header>
  <div class="canvas">
    <div class="flow">
      <button v-for="(step,i) in steps" :key="i" class="flowNode"
        :class="[step.tone,{future:position&&position<i+1,active:position===i+1}]"
        :style="{'--row':Math.floor(i/3)+1, '--col':Math.floor(i/3)%2?3-i%3:i%3+1}"
        @click="emit('inspect',step.label,step.detail)">
        <span class="nodeIcon"><component :is="step.icon"/></span>
        <span class="nodeText"><b>{{step.label}}</b><code>{{step.code}}</code></span>
        <small :class="{caution:step.warning}"><TriangleAlert v-if="step.warning"/><Check v-else/></small>
        <span v-if="i<steps.length-1" class="link" :class="i%3===2?'down':Math.floor(i/3)%2?'left':'right'"></span>
      </button>
    </div>
  </div>
  <div class="metrics">
    <div>执行耗时 <b>{{run.elapsedMs.toFixed(1)}} <em>ms</em></b></div>
    <div>决策轮次 <b>{{state.trace.filter(t=>t.event==='model_action').length}}</b></div>
    <div>工具执行 <b>{{state.observations.length}} <em>/ {{run.budget}}</em></b></div>
    <div>重规划 <b>{{state.replans}}</b></div>
  </div>
</section>
</template>
