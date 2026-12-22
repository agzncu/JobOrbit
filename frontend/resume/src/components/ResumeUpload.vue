<template>
  <div class="resume-shell" :class="{ browsing: versionPage, embedded: previewId }">
    <div class="resume-app">
      <header v-if="!previewId" class="topbar">
        <div class="brand">
          <div class="brand-mark">R</div>
          <div class="brand-copy">
            <h1 class="brand-name">我的简历</h1>
            <div class="brand-sub">解析简历 · 查看建议 · 优化表达</div>
          </div>
        </div>

        <p class="brand-headline">
          让简历从<span>“写了很多”</span>变成<span>“一眼能看出价值”</span>
        </p>
      </header>

      <button v-if="versionPage && !previewId" class="back-icon" type="button"
        :aria-label="backLabel" :title="backLabel" :disabled="versions?.busy" @click="versions?.back()"><span aria-hidden="true"></span></button>
      <template v-if="!versionPage"><section class="connection-note" aria-live="polite">
        <div class="connection-info">
          <span v-if="checking" class="connection-badge pending">正在检查…</span>
          <span v-else-if="availability?.modelReady" class="connection-badge success">
            <span class="status-dot" aria-hidden="true"></span>已成功连接
          </span>
          <span v-else class="connection-badge offline">尚未连接模型</span>
          <span v-if="availabilityMessage" class="connection-message">{{ availabilityMessage }}</span>
        </div>
        <div class="connection-actions">
          <button class="ghost-btn" :disabled="checking || loading" @click="checkAvailability(true)">
            {{ checking ? "检查中…" : "重新检查" }}
          </button>
          <button class="ghost-btn" @click="openConfiguration">前往配置</button>
        </div>
      </section>

      <section class="upload-card" aria-labelledby="upload-title">
        <h2 id="upload-title" class="panel-title">上传简历</h2>
        <p class="panel-desc">上传简历，查看简历评分与逐模块修改建议。</p>
        <label class="upload-dropzone">
          <input ref="filePicker" class="file-input" type="file" accept=".pdf,.txt,.md" :disabled="loading"
            :aria-label="file || savedFilename ? '更换 PDF 简历' : '选择 PDF 简历'" @change="onFileChange" />
          <span class="upload-icon" aria-hidden="true"><span>PDF</span></span>
          <span class="upload-meta">
            <span class="upload-main-text">{{ file?.name || savedFilename || "未选择文件" }}</span>
            <span class="upload-sub-text">{{ !file && savedFilename ? "当前分析的简历" : "PDF、TXT、Markdown · 最大 20 MB" }}</span>
          </span>
          <span class="upload-select" aria-hidden="true">{{ file || savedFilename ? "更换文件" : "选择文件" }}</span>
        </label>
        <div class="upload-actions">
          <button class="primary-btn" :disabled="!file || loading || !canGenerate" @click="handleUpload">
            <span v-if="loading" class="loading-ring" aria-hidden="true"></span>
            {{ loading ? phase : "开始解析并生成建议" }}
          </button>
        </div>
        <div v-if="loading || error || (resumeId && !suggestions) || restoreFailed" class="feedback-area" aria-live="polite">
          <p v-if="loading" class="sr-only">{{ phase }}</p>
          <p v-if="error" class="error" role="alert">{{ error }}</p>
          <button v-if="resumeId && !suggestions" class="ghost-btn" :disabled="loading || !canGenerate" @click="requestSuggestions">重试生成建议</button>
          <button v-if="restoreFailed" class="ghost-btn" :disabled="loading" @click="restoreResume">重新读取上次结果</button>
        </div>
      </section>

      <section v-if="!assessment && assessmentAvailable && resumeId" class="summary-card assessment-retry">
        <p v-if="assessmentError" role="alert">{{ assessmentError }}</p>
        <button class="ghost-btn" :disabled="loading || !canGenerate" @click="retryAssessment">生成评分</button>
      </section>

      <section class="metrics">
        <div v-if="assessment" class="metric-card score-summary">
          <span>简历总评分：</span><span class="summary-score-badge" :class="scoreBand(assessment.overall_score).color"
            :title="scoreTitle">{{ assessment.overall_score }}</span>
        </div>
        <div class="metric-card">
          <div class="metric-label">识别模块</div>
          <div class="metric-value">{{ sections.length }}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">问题总数</div>
          <div class="metric-value">{{ totalIssues }}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">建议总数</div>
          <div class="metric-value">{{ totalRecommendations }}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">ATS友好度检测</div>
          <div class="metric-value metric-value-name">
            {{ ats?.status || "待检测" }}
          </div>
        </div>
      </section>

      </template>
      <p v-if="previewId && loading" role="status">正在读取简历…</p>
      <p v-if="previewId && restoreFailed" role="alert">{{ error }}</p>
      <section v-if="(previewId || !versionPage) && !loading && !restoreFailed" class="workspace">
        <div class="workspace-head">
          <div>
            <div class="section-eyebrow">Workspace</div>
            <h2 class="workspace-title">原文与建议联动查看 <span v-if="previewId && assessment" class="summary-score-badge" :class="scoreBand(assessment.overall_score).color">{{ assessment.overall_score }}</span></h2>
            <p class="workspace-desc">
              指向左侧简历段落，右侧会显示该模块的修改建议。
            </p>
          </div>

          <div v-if="resumeId" class="workspace-actions">
            <div class="resume-meta">{{ savedFilename || "当前简历" }}</div>
            <button class="ghost-btn" :class="{ active: locked }" @click="toggleLock">
              {{ locked ? "已锁定当前模块" : "锁定当前模块" }}
            </button>
          </div>
        </div>

        <div class="workspace-grid">
          <aside class="left-panel" >
            <div class="panel-head">
              <div class="panel-head-title">简历原文</div>
              <div class="panel-head-meta">{{ sections.length }} 个模块</div>
            </div>

            <div v-if="sections.length" ref="sectionList" class="section-list resume-paper" role="list"
              @scroll.passive="trackPanelScroll('modules', $event)">
              <div
                v-for="(s, idx) in sections"
                :key="idx"
                class="section-item"
                :class="{ active: idx === selectedIdx }"
                @mouseenter="onHoverSelect(idx)"
                @click="onClickSelect(idx)"
                tabindex="0"
                @keydown.enter.self="onClickSelect(idx)"
                @keydown.space.self.prevent="onClickSelect(idx)"
              >
                <h3 class="paper-heading">{{ s.name }}</h3>
                <div class="section-content" >
                  {{ s.content }}
                </div>
              </div>
            </div>

            <div v-else class="empty-card">
              <div class="empty-title">暂无解析结果</div>
              <div class="empty-desc">上传 PDF 后，这里会展示自动识别出的模块。</div>
            </div>
          </aside>

          <main class="right-panel" @copy="copySelection">
            <div class="panel-head">
              <div class="panel-head-title">问题与修改建议</div>
              <div class="panel-head-meta">悬停或点击左侧模块查看</div>
            </div>
            <div v-if="selectedModule" ref="suggestionPanel" class="right-scroll"
              @scroll.passive="trackPanelScroll('suggestions', $event)">
              <div class="focus-card">
                <div class="focus-top">
                  <div>
                    <div class="block-label">当前模块</div>
                    <div class="focus-title">{{ selectedModule.name }}</div>
                  </div>

                  <strong v-if="selectedScore" class="summary-score-badge module-score"
                    :class="scoreBand(selectedScore.score).color"
                    :title="scoreBand(selectedScore.score).label">{{ selectedScore.score }}/100</strong>
                </div>
                <p v-if="moduleOverview" class="module-overview">{{ moduleOverview }}</p>
                <p v-if="moduleImprovement" class="module-overview">已识别到改进：{{ moduleImprovement }}</p>

                <div v-if="selectedSection" class="focus-grid">
                  <div class="info-card info-card-problem">
                    <div class="info-title">存在的问题</div>

                    <ul v-if="selectedSection.issues?.length" class="issue-list">
                      <li
                        v-for="(x, i) in selectedSection.issues"
                        :key="i"
                        class="issue-chip"
                      >
                        {{ x }}
                      </li>
                    </ul>

                    <div v-else class="subtle-text">暂无明显问题</div>
                  </div>

                  <div class="info-card">
                    <div class="info-title">优化建议</div>

                    <ul
                      v-if="selectedSection.recommendations?.length"
                      class="recommend-list"
                    >
                      <li
                        v-for="(x, i) in selectedSection.recommendations"
                        :key="i"
                      >
                        {{ x }}
                      </li>
                    </ul>

                    <div v-else class="subtle-text">暂无建议</div>
                  </div>
                </div>

                <div v-if="selectedSection" class="rewrite-card">
                  <div class="info-title">改写示例</div>
                  <div v-if="selectedSection.rewrite_example" class="rewrite-body">
                    {{ selectedSection.rewrite_example }}
                  </div>
                  <div v-else class="subtle-text">当前模块暂无改写示例</div>
                  <div v-if="selectedSection.rewrite_example" class="rewrite-actions">
                    <button class="copy-btn" @click="copyRewrite">{{ copied ? "已复制" : "复制改写" }}</button>
                  </div>
                </div>
                <p v-else class="subtle-text">{{ loading ? "正在处理简历…" : "尚未生成建议" }}</p>
              </div>
            </div>

            <div v-else class="empty-card">
              <div class="empty-title">请选择左侧模块</div>
              <div class="empty-desc">选择后即可查看该模块的评分和建议。</div>
            </div>
          </main>
        </div>
      </section>
      <section v-if="!versionPage && suggestions" class="summary-card overall-summary" aria-labelledby="summary-title" @copy="copySelection">
        <h2 id="summary-title" class="block-label">整体总结</h2>
        <div v-if="suggestions.overall_evaluation" class="summary-body evaluation-grid">
          <div v-for="group in evaluationGroups" :key="group.title">
            <h3>{{ group.title }}</h3>
            <ol>
              <li v-for="(point, index) in group.points" :key="index">
                {{ point.replace(/[。；;.!！]+$/u, "") }}{{ index === group.points.length - 1 ? "。" : "；" }}
              </li>
            </ol>
          </div>
        </div>
      </section>
      <ResumeUpload v-if="!previewId && versionPage === 'detail' && detailId" :key="detailId" :preview-id="detailId" />
      <AtsPanel v-if="ats && (previewId || !versionPage)" :key="resumeId || undefined" :report="ats" />
      <div v-if="pendingFolder && !versionPage" class="feedback-area" role="status">
        <p>已保存到同一分类。是否对比上一版，重新生成评分和修改建议？</p>
        <p v-if="assessmentError" role="alert">{{ assessmentError }}</p>
        <button class="primary-btn" :disabled="loading || !canGenerate" @click="regenerateRevision">重新生成问题与修改建议</button>
        <button class="ghost-btn" :disabled="loading" @click="pendingFolder = undefined">暂不重新生成</button>
      </div>
      <ResumeVersions ref="versions" v-if="!previewId" :resume-id="resumeId" :writable="Boolean(availability?.writable)"
        :loading="loading" :assessment="assessment" @open="detailId = $event" @page="versionPage = $event"
        @configuration="openConfiguration" @saved="onVersionSaved" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch, onMounted, onBeforeUnmount } from "vue";
