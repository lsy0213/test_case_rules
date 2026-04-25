<template>
  <div class="app-container batch-page">
    <!-- 页头 -->
    <div class="batch-header">
      <div class="batch-header__title">
        <h2 class="batch-header__h2">
          批量解析新题
          <el-tag
            v-if="totalCount > 0"
            size="small"
            effect="light"
            class="batch-header__count"
          >
            共 {{ totalCount }} 题
          </el-tag>
          <el-tag
            v-if="stage === 'parsing'"
            size="small"
            type="warning"
            effect="light"
            class="batch-header__state batch-header__state--parsing"
          >
            <span class="batch-pulse-dot" />
            解析中 {{ currentIndex }} / {{ totalCount }}
          </el-tag>
          <el-tag
            v-if="stage === 'done'"
            size="small"
            type="success"
            effect="light"
            class="batch-header__state"
          >
            解析完成
          </el-tag>
        </h2>
        <p class="batch-header__sub">
          上传包含 <code>description</code>（必填）以及可选的 <code>name</code>、<code>subject</code>、
          <code>chapter</code>、<code>language</code>、<code>tags</code> 的 Excel，
          系统会逐题调用 NLP/LLM 解析并保存为草稿，实时回显进度。
          <span class="batch-header__tip">
            表头列名不区分大小写 / 前后空格，也支持中文别名（如「题目描述」「学科」「章节」「语言」「标签」）。
          </span>
        </p>
      </div>
      <div class="batch-header__actions" v-if="stage === 'done'">
        <el-button plain :icon="RefreshRight" @click="resetAll">
          再次导入
        </el-button>
        <el-button type="primary" :icon="Folder" @click="goToDrafts">
          进入我的草稿
        </el-button>
      </div>
    </div>

    <!-- 上传卡（idle） -->
    <transition name="batch-fade">
      <div
        v-if="stage === 'idle'"
        class="neon-card neon-card--batch batch-upload-card"
      >
        <div class="neon-card__border" aria-hidden="true" />
        <div class="neon-card__surface neon-card__surface--batch">
          <el-upload
            class="batch-upload"
            drag
            :http-request="handleBatchImport"
            :show-file-list="false"
            accept=".xlsx,.xls"
            :disabled="importLoading"
          >
            <div class="batch-upload__inner">
              <div class="batch-upload__icon" aria-hidden="true">
                <el-icon :size="40"><UploadFilled /></el-icon>
              </div>
              <div class="batch-upload__main">
                点击此处选择 Excel，或将文件拖拽到这里
              </div>
              <div class="batch-upload__sub">
                支持 .xlsx / .xls；仅老师和管理员可用
              </div>
            </div>
          </el-upload>

          <!-- 列说明 -->
          <div class="batch-cols">
            <div class="batch-cols__title">
              <el-icon><InfoFilled /></el-icon>
              表头字段说明
            </div>
            <div class="batch-cols__grid">
              <div class="batch-col">
                <span class="batch-col__name">name</span>
                <span class="batch-col__tag">可选</span>
                <span class="batch-col__desc">题目名称，优先写入题目标题（规则详情页可见）</span>
              </div>
              <div class="batch-col batch-col--required">
                <span class="batch-col__name">description</span>
                <span class="batch-col__tag">必填</span>
                <span class="batch-col__desc">题目完整描述，Markdown 文本即可</span>
              </div>
              <div class="batch-col">
                <span class="batch-col__name">subject</span>
                <span class="batch-col__tag">可选</span>
                <span class="batch-col__desc">学科，支持填学科 id / code / name</span>
              </div>
              <div class="batch-col">
                <span class="batch-col__name">chapter</span>
                <span class="batch-col__tag">可选</span>
                <span class="batch-col__desc">章节/知识点，支持填章节 id 或名称（重名建议配合 subject）</span>
              </div>
              <div class="batch-col">
                <span class="batch-col__name">language</span>
                <span class="batch-col__tag">可选</span>
                <span class="batch-col__desc">c / cpp / java / python，用于规则语言绑定</span>
              </div>
              <div class="batch-col">
                <span class="batch-col__name">tags</span>
                <span class="batch-col__tag">可选</span>
                <span class="batch-col__desc">多个标签用中英文逗号 / 分号 / 斜线分隔</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </transition>

    <!-- 进度卡（parsing） -->
    <transition name="batch-fade">
      <div
        v-if="stage === 'parsing'"
        class="neon-card neon-card--batch batch-progress-card"
      >
        <div class="neon-card__border" aria-hidden="true" />
        <div class="neon-card__surface neon-card__surface--batch batch-progress">
          <!-- 左：圆环 -->
          <div class="batch-ring" aria-hidden="true">
            <svg :width="ringSize" :height="ringSize" class="batch-ring__svg">
              <defs>
                <linearGradient id="batchRingGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stop-color="#78aaf2" />
                  <stop offset="55%" stop-color="#a8a4e6" />
                  <stop offset="100%" stop-color="#7bcbc0" />
                </linearGradient>
              </defs>
              <circle
                class="batch-ring__track"
                :cx="ringSize / 2"
                :cy="ringSize / 2"
                :r="ringRadius"
              />
              <circle
                class="batch-ring__indicator"
                :cx="ringSize / 2"
                :cy="ringSize / 2"
                :r="ringRadius"
                :stroke-dasharray="ringCircumference"
                :stroke-dashoffset="ringOffset"
                :transform="`rotate(-90 ${ringSize / 2} ${ringSize / 2})`"
              />
            </svg>
            <div class="batch-ring__center">
              <div class="batch-ring__percent">{{ percentDisplay }}%</div>
              <div class="batch-ring__count">
                <strong>{{ currentIndex }}</strong>
                <span class="batch-ring__slash">/</span>
                <span>{{ totalCount }}</span>
              </div>
            </div>
          </div>

          <!-- 右：文案 & 实时信息 -->
          <div class="batch-progress__main">
            <div class="batch-progress__head">
              <span class="batch-progress__label">
                正在解析中<span class="batch-dots"><i /><i /><i /></span>
              </span>
              <span class="batch-progress__hint">
                <el-icon><InfoFilled /></el-icon>
                可先查看已解析题目，返回仍会看到实时进度
              </span>
              <span class="batch-progress__timer">
                <el-icon><Timer /></el-icon>
                {{ elapsedDisplay }}
              </span>
            </div>

            <div class="batch-progress__current">
              <div class="batch-progress__current-row">
                <el-tag size="small" effect="dark" round class="batch-row-tag">
                  第 {{ currentIndex }} 题
                </el-tag>
                <span class="batch-mono batch-muted">Excel 行 #{{ currentRowNo || '—' }}</span>
              </div>
              <div class="batch-progress__preview">
                {{ currentPreview || '正在读取题面…' }}
              </div>
            </div>

            <div class="batch-progress__stats">
              <div class="batch-stat batch-stat--ok">
                <el-icon><CircleCheck /></el-icon>
                <div>
                  <div class="batch-stat__num">{{ okCount }}</div>
                  <div class="batch-stat__label">成功</div>
                </div>
              </div>
              <div class="batch-stat batch-stat--fail">
                <el-icon><CircleClose /></el-icon>
                <div>
                  <div class="batch-stat__num">{{ failCount }}</div>
                  <div class="batch-stat__label">失败</div>
                </div>
              </div>
              <div class="batch-stat batch-stat--pending">
                <el-icon><Clock /></el-icon>
                <div>
                  <div class="batch-stat__num">{{ pendingCount }}</div>
                  <div class="batch-stat__label">待解析</div>
                </div>
              </div>
            </div>
          </div>

          <!-- 右侧活动流 -->
          <div class="batch-feed">
            <div class="batch-feed__title">最近解析</div>
            <transition-group name="batch-feed-item" tag="div" class="batch-feed__list">
              <div
                v-for="row in recentRows"
                :key="`${row.row}-${row.index}`"
                class="batch-feed__item"
                :class="`batch-feed__item--${row.status}`"
              >
                <span class="batch-feed__bullet" />
                <span class="batch-feed__no">#{{ row.row }}</span>
                <span class="batch-feed__body">
                  {{ row.title || row.message || (row.status === 'ok' ? '已解析' : '解析失败') }}
                </span>
                <el-icon v-if="row.status === 'ok'" class="batch-feed__icon batch-feed__icon--ok">
                  <CircleCheck />
                </el-icon>
                <el-icon v-else class="batch-feed__icon batch-feed__icon--fail">
                  <CircleClose />
                </el-icon>
              </div>
            </transition-group>
            <div v-if="recentRows.length === 0" class="batch-feed__empty">
              等待第一条解析结果…
            </div>
          </div>
        </div>
      </div>
    </transition>

    <!-- 完成汇总条（done） -->
    <transition name="batch-fade">
      <div
        v-if="stage === 'done' && importResults.length > 0"
        class="batch-summary"
      >
        <div class="batch-summary__left">
          <div class="batch-summary__big">
            <span class="batch-summary__big-num">{{ okCount }}</span>
            <span class="batch-summary__big-unit">道成功</span>
          </div>
          <div class="batch-summary__meta">
            共 {{ totalCount }} 题 · 失败 {{ failCount }} 题 · 用时 {{ elapsedDisplay }}
          </div>
        </div>
        <div class="batch-summary__progress">
          <div class="batch-summary__bar">
            <span
              class="batch-summary__bar-ok"
              :style="{ width: okRatio + '%' }"
            />
            <span
              class="batch-summary__bar-fail"
              :style="{ width: failRatio + '%' }"
            />
          </div>
          <div class="batch-summary__legend">
            <span class="batch-summary__legend-item batch-summary__legend-item--ok">
              <i /> 成功 {{ okCount }}
            </span>
            <span class="batch-summary__legend-item batch-summary__legend-item--fail">
              <i /> 失败 {{ failCount }}
            </span>
          </div>
        </div>
      </div>
    </transition>

    <!-- 结果表格（parsing 实时 + done 最终） -->
    <div
      v-if="importResults.length > 0"
      class="neon-card neon-card--batch batch-results-card"
    >
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--batch batch-results">
        <div class="batch-results__head">
          <div class="batch-results__title">
            <span>解析结果</span>
            <el-tag size="small" effect="light" round class="batch-results__count">
              已出 {{ importResults.length }} / {{ totalCount }}
            </el-tag>
          </div>
          <div class="batch-results__actions" v-if="selectedRows.length">
            <span class="batch-results__selected">
              已选中 <strong>{{ selectedRows.length }}</strong> 条
            </span>
            <el-button
              type="primary"
              size="small"
              :loading="batchExporting"
              :icon="Download"
              @click="batchExport"
            >
              批量导出 JSON
            </el-button>
          </div>
        </div>

        <el-table
          :data="pagedImportResults"
          size="default"
          class="batch-table"
          row-key="row"
          @selection-change="handleSelectionChange"
        >
          <el-table-column type="selection" width="46" :reserve-selection="true" />
          <el-table-column prop="row" label="行号" width="80" align="center">
            <template #default="{ row }">
              <span class="batch-mono batch-muted">#{{ row.row }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="problemId" label="题目ID" width="100" align="center">
            <template #default="{ row }">
              <span v-if="row.problemId" class="batch-mono">#{{ row.problemId }}</span>
              <span v-else class="batch-muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="title" label="标题" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.title" class="batch-title">{{ row.title }}</span>
              <span v-else class="batch-muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100" align="center">
            <template #default="{ row }">
              <span
                class="batch-status"
                :class="`batch-status--${row.status}`"
              >
                <span class="batch-status__dot" />
                {{ row.status === 'ok' ? '成功' : '失败' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="message" label="说明" min-width="200" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.message" class="batch-message">{{ row.message }}</span>
              <span v-else class="batch-muted">—</span>
            </template>
          </el-table-column>
          <el-table-column
            label="操作"
            width="200"
            fixed="right"
            align="center"
          >
            <template #default="{ row }">
              <div class="batch-ops">
                <a
                  v-if="row.status === 'ok' && row.problemId && stage === 'parsing'"
                  :href="resolveDetailHref(row.problemId)"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="batch-link-btn batch-link-btn--primary"
                  :title="`在新窗口查看 #${row.problemId}`"
                >
                  <el-icon><View /></el-icon>
                  <span>查看</span>
                </a>
                <el-button
                  v-else-if="row.status === 'ok' && row.problemId"
                  type="primary"
                  size="small"
                  link
                  :icon="View"
                  @click="goToDetail(row.problemId)"
                >
                  查看
                </el-button>
                <el-button
                  v-if="row.status === 'ok' && row.problemId"
                  type="success"
                  size="small"
                  link
                  :icon="Download"
                  @click="exportRule(row.problemId)"
                >
                  JSON
                </el-button>
                <span
                  v-if="row.status !== 'ok'"
                  class="batch-muted"
                  style="font-size: 12px"
                >
                  —
                </span>
              </div>
            </template>
          </el-table-column>
        </el-table>

        <el-pagination
          v-if="importResults.length > pagination.pageSize"
          class="batch-pagination"
          background
          layout="total, prev, pager, next, sizes"
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 30, 50, 100]"
          :total="importResults.length"
        />
      </div>
    </div>

    <!-- 底部提示 -->
    <div class="batch-footer" v-if="stage !== 'parsing'">
      <el-icon><Promotion /></el-icon>
      导入成功的题目会出现在
      <el-link type="primary" :underline="false" @click="goToDrafts">「我的草稿」</el-link>
      列表中，可在那里查看规则详情并继续编辑。
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import {
  UploadFilled,
  InfoFilled,
  Timer,
  CircleCheck,
  CircleClose,
  Clock,
  View,
  Download,
  Folder,
  RefreshRight,
  Promotion,
} from '@element-plus/icons-vue';
import http from '@/api/http';
import { useBatchImport } from '@/composables/useBatchImport';

const router = useRouter();

// 所有批量解析状态都来自模块级单例，路由来回切换不会丢失进度
const {
  stage,
  importLoading,
  importResults,
  totalCount,
  currentIndex,
  currentRowNo,
  currentPreview,
  okCount,
  failCount,
  ringRadius,
  ringCircumference,
  ringOffset,
  percentDisplay,
  pendingCount,
  okRatio,
  failRatio,
  recentRows,
  elapsedDisplay,
  startImport,
  resetAll,
} = useBatchImport();

// SVG 尺寸（视图常量）
const ringSize = 168;

// 仅本地 UI 状态（可随路由销毁）
const selectedRows = ref([]);
const batchExporting = ref(false);
const pagination = ref({
  page: 1,
  pageSize: 10,
});

// 防误关 tab / 刷新：解析中提示用户
let beforeUnloadHandler = null;

onMounted(() => {
  // 进入页面时若处于 parsing 阶段且已经有不少结果，自动跳到最后一页，
  // 方便用户看到最新解析出的题目
  if (
    stage.value === 'parsing' &&
    importResults.value.length > pagination.value.pageSize
  ) {
    pagination.value.page = Math.max(
      1,
      Math.ceil(importResults.value.length / pagination.value.pageSize),
    );
  }

  beforeUnloadHandler = (e) => {
    if (stage.value === 'parsing') {
      e.preventDefault();
      e.returnValue = '批量解析仍在进行中，确认离开此页面吗？';
      return e.returnValue;
    }
    return undefined;
  };
  window.addEventListener('beforeunload', beforeUnloadHandler);
});

onBeforeUnmount(() => {
  if (beforeUnloadHandler) {
    window.removeEventListener('beforeunload', beforeUnloadHandler);
    beforeUnloadHandler = null;
  }
});

const pagedImportResults = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return importResults.value.slice(start, end);
});

