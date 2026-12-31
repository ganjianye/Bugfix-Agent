<script setup lang="ts">
import {ref} from 'vue'
import {ChevronRight,Download,Globe2,FileSearch,GitBranch,Braces,Wrench} from 'lucide-vue-next'
import type {State} from './api'
import {labels} from './api'
defineProps<{state:State}>()
defineEmits<{inspect:[title:string,detail:unknown],download:[]}>()
const icons:Record<string,typeof Globe2>={capture_network:Globe2,find_trace:FileSearch,read_version:GitBranch,locate_code:Braces}
const tab=ref(0)
</script>
<template>
<section class="card details">
  <div class="tabs">
    <button v-for="(name,i) in ['工具调用','事件轨迹','原始 JSON']" :key="i" :class="{selected:i===tab}" @click="tab=i">
      {{name}} <span v-if="i<2">{{i===0?state.toolCalls.length:state.trace.length}}</span>
    </button>
    <button class="iconBtn" aria-label="下载 JSON" @click="$emit('download')"><Download/></button>
  </div>
  <div v-if="tab===0" class="scroll">
    <div class="toolRow head"><span>工具名称</span><span>状态</span><span>观察结果</span><span></span></div>
    <button class="toolRow" v-for="(c,i) in state.toolCalls" :key="i" @click="$emit('inspect',labels[c.name]||c.name,{call:c,observation:state.observations.find(o=>o.callId===c.callId)})">
      <span><component :is="icons[c.name]||Wrench"/><code>{{c.name}}</code></span>
      <span><span class="tag" :class="{warn:c.code||state.observations.find(o=>o.callId===c.callId)?.status==='empty'}">{{c.code?'拒绝':state.observations.find(o=>o.callId===c.callId)?.status==='empty'?'空结果':'成功'}}</span></span>
      <span class="clip">{{c.code||state.observations.find(o=>o.callId===c.callId)?.summary}}</span><ChevronRight/>
    </button>
  </div>
  <div v-if="tab===1" class="scroll">
    <div class="traceRow head"><span>序号</span><span>节点</span><span>事件</span><span>剩余预算</span><span></span></div>
    <button class="traceRow" v-for="t in state.trace" :key="t.seq" @click="$emit('inspect',t.event,t)"><span>{{t.seq}}</span><code>{{t.node}}</code><code>{{t.event}}</code><span>{{t.budgetCalls}}</span><ChevronRight/></button>
  </div>
  <pre v-if="tab===2">{{JSON.stringify(state,null,2)}}</pre>
</section>
</template>