import { assessResume, generateSuggestions, ocrResume, readResume, getAvailability } from "../api/client";
import type { Assessment, SuggestionsResponse, Section, Availability } from "../types";
import AtsPanel from "./AtsPanel.vue";
import type { AtsReport } from "../types";
import ResumeVersions from "./ResumeVersions.vue";
import { scoreBand } from "../score";

const { previewId } = defineProps<{previewId?: string}>();
const detailId = ref("");
const versions = ref<InstanceType<typeof ResumeVersions>>();
const versionPage = ref(previewId ? "detail" : "");
const backLabel = computed(() => versionPage.value === "history" ? "返回我的简历" : "返回历史版本");
const file = ref<File | null>(null);
const filePicker = ref<HTMLInputElement | null>(null);
const error = ref<string>("");

const loading = ref(false);
const resumeId = ref<string | null>(null);
const sections = ref<Section[]>([]);
const suggestions = ref<SuggestionsResponse | null>(null);
const ats = ref<AtsReport | null>(null);
const assessment = ref<Assessment | null>(null);
const scoreTitle = computed(() => {
  const score = assessment.value;
  if (!score) return "";
  const layout = score.layout_weight ?? 30;
  const retained = (100 - (score.ats_weight || 0)) / 100;
  const weighting = `内容 ${(100-layout)*retained}% · 排版 ${layout*retained}% · ATS ${score.ats_weight || 0}%`;
  const calibration = score.calibration;
  return calibration
    ? `${weighting} · 本版总分校准 ${calibration.previous_overall_score} → ${score.overall_score}`
    : `${scoreBand(score.overall_score).label} · ${weighting}`;
});
const pendingFolder = ref<string>();
const assessmentAvailable = ref(false);
const assessmentError = ref("");
const scoresByName = computed(() => new Map(assessment.value?.items.map(item => [item.name, item])));
const selectedIdx = ref<number | null>(null);
const selectedModule = computed(() => selectedIdx.value === null ? undefined : sections.value[selectedIdx.value]);
const selectedScore = computed(() => selectedModule.value && scoresByName.value.get(selectedModule.value.name));
const moduleImprovement = computed(() => assessment.value?.revision?.same_resume
  ? assessment.value.revision.module_progress?.find(item => item.name === selectedModule.value?.name)?.improvements[0]
  : undefined);
