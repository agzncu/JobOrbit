<script setup lang="ts">
import { computed, ref } from "vue";
import type { AtsReport } from "../types";
const props = defineProps<{report:AtsReport}>();
const palette = [
  ["#6499E8","#EDF4FF","文件提取","M6 3h8l5 5v13H6z M14 3v6h5 M9 15l2 2 4-4"],
  ["#52B69A","#EAF7F2","阅读顺序","M3 4h18v16H3z M12 4v16 M6 9h3 M15 9h3"],
  ["#A28AD9","#F3EFFB","字段归属","M4 4h16v16H4z M8 9h8 M8 13h6"],
  ["#E9A35B","#FFF4E7","岗位证据","M3 7h18v13H3z M8 7V4h8v3 M3 12h18"],
  ["#75B9CF","#EBF6FA","文本卫生","M5 3h14v18H5z M8 8h8 M8 12h6 M8 16h4"]
];
const hovered=ref<number|null>(null);
const focused=ref<number|null>(null);
const active=computed(()=>focused.value ?? hovered.value);
const current=computed(()=>active.value===null?null:props.report.groups[active.value]);
const tone=computed(()=>props.report.status==="通过"?"good":props.report.status==="待改善"?"warning":"neutral");
function petal(index:number,radius:number) {
  const start=-123+72*index, end=start+66;
  const point=(r:number,ang:number)=>[150+r*Math.cos(ang*Math.PI/180),150+r*Math.sin(ang*Math.PI/180)].join(" ");
  return `M ${point(radius,start)} A ${radius} ${radius} 0 0 1 ${point(radius,end)} L ${point(80,end)} A 80 80 0 0 0 ${point(80,start)} Z`;
}
const fmt=(n:number|null)=>n==null?"—":n.toFixed(1);
const priority=computed(()=>props.report.groups.flatMap(g=>g.rules).sort((a,b)=>b.netLoss-a.netLoss).find(r=>r.netLoss>0));
</script>
<template>
<div class="ats-container"><section class="ats-report" aria-label="ATS（招聘管理系统）友好度检测">
  <header class="ats-header"><div class="ats-heading">
    <div class="ats-header-icon"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m12 3 8 3.5V12c0 4-3.5 7.2-8 9-4.5-1.8-8-5-8-9V6.5L12 3Z M8.5 12l2.2 2.2 4.8-5"/></svg></div>
    <div><h2>ATS（招聘管理系统）友好度检测</h2><p>看看你的简历能否被招聘系统顺利读懂</p></div></div><span class="ats-completed">{{report.status}}</span></header>
  <section class="ats-chart"><div class="ats-ring-wrap">
    <svg class="ats-ring" viewBox="0 0 300 300" aria-label="ATS 各维度检测结果">
      <g v-for="(g,i) in report.groups" :key="g.id" tabindex="0" :aria-label="g.name+' '+fmt(g.score)" class="ats-petal"
        :class="{'is-active':active===i,'is-dimmed':active!==null&&active!==i}" @mouseenter="hovered=i" @mouseleave="hovered=null" @focus="focused=i" @blur="focused=null">
        <path :d="petal(i,133)" :fill="palette[i][0]" opacity=".13"/>
        <path v-if="g.score" :d="petal(i,80+53*g.score/100)" :fill="palette[i][0]" fill-opacity=".88"/>
      </g></svg>
    <div class="ats-ring-center"><span class="ats-ring-caption">{{current?.name || '综合评分'}}</span>
      <div class="ats-total" :class="{'is-detail':current}" :style="{color:active===null?undefined:palette[active][0]}">{{fmt(current?current.score:report.score)}}<small> / 100</small></div>
      <span class="ats-ring-status" :class="'tone-'+tone">{{current?.status || (report.score!==null&&!report.official?'暂定分':report.status)}}</span></div>
  </div><div class="ats-legend"><span v-for="p in palette" :key="p[2]"><i :style="{background:p[0]}"/>{{p[2]}}</span></div></section>
  <div class="ats-feedback" :class="tone"><div class="ats-feedback-title">检测覆盖率 {{report.coverage.toFixed(1)}}% · {{report.severity}}</div>
    <p>{{priority?.result || '已核实项目未发现扣分项。'}}</p><div class="ats-feedback-suggestion">{{priority?.suggestion || '展开下方结果，核对待确认的项目。'}}</div></div>
  <div class="ats-section-heading"><h3>检测结果</h3><span>5 个检测维度</span></div>
  <div class="ats-result-list"><details v-for="(g,i) in report.groups" :key="g.id" class="ats-result-card" :style="{'--accent':palette[i][0],'--accent-light':palette[i][1]}">
    <summary class="ats-result-header"><span class="ats-result-icon"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7"><path :d="palette[i][3]"/></svg></span>
      <div class="ats-result-info"><h4>{{g.name}}</h4><p>{{g.status}}</p></div><div class="ats-result-score">{{fmt(g.score)}}<small>/100</small></div>
      <svg class="ats-chevron" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="m6 9 6 6 6-6"/></svg></summary>
    <div class="ats-result-body"><div v-for="r in g.rules" :key="r.id" class="ats-detail">
      <p><b>检测结果：</b><span>{{r.result}}（{{r.id}} · {{r.location}} · {{r.state==='NA'?'不适用':r.state==='U'?'待核实':r.netLoss?'扣 '+r.netLoss+' 分':'已核实'}}）</span></p>
      <p><b>对你的影响：</b><span>{{r.impact}}</span></p><p><b>修改建议：</b><span>{{r.suggestion}}</span></p>
    </div></div></details></div>
  <footer class="ats-footer">通用附件检测 · 未绑定岗位或投递渠道 · {{report.version}} · {{report.filename}}</footer>
