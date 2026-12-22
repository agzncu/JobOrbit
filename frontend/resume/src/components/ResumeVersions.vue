<template>
<div v-if="!page && resumeId" class="version-actions save">
      <button v-if="!showSave" ref="saveButton" class="primary-btn" :disabled="!writable || busy || loading"
        @click="showSave = true">保存本次记录</button>
      <form v-else class="version-actions" @submit.prevent="save">
        <label>分类 <input v-model.trim="folderName" list="resume-folders" maxlength="80"
          placeholder="例如 数据分析师" required /></label>
        <datalist id="resume-folders">
          <option v-for="folder in groups.keys()" :key="folder" :value="folder" />
        </datalist>
        <button class="primary-btn" :disabled="!writable || busy || loading || !folderName">保存</button>
        <button type="button" class="ghost-btn" :disabled="busy" @click="showSave = false">暂不保存</button>
      </form>

</div>
<section v-if="page !== 'detail'" class="version-panel">
<header class="version-actions"><h2>{{ page === 'compare' ? '简历对比' : page ? '历史版本' : '版本管理' }}</h2>
</header>
<div v-if="!page" class="version-actions version-links">
  <small>每个分类最多保存 3 份。</small>
  <button class="primary-btn" @click="navigate('history')">查看历史版本</button>
  <div class="configuration-return">
    <button class="primary-btn" aria-describedby="configuration-return-hint" @click="emit('configuration')">返回配置页面</button>
    <small id="configuration-return-hint">继续完成简历版本、岗位关键词和行业范围配置。</small>
  </div>
</div>
<template v-if="page === 'history'">
<div class="version-actions save"><button :disabled="busy" @click="multi = !multi; selected = []">{{multi ? '取消多选' : '多选'}}</button>
<button v-if="selected.length === 1" :disabled="busy" @click="open(selected[0])">查看简历</button>
<button v-if="selected.length === 2" :disabled="busy" @click="compare(ordered[0],ordered[1])">对比</button></div>
<p class="multi-hint">多选可查看、对比简历，最多选择同一分类的两份<span v-if="multi">（{{selected.length}}/2）</span>。</p>
<p v-if="!groups.size">暂无历史版本</p>
<section v-for="[folder,versions] in groups" :key="folder"><h3>{{folder}}（{{versions.length}}/3）</h3>
<div v-for="(v,i) in versions" :key="v.resumeId" class="version-actions row">
<button :disabled="busy || (multi && blocked(v))" @click="pick(v)">{{multi ? (chosen(v) ? '☑' : '☐') : i+1}}　{{v.filename}}</button>
<small>检测时间 {{new Date(v.detectedAt).toLocaleString()}}</small>
<span v-if="internApplied(v)" class="applied">已应用到实习</span>
<button v-else class="apply-btn" :disabled="busy" @click="apply(v, 'intern')">应用到实习</button>
<span v-if="applications?.autumnId === v.resumeId" class="applied">已应用到秋招</span>
<button v-else class="apply-btn" :disabled="busy" @click="apply(v, 'autumn')">应用到秋招</button>
<button v-if="!multi" class="delete-btn" :disabled="busy || !writable" @click="remove(v)">删除</button></div></section>
</template>
<div v-if="page === 'compare' && comparison" class="papers">
<article v-for="(side,i) in ['removed','added']" :key="side"><h3>{{i ? '新版' : '旧版'}} · {{names[i]}}</h3>
<div v-for="(line,n) in comparison.diff.lines.filter(l => l.kind === 'equal' || l.kind === side)" :key="n" :class="line.kind">{{line.text}}</div></article>
</div>
<p v-if="error" role="alert">{{error}} <button @click="refresh">刷新列表</button></p><p v-if="notice" role="status">{{notice}}</p>
</section>

</template>
<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { compareVersions, listVersions, readVersionApplications, updateVersion } from "../api/client";
import type { Assessment, SavedVersion, VersionDiff } from "../types";


const props = defineProps<{resumeId: string | null; writable: boolean; loading: boolean; assessment: Assessment | null}>();
const emit = defineEmits<{open: [id: string]; page: [name: string]; configuration: []; saved: [folder: string, previousId?: string]}>();
const rows = ref<SavedVersion[]>([]);
const applications = ref<Awaited<ReturnType<typeof readVersionApplications>>>();
const busy = ref(false);
const showSave = ref(false);
const saveButton = ref<HTMLElement | null>(null);
const folderName = ref("");
const error = ref("");
const notice = ref("");
const comparison = ref<{label: string; diff: VersionDiff} | null>(null);
const groups = computed(() => {
  const result = new Map<string, SavedVersion[]>();
  for (const row of rows.value) {
    if (!result.has(row.folder)) result.set(row.folder, []);
    result.get(row.folder)!.push(row);
  }
  return result;
});