const locked = ref(false);
const expandedMap = ref<Record<number, boolean>>({});
const sectionList = ref<HTMLElement | null>(null);
const suggestionPanel = ref<HTMLElement | null>(null);
const copied = ref(false);
const phase = ref("");
const savedFilename = ref("");
const restoreFailed = ref(false);
const checking = ref(false);
const availability = ref<Availability | null>(null);
const connectionError = ref("");
const sessionKey = "recruitops.resumeId";
const viewKey = "recruitops.resumeView.v1";
type ScrollPanel = "modules" | "suggestions" | "page";
type ResumeViewState = {
  resumeId: string;
  selectedIdx: number | null;
  locked: boolean;
  expanded: number[];
  pendingFolder?: string;
  scroll: Record<ScrollPanel, number>;
};
const panelScroll: Record<ScrollPanel, number> = {modules: 0, suggestions: 0, page: 0};
const standalone = window.parent === window;
let restoringView = false;
let viewReady = false;
let scrollPending = false;
let viewSaveTimer: number | undefined;
const canGenerate = computed(() => !checking.value && availability.value?.writable && availability.value?.modelReady);
const availabilityMessage = computed(() => {
  if (checking.value) return "正在检查工作台连接…";
  if (connectionError.value) return connectionError.value;
  if (availability.value && !availability.value.modelReady) return "请前往配置页面，选择模型、填写 API 密钥，测试连接并保存。";
  if (!availability.value?.writable) return "当前为只读模式，可查看已保存结果，暂不能上传或生成建议。启用写入后请重新检查。";
  return "使用工作台的 DeepSeek 连接。改写建议供你核实采用，不会自动改变岗位评分资料。";
});

async function checkAvailability(probe = false) {
  if (checking.value) return;
  checking.value = true;
  connectionError.value = "";
  try { availability.value = await getAvailability(probe); }
  catch { availability.value = null; connectionError.value = "暂时无法确认模型状态，请前往配置页面检查连接。"; }
  finally { checking.value = false; }
}

function openConfiguration() {
  if (window.parent !== window) window.parent.postMessage({type: "recruitops:resume-open-configuration"}, location.origin);
  else {
    try { sessionStorage.setItem("recruitops.activeView", "configuration"); } catch {}
    location.assign("/");
  }
}

function validResumeId(id: unknown): id is string {
  return typeof id === "string" && /^[0-9a-f]{64}$/.test(id);
}

function readResumeView(): ResumeViewState | undefined {
  try {
    const saved = JSON.parse(localStorage.getItem(viewKey) || "null");
    if (validResumeId(saved?.resumeId)) return saved;
  } catch { /* The latest server record remains available without local storage. */ }
}

function saveResumeView() {
  if (previewId || versionPage.value || restoringView || !resumeId.value) return;
  const view: ResumeViewState = {
    resumeId: resumeId.value,
    selectedIdx: selectedIdx.value,
    locked: locked.value,
    expanded: Object.keys(expandedMap.value).filter(key => expandedMap.value[Number(key)]).map(Number),
    pendingFolder: pendingFolder.value,
    scroll: panelScroll,
  };
  try { localStorage.setItem(viewKey, JSON.stringify(view)); } catch { /* Optional browser state. */ }
}

function saveScrollSoon() {
  window.clearTimeout(viewSaveTimer);
  viewSaveTimer = window.setTimeout(saveResumeView, 120);
}

function trackPanelScroll(panel: "modules" | "suggestions", event: Event) {
  const element = event.currentTarget as HTMLElement;
  if (restoringView || scrollPending || !element.clientHeight) return;
  panelScroll[panel] = element.scrollTop;
  saveScrollSoon();
}

function trackPageScroll() {
  if (restoringView || scrollPending || !viewReady) return;
  panelScroll.page = window.scrollY;
  saveScrollSoon();
}


function setResumeView(view?: ResumeViewState) {
  const validIndex = (index: unknown): index is number =>
    typeof index === "number" && Number.isInteger(index) && index >= 0 && index < sections.value.length;
  selectedIdx.value = validIndex(view?.selectedIdx) ? view.selectedIdx : sections.value.length ? 0 : null;
  locked.value = view?.locked === true && selectedIdx.value !== null;
  expandedMap.value = Object.fromEntries((Array.isArray(view?.expanded) ? view.expanded : [])
    .filter(validIndex).map(index => [index, true]));
  for (const panel of ["modules", "suggestions", "page"] as const) {
    const offset = view?.scroll?.[panel];
    panelScroll[panel] = typeof offset === "number" && Number.isFinite(offset) && offset >= 0 ? offset : 0;
  }
  scrollPending = true;
  copied.value = false;
}