</section></div></template>
<style scoped>


/* ---------- 整体面板 ---------- */

.ats-report {
  --ats-ink: #283548;
  --ats-muted: #87919F;
  --ats-body-text: #445366;

  box-sizing: border-box;
  width: 100%;
  max-width: 540px;
  margin: 0 auto;
  padding: 24px;

  background: #FFFFFF;
  border: 1px solid #E8ECF1;
  border-radius: 16px;
  box-shadow: 0 3px 16px rgba(36, 56, 82, 0.03);

  color: var(--ats-ink);
  color-scheme: light;

  font-family:
    Inter, -apple-system, BlinkMacSystemFont,
    "PingFang SC", "Microsoft YaHei", sans-serif;

  font-size: 14px;
}

.ats-report * {
  box-sizing: border-box;
}

.ats-report h2,
.ats-report h3,
.ats-report h4,
.ats-report p {
  margin: 0;
}

/* ---------- 顶部标题 ---------- */

.ats-header,
.ats-heading {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ats-header {
  justify-content: space-between;
  gap: 8px;
}

.ats-header-icon {
  width: 40px;
  height: 40px;
  display: grid;
  place-items: center;
  flex-shrink: 0;

  border-radius: 11px;
  color: #6499E8;
  background: #EDF3FD;
}

.ats-report .ats-heading h2 {
  color: var(--ats-ink);
  font-size: 17px;
  font-weight: 650;
  line-height: 1.5;
}

.ats-report .ats-heading p {
  margin-top: 3px;
  font-size: 12px;
  color: var(--ats-muted);
}

.ats-completed {
  font-size: 11px;
  color: #419A80;
  white-space: nowrap;
}

/* ---------- 花瓣圆环 ---------- */

.ats-chart {
  padding: 12px 0 20px;
}

.ats-ring-wrap {
  width: min(100%, 270px);
  aspect-ratio: 1;
  position: relative;
  margin: 0 auto;
}

.ats-ring {
  width: 100%;
  height: 100%;
  overflow: visible;
}

.ats-petal {
  cursor: pointer;
  transform-origin: 150px 150px;

  transition:
    transform 200ms ease,
    opacity 200ms ease;
}

.ats-petal.is-active {
  transform: scale(1.055);
  opacity: 1;
}

.ats-petal.is-dimmed {
  opacity: 0.5;
}

.ats-petal:focus-visible {
  filter: drop-shadow(0 0 3px #51627D80);
}

.ats-ring-center {
  position: absolute;
  inset: 26%;

  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;

  text-align: center;
  pointer-events: none;
}

.ats-ring-caption {
  font-size: 12px;
  color: var(--ats-muted);
}

.ats-total {
  margin: 3px 0;
  color: var(--ats-ink);
  font-size: 49px;
  font-weight: 650;
  line-height: 1.15;
  letter-spacing: -2.5px;
  font-variant-numeric: tabular-nums;
}

.ats-total.is-detail {
  font-size: 42px;
}

.ats-total small {
  margin-left: 3px;
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0;
  color: var(--ats-muted);
}

.ats-ring-status {
  font-size: 12px;
  font-weight: 500;
}

.ats-report .tone-good {
  color: #419A80;
}

.ats-report .tone-warning {
  color: #B98249;
}

.ats-report .tone-danger {
  color: #C86B66;
}

.ats-report .tone-neutral {
  color: #87919F;
}

/* ---------- 圆环图例 ---------- */

.ats-legend {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px 15px;

  font-size: 11px;
  color: #667284;
}

.ats-legend span {
  display: flex;
  align-items: center;
  gap: 5px;
}

.ats-legend i {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

/* ---------- 综合反馈 ---------- */

.ats-feedback {
  padding: 13px 15px;
  border: 1px solid var(--feedback-border);
  border-radius: 10px;
  background: var(--feedback-bg);
}

.ats-feedback.good {
  --feedback-bg: #EDF8F2;
  --feedback-border: #DFEFE6;
  --feedback-color: #468B70;
}

.ats-feedback.warning {
  --feedback-bg: #FFF8EE;
  --feedback-border: #F7EAD8;
  --feedback-color: #A87743;
}

.ats-feedback.danger {
  --feedback-bg: #FFF2F1;
  --feedback-border: #F5DEDC;
  --feedback-color: #B8625D;
}

.ats-feedback.neutral {
  --feedback-bg: #F5F6F8;
  --feedback-border: #E8ECF1;
  --feedback-color: #788392;
}

.ats-feedback-title {
  display: flex;
  align-items: center;
  gap: 6px;

  color: var(--feedback-color);
  font-size: 13px;
  font-weight: 650;
}

.ats-report .ats-feedback p {
  margin: 7px 0;
  font-size: 12px;
  line-height: 1.8;
  color: #736D65 !important;
}

.ats-feedback-suggestion {
  color: var(--feedback-color);
  font-size: 12px;
  line-height: 1.7;
  font-weight: 550;
}

/* ---------- 检测结果标题 ---------- */

.ats-section-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 23px 0 12px;
}

.ats-report .ats-section-heading h3 {
  color: var(--ats-ink);
  font-size: 15px;
  font-weight: 650;
}

.ats-section-heading span {
  color: var(--ats-muted);
  font-size: 11px;
}

/* ---------- 折叠卡片 ---------- */

.ats-result-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ats-result-card {
  overflow: hidden;
  background: #FFFFFF;
  border: 1px solid #E7EBEF;
  border-radius: 11px;

  transition:
    border-color 200ms ease,
    background-color 200ms ease;
}

.ats-result-card:hover,
.ats-result-card[open] {
  border-color: var(--accent);
  background: #FCFDFF;
}

.ats-result-header {
  min-height: 66px;
  padding: 13px 12px;

  display: flex;
  align-items: center;
  gap: 11px;

  cursor: pointer;
  list-style: none;
  user-select: none;
}

.ats-result-header::-webkit-details-marker {
  display: none;
}

.ats-result-header::marker {
  content: "";
}

.ats-result-header:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -3px;
  border-radius: 10px;
}

.ats-result-icon {
  width: 35px;
  height: 35px;
  flex-shrink: 0;

  display: grid;
  place-items: center;

  border-radius: 9px;
  color: var(--accent);
  background: var(--accent-light);
}

.ats-result-info {
  flex: 1;
  min-width: 0;
}

.ats-report .ats-result-info h4 {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--ats-ink);
}

