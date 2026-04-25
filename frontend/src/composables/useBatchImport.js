/**
 * 批量解析状态 composable（模块级单例 + sessionStorage 兜底）
 *
 * - 所有状态保存在模块闭包里，组件路由切换销毁/重建不会丢失进度
 * - 流式 fetch 的 ReadableStream 读取循环与组件生命周期解耦
 * - 状态会被持久化到 sessionStorage，即使 Vite HMR 重新加载模块也能恢复
 * - 真正的浏览器刷新会让 fetch 中断，但会恢复到已保存的 'done' 状态让用户看到已解析部分
 */

import { ref, computed, watch } from 'vue';
import { ElMessage } from 'element-plus';

const STORAGE_KEY = 'batchImport:snapshot:v1';

// ========== 状态（模块级） ==========
const stage = ref('idle'); // 'idle' | 'parsing' | 'done'
const importLoading = ref(false);
const importResults = ref([]);
const totalCount = ref(0);
const currentIndex = ref(0);
const currentRowNo = ref(0);
const currentPreview = ref('');
const okCount = ref(0);
const failCount = ref(0);
const startedAt = ref(0);
const finishedAt = ref(0);
const elapsedMs = ref(0);
const lastError = ref('');

let tickTimer = null;
let activeAbortController = null;
// 当前 module 实例内是否有正在跑的 fetch（用来判断重新 hydrate 后是否需要降级为 done）
let hasActiveStream = false;

// ========== 派生 ==========
const ringRadius = 72;
const ringCircumference = 2 * Math.PI * ringRadius;

const progressRatio = computed(() => {
  if (!totalCount.value) return 0;
  const done = okCount.value + failCount.value;
  if (done >= totalCount.value) return 1;
  const ratio = currentIndex.value > 0
    ? (done + 0.1) / totalCount.value
    : 0;
  return Math.min(1, Math.max(0, ratio));
});

const ringOffset = computed(
  () => ringCircumference * (1 - progressRatio.value),
);
const percentDisplay = computed(() => Math.round(progressRatio.value * 100));
const pendingCount = computed(() =>
  Math.max(0, totalCount.value - okCount.value - failCount.value),
);
const okRatio = computed(() =>
  totalCount.value ? (okCount.value / totalCount.value) * 100 : 0,
);
const failRatio = computed(() =>
  totalCount.value ? (failCount.value / totalCount.value) * 100 : 0,
);

const recentRows = computed(() =>
  importResults.value.slice(-6).slice().reverse(),
);

const elapsedDisplay = computed(() => {
  const sec = Math.max(0, Math.floor(elapsedMs.value / 1000));
  const mm = String(Math.floor(sec / 60)).padStart(2, '0');
  const ss = String(sec % 60).padStart(2, '0');
  return `${mm}:${ss}`;
});

// ========== sessionStorage 持久化 ==========
function snapshot() {
  let sessionUserId = null;
  try {
    const u = localStorage.getItem('auth_user');
    if (u) sessionUserId = JSON.parse(u).id;
  } catch (_) {
    /* ignore */
  }
  return {
    stage: stage.value,
    importResults: importResults.value,
    totalCount: totalCount.value,
    currentIndex: currentIndex.value,
    currentRowNo: currentRowNo.value,
    currentPreview: currentPreview.value,
    okCount: okCount.value,
    failCount: failCount.value,
    startedAt: startedAt.value,
    finishedAt: finishedAt.value,
    elapsedMs: elapsedMs.value,
    lastError: lastError.value,
    sessionUserId,
  };
}

function persist() {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot()));
  } catch (_) {
    /* ignore quota */
  }
}