// ========== 上传入口 ==========
async function handleBatchImport(options) {
  const file = options.file;
  if (!file) return;
  // 重新上传前清空本地选择
  selectedRows.value = [];
  pagination.value.page = 1;
  await startImport(file, {
    onUnauthorized: () => router.push({ name: 'login' }),
  });
}

// ========== 跳转 / 导出 / 选择 ==========
function goToDrafts() {
  router.push({ name: 'myDrafts' });
}

function resolveDetailHref(problemId) {
  if (!problemId) return '#';
  return router.resolve({ name: 'problemDetail', params: { id: problemId } }).href;
}

function goToDetail(problemId) {
  if (!problemId) return;
  // 非解析中：直接在当前 tab 打开
  router.push({ name: 'problemDetail', params: { id: problemId } });
}

function handleSelectionChange(rows) {
  selectedRows.value = rows || [];
}

async function exportRule(problemId) {
  try {
    const resp = await http.post(
      '/api/export',
      { problem_id: problemId, format: 'json' },
      { responseType: 'blob' },
    );
    const blob = resp.data;
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `problem_${problemId}_rule.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
    ElMessage.success('规则已导出');
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '导出失败或网络错误');
  }
}

async function batchExport() {
  if (!selectedRows.value.length) return;
  try {
    batchExporting.value = true;
    for (const row of selectedRows.value) {
      if (row.status === 'ok' && row.problemId) {
        // eslint-disable-next-line no-await-in-loop
        await exportRule(row.problemId);
      }
    }
  } finally {
    batchExporting.value = false;
  }
}
</script>

<style lang="scss" scoped>
.batch-page {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* ========== 页头 ========== */
.batch-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 4px 6px 16px;
  flex-wrap: wrap;
}

.batch-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.batch-header__h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
  flex-wrap: wrap;
}

.batch-header__count {
  font-weight: 500;
  border-color: rgba(120, 170, 242, 0.35);
  color: #5d90e0;
  background: rgba(195, 220, 248, 0.25);
}

.batch-header__state {
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.batch-header__state--parsing {
  border-color: rgba(245, 184, 148, 0.5);
  background: rgba(245, 184, 148, 0.18);
  color: #b97a3a;
}

.batch-pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #f5b894;
  box-shadow: 0 0 0 0 rgba(245, 184, 148, 0.7);
  animation: batch-pulse 1.3s ease-out infinite;
}

@keyframes batch-pulse {
  0% {
    box-shadow: 0 0 0 0 rgba(245, 184, 148, 0.6);
  }
  70% {
    box-shadow: 0 0 0 8px rgba(245, 184, 148, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(245, 184, 148, 0);
  }
}

.batch-header__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.6;

  code {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    padding: 1px 6px;
    margin: 0 2px;
    border-radius: 6px;
    background: rgba(195, 220, 248, 0.35);
    color: #3b5a80;
    font-size: 12px;
  }
}

.batch-header__tip {
  display: inline-block;
  margin-top: 4px;
  color: #93a3bb;
  font-size: 12px;
}

.batch-header__actions {
  display: flex;
  gap: 8px;
}

/* ========== 磨砂玻璃卡 ========== */
.neon-card--batch {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
  margin-bottom: 16px;
}

.neon-card--batch .neon-card__border {
  overflow: hidden;
  pointer-events: none;
  position: absolute;
  z-index: 0;
  inset: 0;
  border-radius: inherit;
  background-image: linear-gradient(
    145deg,
    hsl(210, 40%, 92%),
    hsl(210, 25%, 98%) 55%,
    hsl(210, 35%, 90%)
  );
}

.neon-card__surface--batch {
  position: relative;
  z-index: 1;
  margin: 1px;
  border-radius: calc(1rem - 1px);
  background-color: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  background-image:
    radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
    radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%);
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 0.95) inset,
    0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
    0 10px 28px rgba(48, 65, 86, 0.06);
}

/* ========== 上传区 ========== */
.batch-upload-card .neon-card__surface--batch {
  padding: 22px 24px 18px;
}

.batch-upload :deep(.el-upload) {
  width: 100%;
}

.batch-upload :deep(.el-upload-dragger) {
  width: 100%;
  border: 2px dashed rgba(120, 170, 242, 0.4);
  background: linear-gradient(
    135deg,
    rgba(195, 220, 248, 0.22),
    rgba(224, 229, 248, 0.2) 55%,
    rgba(213, 240, 235, 0.22)
  );
  border-radius: 14px;
  transition: all 0.25s ease;
  padding: 28px 18px;
}

.batch-upload :deep(.el-upload-dragger:hover) {
  border-color: rgba(120, 170, 242, 0.7);
  background: linear-gradient(
    135deg,
    rgba(195, 220, 248, 0.35),
    rgba(224, 229, 248, 0.3) 55%,
    rgba(213, 240, 235, 0.32)
  );
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(120, 170, 242, 0.2);
}

.batch-upload__inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  color: #3b5a80;
}

.batch-upload__icon {
  width: 64px;
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: linear-gradient(135deg, #78aaf2, #a8a4e6);
  color: #fff;
  box-shadow: 0 10px 24px rgba(120, 170, 242, 0.35);
  margin-bottom: 6px;
}

.batch-upload__main {
  font-size: 15px;
  font-weight: 600;
  color: #1f2937;
}

.batch-upload__sub {
  font-size: 12.5px;
  color: #7a869a;
}

/* 列说明 */
.batch-cols {
  margin-top: 18px;
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(120, 170, 242, 0.07);
  border: 1px dashed rgba(120, 170, 242, 0.3);
}

.batch-cols__title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #3b5a80;
  margin-bottom: 10px;
}

.batch-cols__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 10px;
}

.batch-col {
  display: grid;
  grid-template-columns: auto auto 1fr;
  column-gap: 8px;
  row-gap: 2px;
  align-items: center;
  padding: 8px 12px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid rgba(120, 170, 242, 0.22);
}

.batch-col__name {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12.5px;
  color: #1f2937;
  font-weight: 600;
}

.batch-col__tag {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(195, 220, 248, 0.45);
  color: #3b5a80;
}

.batch-col--required .batch-col__tag {
  background: rgba(245, 184, 148, 0.3);
  color: #b97a3a;
}

.batch-col__desc {
  grid-column: 1 / -1;
  font-size: 12px;
  color: #7a869a;
  line-height: 1.5;
}

/* ========== 进度区 ========== */
.batch-progress-card .neon-card__surface--batch {
  padding: 22px 22px 20px;
}

.batch-progress {
  display: grid;
  grid-template-columns: auto 1fr minmax(220px, 280px);
  gap: 24px;
  align-items: stretch;
}

.batch-ring {
  position: relative;
  width: 168px;
  height: 168px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.batch-ring__svg {
  transform: rotate(0);
  filter: drop-shadow(0 6px 16px rgba(120, 170, 242, 0.25));
}

.batch-ring__track {
  fill: none;
  stroke: rgba(195, 220, 248, 0.45);
  stroke-width: 10;
}

.batch-ring__indicator {
  fill: none;
  stroke: url(#batchRingGrad);
  stroke-width: 10;
  stroke-linecap: round;
  transition: stroke-dashoffset 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.batch-ring__center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
}

.batch-ring__percent {
  font-size: 30px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.5px;
  font-variant-numeric: tabular-nums;
  background: linear-gradient(135deg, #5d90e0, #a8a4e6 60%, #7bcbc0);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.batch-ring__count {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 13px;
  color: #5f6b7a;

  strong {
    color: #1f2937;
    font-weight: 700;
    margin-right: 2px;
  }

  .batch-ring__slash {
    margin: 0 2px;
    color: #b8c3d6;
  }
}

.batch-progress__main {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.batch-progress__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.batch-progress__label {
  font-size: 15px;
  font-weight: 700;
  color: #1f2937;
  display: inline-flex;
  align-items: center;
}

.batch-progress__hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #5f6b7a;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(123, 203, 192, 0.14);
  border: 1px solid rgba(123, 203, 192, 0.32);
  flex: 1;
  justify-content: center;
  margin: 0 8px;
}

.batch-progress__hint :deep(svg) {
  color: #3aa187;
}

@media (max-width: 960px) {
  .batch-progress__hint {
    display: none;
  }
}

.batch-dots {
  display: inline-flex;
  align-items: center;
  margin-left: 4px;
  gap: 3px;

  i {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: #78aaf2;
    opacity: 0.3;
    animation: batch-dot 1.2s ease-in-out infinite;
  }

  i:nth-child(2) {
    animation-delay: 0.2s;
  }

  i:nth-child(3) {
    animation-delay: 0.4s;
  }
}

@keyframes batch-dot {
  0%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  50% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

.batch-progress__timer {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 13px;
  color: #5f6b7a;
  background: rgba(195, 220, 248, 0.22);
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid rgba(120, 170, 242, 0.22);
}

.batch-progress__current {
  padding: 14px 16px;
  border-radius: 12px;
  background: linear-gradient(
    135deg,
    rgba(195, 220, 248, 0.3),
    rgba(224, 229, 248, 0.25) 60%,
    rgba(213, 240, 235, 0.3)
  );
  border: 1px solid rgba(120, 170, 242, 0.25);
  position: relative;
  overflow: hidden;
}

.batch-progress__current::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 40%;
  height: 100%;
  background: linear-gradient(
    100deg,
    transparent 0%,
    rgba(255, 255, 255, 0.5) 50%,
    transparent 100%
  );
  animation: batch-shimmer 2.6s ease-in-out infinite;
}

@keyframes batch-shimmer {
  0% {
    left: -100%;
  }
  100% {
    left: 140%;
  }
}

.batch-progress__current-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
  position: relative;
  z-index: 1;
}

.batch-row-tag {
  font-weight: 600;
  background: linear-gradient(135deg, #78aaf2, #a8a4e6) !important;
  border: none !important;
  color: #fff !important;
}

.batch-progress__preview {
  font-size: 13px;
  color: #3b4a60;
  line-height: 1.55;
  max-width: 100%;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  position: relative;
  z-index: 1;
}

.batch-progress__stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.batch-stat {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid rgba(120, 170, 242, 0.18);
}

.batch-stat :deep(svg) {
  width: 22px;
  height: 22px;
}

.batch-stat__num {
  font-size: 18px;
  font-weight: 700;
  color: #1f2937;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.batch-stat__label {
  font-size: 11.5px;
  color: #7a869a;
  margin-top: 1px;
}

.batch-stat--ok :deep(svg) {
  color: #7bcbc0;
}

.batch-stat--fail :deep(svg) {
  color: #f5b894;
}

.batch-stat--pending :deep(svg) {
  color: #a8a4e6;
}

/* 活动流 */
.batch-feed {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(195, 220, 248, 0.12);
  border: 1px solid rgba(120, 170, 242, 0.2);
  min-width: 0;
  max-height: 260px;
  overflow: hidden;
}

.batch-feed__title {
  font-size: 12.5px;
  font-weight: 600;
  color: #3b5a80;
  letter-spacing: 0.4px;
  text-transform: uppercase;
}

.batch-feed__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  overflow-y: auto;
  padding-right: 2px;
}

.batch-feed__list::-webkit-scrollbar {
  width: 6px;
}
.batch-feed__list::-webkit-scrollbar-thumb {
  background: rgba(120, 170, 242, 0.4);
  border-radius: 3px;
}

.batch-feed__item {
  display: grid;
  grid-template-columns: auto auto 1fr auto;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid rgba(120, 170, 242, 0.15);
  font-size: 12.5px;
  color: #3b4a60;
  min-width: 0;
}

.batch-feed__item--ok {
  border-left: 3px solid #7bcbc0;
}

.batch-feed__item--error {
  border-left: 3px solid #f5b894;
}

.batch-feed__bullet {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.5;
}

.batch-feed__no {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 11.5px;
  color: #7a869a;
}

.batch-feed__body {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}

.batch-feed__icon--ok {
  color: #7bcbc0;
}

.batch-feed__icon--fail {
  color: #f5b894;
}

.batch-feed__empty {
  font-size: 12.5px;
  color: #7a869a;
  font-style: italic;
  padding: 6px 4px;
}

.batch-feed-item-enter-active,
.batch-feed-item-leave-active {
  transition: opacity 0.35s ease, transform 0.35s ease;
}
.batch-feed-item-enter-from {
  opacity: 0;
  transform: translateY(-6px);
}
.batch-feed-item-leave-to {
  opacity: 0;
  transform: translateX(10px);
}

/* ========== 完成汇总 ========== */
.batch-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 14px 20px;
  margin-bottom: 16px;
  border-radius: 14px;
  background: linear-gradient(
    135deg,
    rgba(123, 203, 192, 0.22),
    rgba(120, 170, 242, 0.18) 55%,
    rgba(168, 164, 230, 0.2)
  );
  border: 1px solid rgba(120, 170, 242, 0.3);
  box-shadow: 0 10px 24px rgba(120, 170, 242, 0.14);
  flex-wrap: wrap;
}

.batch-summary__left {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.batch-summary__big {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.batch-summary__big-num {
  font-size: 30px;
  font-weight: 700;
  color: #1f2937;
  font-variant-numeric: tabular-nums;
  background: linear-gradient(135deg, #5d90e0, #7bcbc0);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.batch-summary__big-unit {
  font-size: 14px;
  color: #3b5a80;
  font-weight: 600;
}

.batch-summary__meta {
  font-size: 12.5px;
  color: #5f6b7a;
}

.batch-summary__progress {
  flex: 1;
  max-width: 420px;
  min-width: 260px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.batch-summary__bar {
  display: flex;
  width: 100%;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  background: rgba(255, 255, 255, 0.55);
  border: 1px solid rgba(120, 170, 242, 0.2);
}

.batch-summary__bar-ok {
  background: linear-gradient(90deg, #7bcbc0, #9dd7c4);
  transition: width 0.6s ease;
}

.batch-summary__bar-fail {
  background: linear-gradient(90deg, #f5b894, #f3a579);
  transition: width 0.6s ease;
}

.batch-summary__legend {
  display: flex;
  gap: 14px;
  font-size: 12px;
  color: #5f6b7a;
}

.batch-summary__legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;

  i {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
}

.batch-summary__legend-item--ok i {
  background: #7bcbc0;
}
.batch-summary__legend-item--fail i {
  background: #f5b894;
}

/* ========== 结果表格 ========== */
.batch-results-card .neon-card__surface--batch {
  padding: 16px 14px 10px;
}

.batch-results__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 2px 6px 12px;
  flex-wrap: wrap;
}

.batch-results__title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 15px;
  font-weight: 700;
  color: #1f2937;
}

.batch-results__count {
  background: rgba(195, 220, 248, 0.3);
  border-color: rgba(120, 170, 242, 0.35);
  color: #3b5a80;
  font-weight: 500;
}

.batch-results__actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.batch-results__selected {
  font-size: 13px;
  color: #3b5a80;

  strong {
    color: #1f6feb;
    margin: 0 2px;
    font-weight: 700;
  }
}

.batch-table {
  background: transparent;
}

.batch-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.batch-table :deep(th.el-table__cell) {
  background: transparent !important;
  color: #5f6b7a;
  font-weight: 600;
  font-size: 12px;
  letter-spacing: 0.4px;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(120, 170, 242, 0.18);
}

.batch-table :deep(td.el-table__cell) {
  background: transparent !important;
  border-bottom: 1px dashed rgba(120, 170, 242, 0.12);
}

.batch-table :deep(.el-table__body tr:hover > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.22) !important;
}

/* 固定操作列完全不透明，避免与滚动内容叠色 */
.batch-table :deep(.el-table__fixed-right),
.batch-table :deep(.el-table__fixed) {
  background-color: #ffffff !important;
  background-image:
    radial-gradient(at 100% 0%, hsla(210, 100%, 99%, 0.95) 0%, transparent 60%),
    radial-gradient(at 0% 100%, hsla(210, 80%, 97%, 0.6) 0%, transparent 55%) !important;
}
.batch-table :deep(.el-table__fixed-right::before),
.batch-table :deep(.el-table__fixed::before) {
  display: none;
}
.batch-table :deep(.el-table__fixed-right) {
  box-shadow: -8px 0 16px -8px rgba(48, 65, 86, 0.12);
}
.batch-table :deep(.el-table__fixed-right .el-table__cell) {
  background: transparent !important;
}
.batch-table :deep(.el-table__fixed-right .el-table__row:hover > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.22) !important;
}

.batch-mono {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12.5px;
  color: #1f2937;
}

.batch-muted {
  color: #9aa5b4;
}

.batch-title {
  font-size: 13px;
  font-weight: 500;
  color: #1f2937;
}

.batch-message {
  font-size: 12.5px;
  color: #5f6b7a;
}

.batch-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
}

.batch-status__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.batch-status--ok {
  color: #3aa187;
  background: rgba(123, 203, 192, 0.18);
  border: 1px solid rgba(123, 203, 192, 0.35);
}

.batch-status--error {
  color: #b97a3a;
  background: rgba(245, 184, 148, 0.18);
  border: 1px solid rgba(245, 184, 148, 0.35);
}

.batch-ops {
  display: flex;
  justify-content: center;
  gap: 2px;
  flex-wrap: wrap;
}

/* 原生 <a> 按钮，样式对齐 el-button link small */
.batch-link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  font-size: 12px;
  line-height: 1;
  border-radius: 6px;
  text-decoration: none;
  transition: color 0.18s ease, background 0.18s ease, transform 0.18s ease;
  cursor: pointer;

  .el-icon {
    font-size: 14px;
  }

  &:hover {
    transform: translateY(-1px);
    text-decoration: none;
  }
}

.batch-link-btn--primary {
  color: var(--el-color-primary);

  &:hover {
    color: var(--el-color-primary-light-3);
    background: rgba(64, 158, 255, 0.08);
  }

  &:active {
    color: var(--el-color-primary-dark-2);
  }
}

.batch-pagination {
  padding: 10px 4px 6px;
  justify-content: flex-end;
}

/* ========== 底部提示 ========== */
.batch-footer {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;
  padding: 8px 12px;
  margin-top: 4px;
  border-radius: 10px;
  background: rgba(195, 220, 248, 0.16);
  border: 1px dashed rgba(120, 170, 242, 0.25);
}

/* ========== transition ========== */
.batch-fade-enter-active,
.batch-fade-leave-active {
  transition: opacity 0.3s ease, transform 0.3s ease;
}
.batch-fade-enter-from,
.batch-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ========== 响应式 ========== */
@media (max-width: 960px) {
  .batch-progress {
    grid-template-columns: auto 1fr;
  }
  .batch-feed {
    grid-column: 1 / -1;
    max-height: 200px;
  }
}

@media (max-width: 640px) {
  .batch-progress {
    grid-template-columns: 1fr;
  }
  .batch-ring {
    margin: 0 auto;
  }
  .batch-progress__stats {
    grid-template-columns: repeat(3, 1fr);
  }
  .batch-summary {
    flex-direction: column;
    align-items: stretch;
  }
  .batch-summary__progress {
    max-width: 100%;
  }
}
</style>