watch([resumeId, selectedIdx, locked, expandedMap, pendingFolder],
  saveResumeView, {flush: "post"});

async function restoreResume() {
  const view = readResumeView();
  let sessionId;
  try { sessionId = sessionStorage.getItem(sessionKey); } catch { /* Optional browser state. */ }
  const id = validResumeId(sessionId) ? sessionId : view?.resumeId;
  await openVersion(id, view?.resumeId === id ? view : undefined);
}

async function openVersion(id?: string, view?: ResumeViewState) {
  if (loading.value) return;
  loading.value = true; phase.value = "正在恢复上次结果…"; restoreFailed.value = false;
  restoringView = true;
  try {
    const record = id ? await readResume(id) : null;
    if (record) {
      ats.value = record.ats ?? null;
      resumeId.value = record.resumeId; sections.value = record.sections;
      savedFilename.value = record.filename;
      suggestions.value = record.suggestions ? {...record.suggestions, resumeId: record.resumeId} : null;
      assessment.value = record.assessment ?? null;
      pendingFolder.value = view?.pendingFolder;
      assessmentAvailable.value = Boolean(record.layoutAvailable);
      assessmentError.value = "";
      setResumeView(view);
      try { if (!previewId) sessionStorage.setItem(sessionKey, record.resumeId); } catch { /* Optional browser state. */ }
    }
    error.value = "";
    viewReady = true;
  } catch (e) { restoreFailed.value = true; error.value = e instanceof Error ? e.message : "读取上次结果失败。"; }
  finally {
    loading.value = false;
    await nextTick();
    restoringView = false;
    reportHeight();
    if (!restoreFailed.value) saveResumeView();
  }
}

let resizeObserver: ResizeObserver | undefined;
function reportHeight() {
  const height = document.getElementById("app")?.getBoundingClientRect().height;
  if (!height) return;
  if (scrollPending) {
    if (sectionList.value) sectionList.value.scrollTop = panelScroll.modules;
    if (suggestionPanel.value) suggestionPanel.value.scrollTop = panelScroll.suggestions;
    if (standalone) window.scrollTo(0, panelScroll.page);
    scrollPending = false;
  }
  if (!standalone) {
    window.parent.postMessage({type: "recruitops:resume-height", height, restored: viewReady}, location.origin);
  }
}
function onParentMessage(event: MessageEvent) {
  if (event.origin === location.origin && event.source === window.parent && event.data?.type === "recruitops:resume-visible") {
    scrollPending = true;
    reportHeight();
    if (!loading.value) void checkAvailability();
    if (versionPage.value === "history") void versions.value?.refreshApplications();
  }
}
const unsavedResume = computed(() => !previewId && Boolean(
  file.value || (resumeId.value && !versions.value?.saved)
));
function onResumeLeave(event: Event) {
  saveResumeView();
  if (!unsavedResume.value || versionPage.value) return;
  if (window.confirm("这次简历记录尚未保存到历史版本。现在保存吗？\n取消将离开，已解析的结果仍可恢复。")) {
    event.preventDefault();
    versions.value?.startSave();
  }
}
function onBeforeUnload(event: BeforeUnloadEvent) {
  saveResumeView();
  if (!unsavedResume.value) return;
  event.preventDefault();
  event.returnValue = "";
}
onMounted(() => {
  void checkAvailability();
  if (previewId) { void openVersion(previewId); return; }
  void restoreResume();
  resizeObserver = new ResizeObserver(reportHeight);
  resizeObserver.observe(document.getElementById("app")!);
  window.addEventListener("message", onParentMessage);
  window.addEventListener("recruitops:resume-leave", onResumeLeave);
  window.addEventListener("pagehide", saveResumeView);
  if (standalone) window.addEventListener("scroll", trackPageScroll, {passive: true});
});
watch(unsavedResume, dirty => {
  if (dirty) window.addEventListener("beforeunload", onBeforeUnload);
  else window.removeEventListener("beforeunload", onBeforeUnload);
});
onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  window.clearTimeout(viewSaveTimer);
  window.removeEventListener("message", onParentMessage);
  window.removeEventListener("recruitops:resume-leave", onResumeLeave);
  window.removeEventListener("beforeunload", onBeforeUnload);
  window.removeEventListener("pagehide", saveResumeView);
  window.removeEventListener("scroll", trackPageScroll);
});

const selectedSection = computed(() => selectedModule.value && selectedIdx.value !== null
  ? getMatchedSuggestion(selectedModule.value.name, selectedIdx.value)
  : null);
const moduleOverview = computed(() => {
  if (selectedSection.value?.overview) return selectedSection.value.overview;
  const content = selectedModule.value?.content.replace(/\s+/g, " ").trim();
  if (!content) return "";
  return `板块原文概览：${content.slice(0, 120)}${content.length > 120 ? "…" : ""}`;
});
const evaluationGroups = computed(() => {
  const evaluation = suggestions.value?.overall_evaluation;
  return evaluation ? [
    {title: "优点", points: evaluation.strengths},
    {title: "不足", points: evaluation.weaknesses},
  ] : [];
});

const totalIssues = computed(() => {
  const items = suggestions.value?.items || [];
  return items.reduce((sum, item) => sum + (item.issues?.length || 0), 0);
});

const totalRecommendations = computed(() => {
  const items = suggestions.value?.items || [];
  return items.reduce((sum, item) => sum + (item.recommendations?.length || 0), 0);
});

watch(
  () => sections.value,
  (v) => {
    if (!v.length) {
      selectedIdx.value = null;
      locked.value = false;
      expandedMap.value = {};
      return;
    }
    if (selectedIdx.value === null) selectedIdx.value = 0;
  },
  { immediate: true }
);

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement;
  const f = input.files?.[0] || null;
  file.value = f;
  error.value = "";
  if (f && (!(/\.(pdf|txt|md)$/i.test(f.name)) || f.size === 0 || f.size > 20 * 1024 * 1024)) {
    file.value = null;
    error.value = "请选择不超过 20 MB 的非空 PDF、TXT 或 Markdown 文件。";
    input.value = "";
  }
}