function hydrate() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const data = JSON.parse(raw);
    if (!data || typeof data !== 'object') return;
    let currentUid = null;
    try {
      const u = localStorage.getItem('auth_user');
      if (u) currentUid = JSON.parse(u).id;
    } catch (_) {
      /* ignore */
    }
    // 换账号登录后 sessionStorage 仍保留上一用户的进度，需丢弃
    if (
      data.sessionUserId != null &&
      currentUid != null &&
      String(data.sessionUserId) !== String(currentUid)
    ) {
      resetAll();
      return;
    }
    stage.value = data.stage || 'idle';
    importResults.value = Array.isArray(data.importResults) ? data.importResults : [];
    totalCount.value = data.totalCount || 0;
    currentIndex.value = data.currentIndex || 0;
    currentRowNo.value = data.currentRowNo || 0;
    currentPreview.value = data.currentPreview || '';
    okCount.value = data.okCount || 0;
    failCount.value = data.failCount || 0;
    startedAt.value = data.startedAt || 0;
    finishedAt.value = data.finishedAt || 0;
    elapsedMs.value = data.elapsedMs || 0;
    lastError.value = data.lastError || '';

    // 如果恢复回来是 parsing 但当前 module 没有活跃的 fetch，说明是浏览器刷新或 HMR
    // 降级为 done，让用户看到已解析部分
    if (stage.value === 'parsing' && !hasActiveStream) {
      stage.value = 'done';
      if (!finishedAt.value) {
        finishedAt.value = Date.now();
      }
      if (startedAt.value && elapsedMs.value === 0) {
        elapsedMs.value = finishedAt.value - startedAt.value;
      }
      if (typeof window !== 'undefined' && importResults.value.length > 0) {
        // 不要在模块 load 时直接弹 toast，延后到下一个 tick 以免在登录前触发
        setTimeout(() => {
          ElMessage.info('检测到上次未完成的批量解析已中断，可查看已解析的部分');
        }, 400);
      }
    }
  } catch (_) {
    /* ignore malformed */
  }
}

// 模块加载时立即尝试恢复
hydrate();

// 任意状态变化都写回 sessionStorage（防抖一点点减少写入频率）
let persistTimer = null;
function schedulePersist() {
  if (persistTimer) return;
  persistTimer = setTimeout(() => {
    persistTimer = null;
    persist();
  }, 120);
}

watch(
  [
    stage,
    importResults,
    totalCount,
    currentIndex,
    currentRowNo,
    currentPreview,
    okCount,
    failCount,
    startedAt,
    finishedAt,
    elapsedMs,
  ],
  () => schedulePersist(),
  { deep: true },
);

// ========== 工具 ==========
function startTick() {
  stopTick();
  tickTimer = setInterval(() => {
    if (startedAt.value && stage.value === 'parsing') {
      elapsedMs.value = Date.now() - startedAt.value;
    }
  }, 250);
}

function stopTick() {
  if (tickTimer) {
    clearInterval(tickTimer);
    tickTimer = null;
  }
}

function resetAll() {
  stage.value = 'idle';
  importResults.value = [];
  totalCount.value = 0;
  currentIndex.value = 0;
  currentRowNo.value = 0;
  currentPreview.value = '';
  okCount.value = 0;
  failCount.value = 0;
  startedAt.value = 0;
  finishedAt.value = 0;
  elapsedMs.value = 0;
  lastError.value = '';
  stopTick();
  try {
    sessionStorage.removeItem(STORAGE_KEY);
  } catch (_) {
    /* ignore */
  }
}

/** 登出 / 重新登录时调用，清空模块级批量解析状态（避免换账号仍看到上一用户进度） */
export function resetBatchImportState() {
  resetAll();
}