const page = ref("");
const multi = ref(false);
const selected = ref<SavedVersion[]>([]);
function apply(version: SavedVersion, scope: string) {
  const data = {type: "recruitops:apply-version", folder: version.folder, id: version.resumeId, scope};
  if (parent !== window) parent.postMessage(data, location.origin);
  else {
    sessionStorage.setItem("recruitops.pendingVersion", JSON.stringify(data));
    location.assign("/?view=configuration");
  }
}
function navigate(name: string) {
  page.value = name;
  emit("page", name);
  multi.value = false;
  selected.value = [];
  window.scrollTo(0,0);
  if (name === "history") void refreshApplications();
}
function back() { navigate(page.value === "history" ? "" : "history"); }
const saved = computed(() => rows.value.some(row => row.resumeId === props.resumeId));
function startSave() {
  saveButton.value?.scrollIntoView({block: "center"});
  showSave.value = true;
}
async function refreshApplications() {
  try { applications.value = await readVersionApplications(); }
  catch { applications.value = undefined; }
}
function internApplied(version: SavedVersion) {
  return applications.value?.internships.some(row => row.resumeId === version.resumeId && row.folder === version.folder);
}
defineExpose({back, busy, saved, startSave, refreshApplications});
function chosen(v: SavedVersion) { return selected.value.some(r => r.folder === v.folder && r.resumeId === v.resumeId); }
function blocked(v: SavedVersion) {
  return !chosen(v) && selected.value.length > 0 && (selected.value[0].folder !== v.folder || selected.value.length === 2);
}
function open(v: SavedVersion) { navigate("detail"); emit("open", v.resumeId); }
function pick(v: SavedVersion) {
  if (!multi.value) { open(v); return; }
  if (blocked(v)) return;
  selected.value = chosen(v) ? selected.value.filter(r => r.resumeId !== v.resumeId) : [...selected.value,v];
}
const ordered = computed(() => [...selected.value].sort((a,b) => Date.parse(a.detectedAt)-Date.parse(b.detectedAt)));
const names = ref<string[]>([]);

async function run(action: () => Promise<void>) {
  busy.value = true;
  error.value = "";
  notice.value = "";
  try { await action(); }
  catch (e) { error.value = e instanceof Error ? e.message : "操作失败，请重试。"; }
  finally { busy.value = false; }
}

function refresh() {
  return run(async () => {
    rows.value = await listVersions();
  });
}

function save() {
  const id = props.resumeId;
  const folder = folderName.value;
  if (!id || !folder || !props.writable || props.loading || busy.value) return;
  return run(async () => {
    await updateVersion("save", folder, id);
    showSave.value = false;
    rows.value = await listVersions();
    notice.value = `已保存到「${folder}」。`;
    const current = rows.value.find(row => row.resumeId === id && row.folder === folder);
    const previous = current && (groups.value.get(folder) || [])
      .filter(row => row.overallScore !== null && Date.parse(row.detectedAt) < Date.parse(current.detectedAt))
      .sort((a, b) => b.detectedAt.localeCompare(a.detectedAt))[0];
    emit("saved", folder, previous?.resumeId);
  });
}

function remove(version: SavedVersion) {
  if (!window.confirm(`从「${version.folder}」删除「${version.filename}」版本？`)) return;
  return run(async () => {
    await updateVersion("delete", version.folder, version.resumeId);
    comparison.value = null;
    rows.value = await listVersions();
    notice.value = "已删除版本。";
  });
}

function compare(older: SavedVersion, newer: SavedVersion) {
  return run(async () => {
    comparison.value = null;
    const diff = await compareVersions(older.folder, older.resumeId, newer.resumeId);
    names.value = [older.filename,newer.filename];
    navigate("compare");
    comparison.value = {label: `${older.filename}（旧） → ${newer.filename}（新）`, diff};
  });
}

onMounted(refresh);
watch(() => props.resumeId, () => { showSave.value = false; });
watch(() => props.assessment, assessment => {
  if (!assessment) return;
  for (const row of rows.value) {
    if (row.resumeId === props.resumeId) row.overallScore = assessment.overall_score;
  }
});
</script>

<style scoped>
.version-panel { margin-top: 20px; padding: 18px; border: 1px solid #a9bbd2; border-radius: 14px; overflow-wrap: anywhere; }
.version-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin: 8px 0; }
input { max-width: 100%; padding: 8px; border: 1px solid #a9bbd2; border-radius: 6px; }
summary { cursor: pointer; padding: 6px 0; }
.comparison { margin-top: 16px; }
.diff { max-height: 28rem; overflow: auto; background: #f3f6fa; color: #26354b; padding: 10px; white-space: pre-wrap; font-family: monospace; }
.removed { background: #ffe4e7; color: #802535; }
.added { background: #d9f8e5; color: #155a33; }
.save {justify-content:flex-end}
.row {border-bottom:1px solid #dbe3ec;padding:10px 0}
.row button:first-child {flex:1;text-align:left}
button:not(.primary-btn) {cursor:pointer;border:1px solid #a9bbd2;border-radius:7px;padding:7px 12px;background:white;color:#203958}
.primary-btn { min-height: 40px; padding: 0 16px; border: 0; border-radius: 8px; background: var(--accent, #204bd8); color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
.primary-btn:hover:not(:disabled) { background: var(--accent-dark, #173eb8); }
button.apply-btn { background:#e8f1ff; border-color:#b6d0fb; color:#174597; }
button.apply-btn:hover:not(:disabled) { background:#dceaff; }
button.delete-btn { background:#fff0f0; border-color:#f3b6b6; color:#b42324; }
button.delete-btn:hover:not(:disabled) { background:#ffe0e0; }
.multi-hint { margin: 4px 0 12px; color: #526983; }
.version-links { align-items: flex-start; }
.version-links > small { padding-top: 11px; }
.configuration-return { display: grid; justify-items: start; gap: 5px; }
.configuration-return small { color: #526983; }
button:disabled {opacity:.6;cursor:default}
.papers {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.papers article {background:white;box-sizing:border-box;min-height:620px;padding:clamp(12px,3vw,40px);border:1px solid #dbe3ec;box-shadow:0 2px 10px #17345224;white-space:pre-wrap;line-height:1.7}
.applied {display:inline-flex;align-items:center;gap:8px;padding:6px 12px;border-radius:8px;border:1px solid #9ae4ce;background:#e9faf4;color:#00785b;font-weight:600}
.applied::before {content:"";width:8px;height:8px;border-radius:50%;background:#009b74}
.papers article {padding-inline:clamp(12px,1.5vw,24px)}
</style>