async function handleUpload() {
  if (!file.value || loading.value || !canGenerate.value) return;

  loading.value = true;
  phase.value = "正在解析简历…";
  error.value = "";
  try {
    const selectedFile = file.value;
    const ocr = await ocrResume(selectedFile);
    suggestions.value = null; restoreFailed.value = false;
    pendingFolder.value = undefined;
    assessment.value = ocr.assessment ?? null;
    assessmentAvailable.value = Boolean(ocr.layoutAvailable);
    assessmentError.value = "";
    ats.value = ocr.ats ?? null;
    resumeId.value = ocr.resumeId;
    savedFilename.value = selectedFile.name;
    file.value = null;
    if (filePicker.value) filePicker.value.value = "";
    sections.value = ocr.sections;
    setResumeView();
    await nextTick();
    viewReady = true;
    reportHeight();
    try { sessionStorage.setItem(sessionKey, ocr.resumeId); } catch {}
    phase.value = "正在生成修改建议…";
    const sug = await generateSuggestions(ocr.resumeId);
    suggestions.value = sug;
  } catch (e: any) {
    error.value = e?.message || String(e);
  } finally {
    if (assessmentAvailable.value && !assessment.value && phase.value === "正在生成修改建议…" && resumeId.value) {
      await loadAssessment(resumeId.value);
    }
    loading.value = false;
  }
}

async function loadAssessment(id: string) {
  phase.value = "正在生成简历评分…";
  assessmentError.value = "";
  try { assessment.value = await assessResume(id); }
  catch (e) { assessmentError.value = e instanceof Error ? e.message : "生成评分失败，请重试。"; }
}

function onVersionSaved(folder: string, previousId?: string) {
  const revision = assessment.value?.revision;
  pendingFolder.value = assessmentAvailable.value && previousId &&
    !(revision?.same_resume && revision.previous_resume_id === previousId) ? folder : undefined;
}

async function regenerateRevision() {
  if (!resumeId.value || !pendingFolder.value || loading.value || !canGenerate.value) return;
  loading.value = true;
  assessmentError.value = "";
  phase.value = "正在重新生成评分和修改建议…";
  try {
    assessment.value = await assessResume(resumeId.value, pendingFolder.value);
    suggestions.value = await generateSuggestions(resumeId.value, true);
    pendingFolder.value = undefined;
  } catch (e) {
    assessmentError.value = e instanceof Error ? e.message : "重新生成失败，请重试。";
  } finally { loading.value = false; }
}

async function retryAssessment() {
  if (!resumeId.value || loading.value || !canGenerate.value) return;
  loading.value = true;
  try { await loadAssessment(resumeId.value); }
  finally { loading.value = false; }
}

async function requestSuggestions() {
  if (!resumeId.value || loading.value || !canGenerate.value) return;
  loading.value = true; phase.value = "正在生成修改建议…"; error.value = "";
  try { suggestions.value = await generateSuggestions(resumeId.value); }
  catch (e) { error.value = e instanceof Error ? e.message : "生成建议失败，请重试。"; }
  finally { loading.value = false; }
}

function onHoverSelect(idx: number) {
  if (locked.value) return;
  if (selectedIdx.value !== idx) copied.value = false;
  selectedIdx.value = idx;
}

function onClickSelect(idx: number) {
  if (selectedIdx.value !== idx) copied.value = false;
  selectedIdx.value = idx;
}

function toggleLock() {
  locked.value = !locked.value;
}

function toggleExpanded(idx: number) {
  expandedMap.value = {
    ...expandedMap.value,
    [idx]: !expandedMap.value[idx],
  };
}

function getMatchedSuggestion(name: string, idx: number) {
  const items = suggestions.value?.items || [];
  return items.find((it) => it.name === name) || items[idx] || null;
}

function getSectionIssueCount(name: string, idx: number) {
  const item = getMatchedSuggestion(name, idx);
  return item?.issues?.length || 0;
}

function getSectionRecommendationCount(name: string, idx: number) {
  const item = getMatchedSuggestion(name, idx);
  return item?.recommendations?.length || 0;
}

function copySelection(event: ClipboardEvent) {
  const text = window.getSelection()?.toString();
  if (!event.clipboardData || !text?.trim()) return;
  event.clipboardData.setData("text/plain", text);
  event.preventDefault();
}

async function copyRewrite() {
  const text = selectedSection.value?.rewrite_example;
  if (!text) return;

  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const el = document.createElement("textarea");
    el.value = text;
    el.style.position = "fixed";
    el.style.left = "-9999px";
    document.body.appendChild(el);
    el.focus();
    el.select();
    let success = false;
    try { success = document.execCommand("copy"); } catch { /* Offer manual copying below. */ }
    finally { document.body.removeChild(el); }
    if (!success) { error.value = "复制失败，请选中改写内容手动复制。"; return; }
  }

  copied.value = true;
  setTimeout(() => {
    copied.value = false;
  }, 1500);
}
</script>