function handleStreamEvent(ev) {
  if (!ev || !ev.event) return;
  switch (ev.event) {
    case 'start':
      totalCount.value = ev.total || 0;
      if (!ev.total) {
        ElMessage.warning('Excel 中未找到可解析的题目描述');
      }
      break;
    case 'row_start':
      currentIndex.value = ev.index || 0;
      currentRowNo.value = ev.row || 0;
      currentPreview.value = ev.preview || '';
      break;
    case 'row_done':
      importResults.value.push({
        row: ev.row,
        index: ev.index,
        status: ev.status,
        problemId: ev.problemId || '',
        title: ev.title || '',
        message: ev.message || '',
      });
      if (ev.status === 'ok') okCount.value += 1;
      else failCount.value += 1;
      break;
    case 'done':
      stage.value = 'done';
      finishedAt.value = Date.now();
      if (startedAt.value) {
        elapsedMs.value = finishedAt.value - startedAt.value;
      }
      stopTick();
      if ((ev.ok || 0) > 0) {
        ElMessage.success(`导入完成，成功解析 ${ev.ok} 道题目`);
      } else {
        ElMessage.warning('导入完成，但没有成功解析的题目');
      }
      break;
    case 'error':
      lastError.value = ev.message || '';
      ElMessage.error(ev.message || '解析过程中出错');
      break;
    default:
      break;
  }
}

/**
 * 启动一次批量解析。
 * 如果已经处于 parsing 态会直接拒绝（避免重入）。
 */
async function startImport(file, { onUnauthorized } = {}) {
  if (!file) return;
  if (stage.value === 'parsing' && hasActiveStream) {
    ElMessage.warning('当前还有批量解析在进行中，请等待完成');
    return;
  }

  resetAll();
  importLoading.value = true;
  stage.value = 'parsing';
  startedAt.value = Date.now();
  hasActiveStream = true;
  startTick();
  persist();

  const formData = new FormData();
  formData.append('file', file);
  const token = localStorage.getItem('auth_token') || '';

  activeAbortController = new AbortController();

  try {
    const resp = await fetch('/api/analyze-batch/stream', {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
      signal: activeAbortController.signal,
    });

    const contentType = resp.headers.get('content-type') || '';
    if (!resp.ok || !contentType.includes('ndjson')) {
      let msg = '批量解析失败';
      try {
        const j = await resp.json();
        msg = j.message || msg;
      } catch (_) {
        /* ignore */
      }
      if (resp.status === 401) {
        localStorage.removeItem('auth_token');
        localStorage.removeItem('auth_user');
        if (typeof onUnauthorized === 'function') onUnauthorized();
      }
      throw new Error(msg);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      // eslint-disable-next-line no-await-in-loop
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 1);
        if (!line) continue;
        try {
          handleStreamEvent(JSON.parse(line));
        } catch (e) {
          console.warn('解析 NDJSON 行失败:', e, line);
        }
      }
    }
    if (buffer.trim()) {
      try {
        handleStreamEvent(JSON.parse(buffer));
      } catch (_) {
        /* ignore */
      }
    }

    if (stage.value !== 'done') {
      // 兜底：流结束但没有 done 事件
      stage.value = 'done';
      finishedAt.value = Date.now();
      elapsedMs.value = finishedAt.value - (startedAt.value || finishedAt.value);
      stopTick();
    }
  } catch (err) {
    if (err && err.name === 'AbortError') {
      // 主动取消，不提示
    } else {
      console.error(err);
      ElMessage.error(err.message || '批量解析失败或网络错误');
    }
    stage.value = importResults.value.length > 0 ? 'done' : 'idle';
    finishedAt.value = Date.now();
    if (startedAt.value) {
      elapsedMs.value = finishedAt.value - startedAt.value;
    }
    stopTick();
  } finally {
    importLoading.value = false;
    activeAbortController = null;
    hasActiveStream = false;
    persist();
  }
}

function cancelImport() {
  if (activeAbortController) {
    try {
      activeAbortController.abort();
    } catch (_) {
      /* ignore */
    }
  }
}

export function useBatchImport() {
  return {
    // 状态
    stage,
    importLoading,
    importResults,
    totalCount,
    currentIndex,
    currentRowNo,
    currentPreview,
    okCount,
    failCount,
    startedAt,
    finishedAt,
    elapsedMs,
    lastError,

    // 派生
    ringRadius,
    ringCircumference,
    progressRatio,
    ringOffset,
    percentDisplay,
    pendingCount,
    okRatio,
    failRatio,
    recentRows,
    elapsedDisplay,

    // 方法
    startImport,
    cancelImport,
    resetAll,
  };
}