.ats-report .ats-result-info p {
  margin-top: 5px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--ats-muted) !important;
}

.ats-result-score {
  color: var(--accent);
  font-size: 22px;
  font-weight: 650;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.ats-result-score small {
  font-size: 11px;
  font-weight: 500;
  color: var(--ats-muted);
}

.ats-chevron {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  color: #9AA3AF;

  transition: transform 200ms ease;
}

.ats-result-card[open] .ats-chevron {
  transform: rotate(180deg);
}

/* ---------- 卡片展开内容：本次重点修改 ---------- */

.ats-result-body {
  padding: 0 13px 13px;
  animation: atsExpand 200ms ease-out;
}

.ats-report .ats-detail {
  padding: 12px 13px;
  border-radius: 8px;
  background: var(--accent-light);

  font-size: 12px;
  line-height: 1.8;

  color: var(--ats-body-text) !important;
}

/* 三段正文使用完全相同的字体颜色 */

.ats-report .ats-detail p,
.ats-report .ats-detail p span {
  color: var(--ats-body-text) !important;
  font-size: 12px;
  line-height: 1.8;
  font-weight: 400;
}

/* 三段标题使用统一深色 */

.ats-report .ats-detail b {
  color: var(--ats-ink) !important;
  font-weight: 600;
}

/* 段落间距 */

.ats-report .ats-detail p + p {
  margin-top: 7px;
}

@keyframes atsExpand {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ---------- 底部说明 ---------- */

.ats-footer {
  margin-top: 15px;
  text-align: center;
  color: #9AA3AF;
  font-size: 11px;
  line-height: 1.6;
}

/* ---------- 窄屏适配 ---------- */

@media (max-width: 420px) {
  .ats-report {
    padding: 15px;
  }

  .ats-report .ats-heading p {
    font-size: 10px;
  }

  .ats-completed {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ats-petal,
  .ats-chevron,
  .ats-result-card {
    transition: none;
  }

  .ats-result-body {
    animation: none;
  }
}


.ats-report { margin: 20px auto; } .ats-detail + .ats-detail { margin-top: 10px; } .ats-report .ats-detail b { color: #445366 !important; }
.ats-total { white-space: nowrap; line-height: 1.15; }
.ats-ring-center { inset: 22%; }
.ats-container { width: 100%; min-width: 0; container-type: inline-size; }
@container (min-width: 760px) {
  .ats-report {
    display: grid; grid-template-columns: minmax(270px, .85fr) minmax(340px, 1.15fr);
    grid-template-rows: auto auto auto 1fr auto; column-gap: clamp(24px, 3cqw, 44px);
    width: 100%; max-width: none; padding: clamp(24px, 2.5cqw, 36px);
  }
  .ats-header { grid-column: 1 / -1; margin-bottom: 22px; }
  .ats-chart { grid-area: 2 / 1 / 4 / 2; align-self: start; padding: 0 0 16px; }
  .ats-ring-wrap { width: min(100%, 290px); }
  .ats-feedback { grid-area: 4 / 1; align-self: start; margin: 0; }
  .ats-section-heading { grid-area: 2 / 2; margin: 0 0 14px; align-self: start; }
  .ats-result-list { grid-area: 3 / 2 / 5 / 3; align-self: start; }
  .ats-footer { grid-column: 1 / -1; }
}
</style>