<style scoped>
.connection-note { display:flex; align-items:flex-start; justify-content:space-between; gap:10px 16px; flex-wrap:wrap; padding:10px 14px; border:1px solid; font-size:13px; line-height:1.6; }
.connection-info { display:flex; flex: 1 1 480px; align-items:center; flex-wrap:wrap; gap:6px 10px; }
.connection-message { flex: 1 1 250px; min-width: 0; }
.connection-actions { display:flex; gap:8px; flex-wrap:wrap; }
.metric-card.score-summary {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 6px;
  min-height: 0;
  font-size: 18px;
  font-weight: 600;
  line-height: 1.35;
}
.summary-score-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 42px;
  min-height: 22px;
  padding: 3px 7px;
  border: 1px solid;
  border-radius: 8px;
  font: inherit;
  font-variant-numeric: tabular-nums;
}
.summary-score-badge.score-green { color: #059669; background: #e9fbf5; border-color: #b9dcd5; }
.summary-score-badge.score-yellow { color: #a96508; background: #fff7e8; border-color: #ead8b6; }
.summary-score-badge.score-red { color: #a13e48; background: #fdf0f1; border-color: #ecc2c8; }
.score-summary .summary-score-badge, .module-score { font-size: 28px; font-weight: 600; line-height: 1.2; }
.module-score { align-self: center; white-space: nowrap; }
.module-overview { margin: 0 0 14px; color: var(--ink-soft); overflow-wrap: anywhere; }
.rewrite-actions { display:flex; justify-content:flex-end; margin-top:12px; }
.connection-badge { display:inline-flex; align-items:center; flex:none; gap:8px; min-height:34px; padding:4px 12px; border:1px solid; border-radius:8px; font-weight:500; }
.connection-badge.pending { background:var(--selected); border-color:var(--line); color:var(--accent-ink); }
.connection-badge.success { background:#e9fbf5; border-color:#a7e4ce; color:#047857; }
.connection-badge.offline { background:#f2f3f5; border-color:#d9dde3; color:#575e6a; }
.overall-summary { margin-top:20px; }
.overall-summary h2 { margin:0; }
.evaluation-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap:8px 24px; }
.evaluation-grid h3 { margin:0; color:var(--ink); font-size:14px; }
.evaluation-grid ol { margin:4px 0 0; padding-left:1.5em; }
.evaluation-grid li + li { margin-top:4px; }
.assessment-retry { margin-bottom:16px; }
.sr-only { position:absolute; width:1px; height:1px; padding:0; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
.section-item:focus-visible, button:focus-visible, summary:focus-visible { outline:2px solid #9db3ff; outline-offset:3px; }
.feedback-area .ghost-btn { margin-top:10px; }
button:disabled { cursor:not-allowed; opacity:.55; }
*,
*::before,
*::after {
  box-sizing: border-box;
}

.resume-shell {
  position: relative;
  width: 100%;
  min-height: 680px;
  margin-left: 0;
  overflow-x: hidden;
  background:
    radial-gradient(circle at 14% 12%, rgba(66, 104, 255, 0.18), transparent 28%),
    radial-gradient(circle at 86% 18%, rgba(66, 104, 255, 0.1), transparent 22%),
    radial-gradient(circle at 50% 100%, rgba(66, 104, 255, 0.08), transparent 28%),
    linear-gradient(180deg, #090d16 0%, #0b1020 52%, #0a0f1a 100%);
  color: #f4f7ff;
  font-family:
    Inter, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui,
    -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.resume-shell::before {
  content: "";
  position: absolute;
  top: -180px;
  right: -120px;
  width: 420px;
  height: 420px;
  border-radius: 999px;
  background: rgba(66, 104, 255, 0.16);
  filter: blur(80px);
  pointer-events: none;
}

.resume-shell::after {
  content: "";
  position: absolute;
  bottom: -220px;
  left: -120px;
  width: 420px;
  height: 420px;
  border-radius: 999px;
  background: rgba(66, 104, 255, 0.1);
  filter: blur(100px);
  pointer-events: none;
}

.resume-app {
  position: relative;
  z-index: 1;
  max-width: none;
  margin: 0 auto;
  padding: 24px 12px 32px;
}

.topbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 20px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-mark {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  color: #ffffff;
  font-size: 15px;
  font-weight: 900;
  letter-spacing: -0.02em;
  background:
    linear-gradient(135deg, rgba(85, 116, 255, 1), rgba(85, 116, 255, 0.7));
  box-shadow: 0 12px 28px rgba(66, 104, 255, 0.32);
}

.brand-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.brand-name {
  margin: 0;
  font-size: 14px;
  font-weight: 800;
  color: #f7faff;
  line-height: 1;
}

.brand-sub {
  font-size: 12px;
  color: #8793ac;
  line-height: 1;
}

.brand-headline {
  margin: 0;
  color: var(--ink);
  flex: 1 1 520px;
  text-align: center;
  font-size: clamp(22px, 3.1vw, 38px);
  text-wrap: balance;
  font-weight: 600;
  line-height: 1.5;
}

.brand-headline span {
  color: var(--accent);
}

.status-dot {
  flex: none;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #059669;
}

.section-eyebrow,
.block-label {
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #6f90ff;
}

.upload-card,
.metric-card,
.workspace,
.left-panel,
.right-panel,
.summary-card,
.focus-card,
.info-card,
.rewrite-card,
.empty-card {
  backdrop-filter: blur(18px);
}

.upload-card {
  width: 100%;
  margin-bottom: 22px;
  padding: 22px;
  border-radius: 28px;
  background: rgba(14, 20, 34, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.07);
  box-shadow:
    0 16px 50px rgba(0, 0, 0, 0.28),
    inset 0 1px 0 rgba(255, 255, 255, 0.03);
}

.panel-title {
  margin: 0;
  font-size: 24px;
  font-weight: 900;
  letter-spacing: -0.04em;
  color: #f7fbff;
}

.panel-desc {
  margin: 4px 0 0;
  font-size: 14px;
  line-height: 1.7;
  color: #8e9ab1;
}

.upload-dropzone {
  position: relative;
  margin-top: 18px;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 22px;
  cursor: pointer;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid rgba(255, 255, 255, 0.07);
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    background 0.18s ease;
}

.upload-dropzone:hover {
  transform: translateY(-1px);
  border-color: rgba(111, 144, 255, 0.3);
  background: rgba(255, 255, 255, 0.05);
}

.file-input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  margin: 0;
  opacity: 0;
  cursor: pointer;
}

.file-input:disabled { cursor: not-allowed; }
.upload-dropzone:focus-within { outline: 2px solid var(--accent); outline-offset: 3px; }

.upload-icon {
  width: 40px;
  height: 40px;
  border-radius: 18px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  background: rgba(66, 104, 255, 0.14);
  border: 1px solid rgba(111, 144, 255, 0.28);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
}

.upload-icon span {
  color: #dbe4ff;
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0.06em;
}

.upload-meta {
  min-width: 0;
}

.upload-main-text {
  display: block;
  font-size: 15px;
  font-weight: 800;
  color: #f7fbff;
  overflow-wrap: anywhere;
}

.upload-sub-text {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.65;
  color: #8f9db7;
  overflow-wrap: anywhere;
}

.upload-select { color: var(--accent-dark); font-weight: 600; white-space: nowrap; }
.upload-actions { display: flex; justify-content: flex-end; margin-top: 14px; }

.primary-btn {
  max-width: 100%;
  height: 52px;
  padding: 0 16px;
  border: none;
  border-radius: 18px;
  cursor: pointer;
  font-size: 14px;
  font-weight: 900;
  letter-spacing: -0.01em;
  color: #ffffff;
  background: linear-gradient(180deg, #5f82ff 0%, #4d71f7 100%);
  box-shadow:
    0 14px 28px rgba(66, 104, 255, 0.22),
    inset 0 1px 0 rgba(255, 255, 255, 0.12);
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    opacity 0.18s ease;
}

.primary-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow:
    0 18px 34px rgba(66, 104, 255, 0.28),
    inset 0 1px 0 rgba(255, 255, 255, 0.12);
}

.primary-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.loading-ring {
  display: inline-block;
  width: 14px;
  height: 14px;
  margin-right: 8px;
  border: 2px solid rgba(255, 255, 255, 0.25);
  border-top-color: #ffffff;
  border-radius: 50%;
  vertical-align: -2px;
  animation: spin 0.9s linear infinite;
}

.feedback-area {
  position: relative;
}

.error {
  margin: 0;
  color: #ff9a9a;
  font-size: 13px;
  font-weight: 700;
  white-space: pre-wrap;
  line-height: 1.6;
}

.metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}

.metric-card {
  min-height: 118px;
  padding: 18px;
  border-radius: 24px;
  background: rgba(14, 20, 34, 0.66);
  border: 1px solid rgba(255, 255, 255, 0.06);
  box-shadow:
    0 14px 42px rgba(0, 0, 0, 0.24),
    inset 0 1px 0 rgba(255, 255, 255, 0.03);
}

.metric-label {
  font-size: 13px;
  font-weight: 700;
  color: #8995ac;
}

.metric-value {
  margin-top: 14px;
  font-size: 34px;
  line-height: 1;
  font-weight: 900;
  letter-spacing: -0.05em;
  color: #f7fbff;
}

.metric-value-name {
  font-size: 18px;
  line-height: 1.35;
  letter-spacing: -0.03em;
  word-break: break-word;
}

.workspace {
  padding: 20px;
  border-radius: 30px;
  background: rgba(14, 20, 34, 0.68);
  border: 1px solid rgba(255, 255, 255, 0.07);
  box-shadow:
    0 16px 50px rgba(0, 0, 0, 0.28),
    inset 0 1px 0 rgba(255, 255, 255, 0.03);
}

.workspace-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 18px;
}

.workspace-title {
  margin: 8px 0 0;
  font-size: 28px;
  line-height: 1.1;
  letter-spacing: -0.04em;
  font-weight: 900;
  color: #f7fbff;
}

.workspace-desc {
  margin: 10px 0 0;
  font-size: 14px;
  line-height: 1.75;
  color: #8f9db7;
}

.workspace-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.resume-meta {
  color: #8f9db7;
  font-size: 13px;
  font-weight: 700;
}

.ghost-btn {
  height: 40px;
  padding: 0 14px;
  border-radius: 999px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 800;
  color: #dce5f7;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    background 0.18s ease;
}

.ghost-btn:hover {
  transform: translateY(-1px);
  border-color: rgba(111, 144, 255, 0.28);
  background: rgba(255, 255, 255, 0.06);
}

.ghost-btn.active {
  color: #ffffff;
  background: rgba(66, 104, 255, 0.18);
  border-color: rgba(111, 144, 255, 0.34);
}

.workspace-grid {
  display: grid;
  grid-template-columns: minmax(230px, 32%) minmax(0, 1fr);
  gap: 16px;
  min-height: 660px;
}

.left-panel,
.right-panel {
  min-width: 0;
  padding: 16px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid rgba(255, 255, 255, 0.06);
}

.panel-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.panel-head-title {
  font-size: 15px;
  font-weight: 900;
  color: #f7fbff;
}

.panel-head-meta {
  font-size: 12px;
  font-weight: 700;
  color: #8390a8;
  white-space: nowrap;
}

.section-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 580px;
  overflow: auto;
  padding-right: 4px;
}

.section-list::-webkit-scrollbar,
.right-scroll::-webkit-scrollbar {
  width: 8px;
}

.section-list::-webkit-scrollbar-thumb,
.right-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.12);
}

.section-list::-webkit-scrollbar-track,
.right-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.section-item {
  padding: 14px;
  border-radius: 20px;
  cursor: pointer;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.05);
  transition:
    transform 0.16s ease,
    background 0.16s ease,
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.section-item:hover {
  transform: translateY(-1px);
  background: rgba(255, 255, 255, 0.045);
  border-color: rgba(255, 255, 255, 0.08);
}

.section-item.active {
  background:
    linear-gradient(180deg, rgba(66, 104, 255, 0.12), rgba(66, 104, 255, 0.06)),
    rgba(255, 255, 255, 0.04);
  border-color: rgba(111, 144, 255, 0.26);
  box-shadow:
    0 12px 28px rgba(66, 104, 255, 0.12),
    inset 0 1px 0 rgba(255, 255, 255, 0.04);
}

.section-item-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.section-item-left {
  display: flex;
  gap: 12px;
  min-width: 0;
}

.section-index {
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.05);
  color: #dce5f7;
  font-size: 12px;
  font-weight: 900;
}

.section-title-wrap {
  min-width: 0;
}

.section-name {
  font-size: 15px;
  font-weight: 900;
  line-height: 1.3;
  color: #f8fbff;
}

.section-brief {
  margin-top: 4px;
  font-size: 12px;
  font-weight: 700;
  color: #8593ac;
}

.tiny-btn,
.copy-btn {
  flex-shrink: 0;
  border: none;
  cursor: pointer;
  transition:
    transform 0.16s ease,
    opacity 0.16s ease,
    background 0.16s ease;
}

.tiny-btn {
  height: 30px;
  padding: 0 10px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 800;
  color: #dce5f7;
  background: rgba(255, 255, 255, 0.05);
}

.tiny-btn:hover {
  background: rgba(255, 255, 255, 0.08);
}

.section-content {
  margin-top: 12px;
  font-size: 13px;
  line-height: 1.75;
  color: #aebbd2;
  white-space: pre-wrap;
  word-break: break-word;
}

.clamp {
  display: -webkit-box;
  -webkit-line-clamp: 5;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.right-scroll {
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-height: 580px;
  overflow: auto;
  padding-right: 4px;
}

.summary-card,
.focus-card,
.info-card,
.rewrite-card,
.empty-card {
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  background: rgba(255, 255, 255, 0.035);
}

.summary-card {
  padding: 16px;
}

.summary-body {
  margin-top: 10px;
  font-size: 14px;
  line-height: 1.85;
  color: #d4deef;
  white-space: pre-wrap;
  word-break: break-word;
}

.focus-card {
  padding: 16px;
}

.focus-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
}

.focus-title {
  margin-top: 8px;
  font-size: 24px;
  line-height: 1.15;
  letter-spacing: -0.04em;
  font-weight: 900;
  color: #f8fbff;
  overflow-wrap: anywhere;
}

.copy-btn {
  height: 38px;
  padding: 0 14px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 900;
  color: #ffffff;
  background: rgba(66, 104, 255, 0.16);
  border: 1px solid rgba(111, 144, 255, 0.22);
}

.copy-btn:hover {
  transform: translateY(-1px);
  background: rgba(66, 104, 255, 0.22);
}

.focus-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.info-card {
  padding: 14px;
}

.info-card-problem {
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.035), rgba(255, 255, 255, 0.025));
}

.info-title {
  font-size: 14px;
  font-weight: 900;
  color: #f8fbff;
  margin-bottom: 10px;
}

.issue-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.issue-chip {
  padding: 8px 10px;
  border-radius: 999px;
  font-size: 12px;
  line-height: 1.35;
  font-weight: 800;
  color: #dce5f7;
  background: rgba(66, 104, 255, 0.12);
  border: 1px solid rgba(111, 144, 255, 0.18);
}

.recommend-list {
  margin: 0;
  padding-left: 18px;
  color: #d4deef;
}

.recommend-list li {
  margin-bottom: 8px;
  font-size: 13px;
  line-height: 1.75;
  font-weight: 700;
}

.rewrite-card {
  margin-top: 14px;
  padding: 14px;
}

.rewrite-body {
  padding: 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid rgba(255, 255, 255, 0.05);
  color: #e6edf9;
  font-size: 13px;
  line-height: 1.85;
  white-space: pre-wrap;
  word-break: break-word;
}

.empty-card {
  padding: 28px 20px;
  text-align: center;
}

.empty-title {
  font-size: 15px;
  font-weight: 900;
  color: #f8fbff;
}

.empty-desc {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.75;
  color: #8593ac;
}

.subtle-text {
  font-size: 13px;
  line-height: 1.7;
  color: #8593ac;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 1180px) {
  .metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .workspace { padding: 16px; }
  .workspace-grid { gap: 12px; }
  .left-panel, .right-panel { padding: 12px; }
  .panel-head { flex-wrap: wrap; }
  .focus-grid { grid-template-columns: 1fr; }
}

@media (max-width: 680px) {
  .workspace-grid { grid-template-columns: 1fr; min-height: 0; }
  .section-list, .right-scroll { max-height: none; }
}

@media (max-width: 760px) {
  .resume-app {
    padding: 18px 14px 28px;
  }

  .topbar,
  .workspace-head,
  .panel-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .workspace-actions {
    justify-content: flex-start;
  }

  .metrics {
    grid-template-columns: 1fr;
  }

  .focus-grid {
    grid-template-columns: 1fr;
  }

  .upload-card,
  .workspace,
  .left-panel,
  .right-panel {
    border-radius: 22px;
  }
}
</style>

<style scoped src="../workbench-theme.css"></style>

<style scoped>
.section-list.resume-paper {display:block;box-sizing:border-box;background:#fff;color:#172a40;min-height:540px;max-height:76vh;padding:clamp(16px,4vw,54px);box-shadow:0 2px 10px #17345224;border:1px solid #d1d7df;border-radius:1px}
.resume-paper .section-item {margin:0;padding:12px 8px;border:0;background:transparent;border-radius:2px;box-shadow:none}
.resume-paper .section-item.active {background:#deedff;box-shadow:inset 3px 0 #437cca}
.resume-paper .paper-heading {margin:0 0 6px;border-bottom:1px solid #98a8b8;font-size:16px;color:#17334f}
.resume-paper .section-content {white-space:pre-line;color:#243347;line-height:1.75}
</style>

<style scoped>
.browsing > .resume-app {padding-inline:clamp(4px, .7vw, 12px)}
.embedded, .embedded > .resume-app {display:contents}
.back-icon {display:grid;place-items:center;width:40px;height:40px;margin:0 0 8px;background:transparent;border:0;border-radius:8px;color:#344968;cursor:pointer}
.back-icon:hover,.back-icon:focus-visible {background:#dfebfc}
.back-icon span {width:13px;height:13px;border:solid currentColor;border-width:0 0 2px 2px;transform:rotate(45deg)}
.workspace .workspace-grid {grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);min-height:0;gap:12px}
.workspace .left-panel,.workspace .right-panel {height:690px;display:flex;flex-direction:column;min-height:0}
.workspace .resume-paper,.workspace .right-scroll {flex:1;min-height:0;max-height:none;overflow:auto}
.workspace .resume-paper {padding:clamp(12px,1.8vw,28px)}
.workspace .workspace-actions {justify-content:flex-start}
@media(max-width:700px){.workspace .workspace-grid{grid-template-columns:1fr}.workspace .left-panel,.workspace .right-panel{height:480px}}
</style>
