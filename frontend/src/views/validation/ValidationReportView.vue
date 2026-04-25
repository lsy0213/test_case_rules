<template>
  <div class="app-container vr-page">
    <!-- ============ Hero ============ -->
    <div class="neon-card vr-hero">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface vr-hero__surface">
        <div class="vr-hero__topbar">
          <div class="vr-hero__breadcrumb">
            <el-icon class="vr-hero__crumb-icon"><Document /></el-icon>
            <span>校验报告</span>
          </div>
          <div class="vr-hero__actions">
            <el-button plain :icon="Refresh" size="small" :loading="loading" @click="loadDetail">
              刷新
            </el-button>
            <el-button type="primary" plain :icon="Back" size="small" @click="goBack">
              返回列表
            </el-button>
          </div>
        </div>

        <h1 class="vr-hero__title">
          <el-icon class="vr-hero__title-icon"><DocumentChecked /></el-icon>
          校验报告
          <span v-if="validationId" class="vr-hero__id">#{{ validationId }}</span>
        </h1>
        <p class="vr-hero__sub">
          查看单次校验的<strong>状态、得分、摘要与建议</strong>；相似度校验会列出与当前题相近的题目。
        </p>
      </div>
    </div>

    <!-- ============ 主内容 ============ -->
    <div class="neon-card vr-main">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface vr-main__surface">
        <el-skeleton v-if="loading" :rows="8" animated class="vr-skeleton" />

        <div v-else-if="!detail" class="vr-empty">
          <el-empty description="未找到该校验记录" :image-size="90">
            <el-button type="primary" plain :icon="Back" @click="goBack">返回校验记录</el-button>
          </el-empty>
        </div>

        <template v-else>
          <!-- 元信息 -->
          <div class="vr-meta">
            <div
              v-if="detail.problem_id"
              class="vr-meta__chip vr-meta__chip--pid"
              role="button"
              tabindex="0"
              @click="goToProblem(detail.problem_id)"
              @keydown.enter="goToProblem(detail.problem_id)"
            >
              <el-icon><Link /></el-icon>
              题目 #{{ detail.problem_id }}
            </div>
            <span
              class="vr-vtype"
              :class="`vr-vtype--${detail.validation_type || 'other'}`"
            >
              <span class="vr-vtype__dot" />
              {{ validationTypeLabel(detail.validation_type) }}
            </span>
            <span class="vr-status" :class="`vr-status--${detail.status || 'unknown'}`">
              <span class="vr-status__dot" />
              {{ statusLabel(detail.status) }}
            </span>
            <div class="vr-meta__score">
              <span class="vr-meta__score-label">得分</span>
              <span class="vr-meta__score-num" :class="scoreClass(detail.score)">
                {{ formatScore(detail.score) }}
              </span>
              <div class="vr-meta__score-bar">
                <div
                  class="vr-meta__score-fill"
                  :class="scoreClass(detail.score)"
                  :style="{ width: `${clampPct(detail.score)}%` }"
                />
              </div>
            </div>
            <div class="vr-meta__time">
              <el-icon><Clock /></el-icon>
              {{ formatTime(detail.validated_at) }}
            </div>
          </div>

          <!-- 结果摘要 -->
          <section class="vr-section">
            <h2 class="vr-section__title">
              <el-icon><ChatLineRound /></el-icon>
              结果摘要
            </h2>
            <div class="vr-summary-card">
              {{ detail.result_summary || '（无摘要）' }}
            </div>
          </section>

          <!-- 校验详情（结构化 JSON） -->
          <section v-if="hasResultDetails" class="vr-section">
            <div class="vr-section__bar">
              <h2 class="vr-section__title vr-section__title--inline">
                <el-icon><Cpu /></el-icon>
                校验详情
              </h2>
              <el-button size="small" :icon="CopyDocument" @click="copyText(stringifyJson(detail.result_details))">
                复制
              </el-button>
            </div>
            <pre class="vr-json">{{ stringifyJson(detail.result_details) }}</pre>
          </section>

          <!-- 改进建议 -->
          <section v-if="detail.suggestions" class="vr-section">
            <div class="vr-section__bar">
              <h2 class="vr-section__title vr-section__title--inline">
                <el-icon><MagicStick /></el-icon>
                改进建议
              </h2>
              <el-button size="small" :icon="CopyDocument" @click="copyText(stringifyJson(detail.suggestions))">
                复制
              </el-button>
            </div>
            <pre class="vr-json">{{ stringifyJson(detail.suggestions) }}</pre>
          </section>

          <!-- 相似题目 -->
          <section v-if="detail.validation_type === 'similarity'" class="vr-section vr-section--flush">
            <h2 class="vr-section__title">
              <el-icon><Connection /></el-icon>
              相似题目
            </h2>
            <div v-if="similarLoading" class="vr-muted">正在加载相似题目…</div>
            <template v-else>
              <el-empty
                v-if="similarProblems.length === 0"
                description="暂无相似题目记录"
                :image-size="72"
                class="vr-sim-empty"
              />
              <el-table
                v-else
                :data="similarProblems"
                size="default"
                class="vr-table"
                :header-cell-style="{
                  background: 'rgba(236, 243, 253, 0.6)',
                  color: '#3b4e66',
                  fontWeight: 600,
                }"
                stripe
                row-key="other_problem_id"
              >
                <el-table-column label="题目" min-width="220" header-align="left" align="left">
                  <template #default="{ row }">
                    <div class="vr-sim-title">
                      <span
                        class="vr-pid"
                        @click="goToProblem(row.other_problem_id)"
                      >
                        <el-icon class="vr-pid__icon"><Link /></el-icon>
                        #{{ row.other_problem_id }}
                      </span>
                      <span class="vr-sim-title__text">{{ row.other_title || '—' }}</span>
                    </div>
                  </template>
                </el-table-column>
                <el-table-column label="类型" min-width="120" header-align="center" align="center">
                  <template #default="{ row }">
                    <span class="vr-sim-type">
                      {{ row.similarity_type === 'structure' ? '结构' : (row.similarity_type || '—') }}
                    </span>
                  </template>
                </el-table-column>
                <el-table-column label="相似度" min-width="130" header-align="center" align="center">
                  <template #default="{ row }">
                    <span
                      class="vr-sim-pct"
                      :class="simScoreClass(row.similarity_score)"
                    >
                      {{ simPct(row.similarity_score) }}%
                    </span>
                  </template>
                </el-table-column>
                <el-table-column label="计算时间" min-width="170" header-align="center" align="center">
                  <template #default="{ row }">
                    <span class="vr-time">{{ formatTime(row.computed_at) }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="操作" width="130" fixed="right" header-align="center" align="center">
                  <template #default="{ row }">
                    <el-button size="small" :icon="View" plain @click="goToProblem(row.other_problem_id)">
                      查看题目
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </template>
          </section>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import {
  Document,
  DocumentChecked,
  Back,
  Refresh,
  Link,
  Clock,
  CopyDocument,
  ChatLineRound,
  Cpu,
  MagicStick,
  Connection,
  View,
} from '@element-plus/icons-vue';
import { getValidation } from '@/api/validation';
import http from '@/api/http';

const route = useRoute();
const router = useRouter();

const validationId = computed(() => route.params.id);
const loading = ref(false);
const detail = ref(null);
const similarLoading = ref(false);
const similarProblems = ref([]);

const validationTypeLabels = {
  completeness: '完整性',
  consistency: '一致性',
  conflict: '冲突',
  similarity: '相似度',
  llm: '大模型辅助',
};

const statusMap = { passed: '通过', failed: '失败', warning: '警告' };

const hasResultDetails = computed(() => {
  const d = detail.value?.result_details;
  if (d == null) return false;
  if (typeof d === 'string') return d.trim().length > 0;
  if (typeof d === 'object') return Object.keys(d).length > 0;
  return true;
});

function validationTypeLabel(type) {
  return type ? (validationTypeLabels[type] || type) : '—';
}

function statusLabel(s) {
  return s ? (statusMap[s] || s) : '—';
}

function stringifyJson(v) {
  if (v == null) return '';
  return typeof v === 'string' ? v : JSON.stringify(v, null, 2);
}

function formatScore(n) {
  if (n === null || n === undefined || n === '') return '—';
  const num = Number(n);
  if (Number.isNaN(num)) return String(n);
  return num.toFixed(num >= 10 ? 1 : 2);
}

function clampPct(n) {
  const num = Number(n);
  if (Number.isNaN(num)) return 0;
  const val = num <= 1 ? num * 100 : num;
  return Math.max(0, Math.min(100, val));
}

function scoreClass(n) {
  const pct = clampPct(n);
  if (pct >= 85) return 'is-high';
  if (pct >= 60) return 'is-mid';
  return 'is-low';
}

function formatTime(s) {
  if (!s) return '—';
  return String(s).replace('T', ' ').slice(0, 19);
}

function simPct(raw) {
  const n = Number(raw);
  if (Number.isNaN(n)) return '—';
  return (n * 100).toFixed(0);
}

function simScoreClass(raw) {
  const n = Number(raw);
  if (Number.isNaN(n)) return '';
  if (n >= 0.8) return 'is-high';
  if (n >= 0.5) return 'is-mid';
  return 'is-low';
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text || '');
    ElMessage.success('已复制到剪贴板');
  } catch {
    ElMessage.warning('当前环境不支持剪贴板，请手动复制');
  }
}

async function loadDetail() {
  try {
    loading.value = true;
    const resp = await getValidation(validationId.value);
    if (resp.data?.success && resp.data.data) {
      detail.value = resp.data.data;
      if (detail.value.validation_type === 'similarity') {
        await loadSimilarProblems();
      } else {
        similarProblems.value = [];
      }
    } else {
      detail.value = null;
      ElMessage.warning(resp.data?.message || '校验记录不存在或无权访问');
    }
  } catch (err) {
    console.error(err);
    detail.value = null;
    const st = err.response?.status;
    if (st === 401) {
      ElMessage.warning('请先登录');
    } else {
      ElMessage.error(err.response?.data?.message || '加载失败');
    }
  } finally {
    loading.value = false;
  }
}

async function loadSimilarProblems() {
  if (!detail.value || !detail.value.problem_id) return;
  try {
    similarLoading.value = true;
    const resp = await http.get(`/api/problems/${detail.value.problem_id}/similarities`);
    if (resp.data?.success) {
      similarProblems.value = resp.data.data || [];
    } else if (Array.isArray(resp.data)) {
      similarProblems.value = resp.data;
    } else {
      similarProblems.value = [];
    }
  } catch (err) {
    console.error(err);
    similarProblems.value = [];
  } finally {
    similarLoading.value = false;
  }
}

function goBack() {
  router.push({ name: 'validation' });
}

function goToProblem(problemId) {
  if (!problemId) return;
  router.push({ name: 'problemDetail', params: { id: problemId } });
}

onMounted(() => {
  loadDetail();
});
</script>

<style lang="scss" scoped>
/* ================================================================
 * 校验报告 — Neon Glass（与校验列表 / 导出记录一致）
 * ================================================================ */
.vr-page {
  max-width: 960px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%);
  border-radius: 18px;
}

.neon-card {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
  margin-bottom: 16px;

  .neon-card__border {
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

  .neon-card__surface {
    position: relative;
    z-index: 1;
    margin: 1px;
    border-radius: calc(1rem - 1px);
    background-color: rgba(255, 255, 255, 0.88);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    background-image:
      radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
      radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%);
    box-shadow:
      0 1px 0 rgba(255, 255, 255, 0.95) inset,
      0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
      0 10px 28px rgba(48, 65, 86, 0.06);
    padding: 22px 24px;
  }
}

.vr-hero__surface {
  padding: 20px 26px 22px;
}

.vr-hero__topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.vr-hero__breadcrumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;

  .vr-hero__crumb-icon {
    color: #8fa1c2;
  }
}

.vr-hero__actions {
  display: inline-flex;
  gap: 8px;
  flex-wrap: wrap;
}

.vr-hero__title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin: 0 0 6px;
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;

  .vr-hero__title-icon {
    font-size: 22px;
    color: var(--el-color-primary);
    background: linear-gradient(135deg, rgba(120, 170, 242, 0.2), rgba(168, 164, 230, 0.2));
    padding: 6px;
    border-radius: 10px;
  }
}

.vr-hero__id {
  font-size: 15px;
  font-weight: 600;
  color: #7a869a;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
}

.vr-hero__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.7;

  strong {
    color: #3b5a80;
    font-weight: 600;
  }
}

.vr-main__surface {
  padding: 22px 24px 26px;
}

.vr-skeleton {
  padding: 8px 0;
}

.vr-empty {
  padding: 24px 0;
}

/* 元信息条 */
.vr-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 12px;
  padding: 14px 16px;
  margin-bottom: 22px;
  background: rgba(236, 243, 253, 0.45);
  border: 1px solid rgba(195, 220, 248, 0.45);
  border-radius: 12px;
}

.vr-meta__chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 600;

  &--pid {
    cursor: pointer;
    color: #3b5a80;
    background: #fff;
    border: 1px solid rgba(195, 220, 248, 0.7);
    transition: all 0.15s ease;

    &:hover {
      color: #fff;
      background: linear-gradient(135deg, #78aaf2, #a8a4e6);
      border-color: transparent;
    }
  }
}

.vr-meta__score {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
  flex-wrap: wrap;
}

.vr-meta__score-label {
  font-size: 12px;
  color: #7a869a;
}

.vr-meta__score-num {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-weight: 700;
  font-size: 15px;

  &.is-high { color: #2ab890; }
  &.is-mid  { color: #e6a23c; }
  &.is-low  { color: #d87867; }
}

.vr-meta__score-bar {
  width: 88px;
  height: 6px;
  border-radius: 999px;
  background: rgba(195, 220, 248, 0.35);
  overflow: hidden;
}

.vr-meta__score-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.35s ease;

  &.is-high { background: linear-gradient(90deg, #3cd6a5, #2ab890); }
  &.is-mid  { background: linear-gradient(90deg, #f0c46a, #e6a23c); }
  &.is-low  { background: linear-gradient(90deg, #eb9785, #d87867); }
}

.vr-meta__time {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: #7a869a;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;

  .el-icon {
    font-size: 13px;
    color: #8fa1c2;
  }
}

/* 类型 / 状态胶囊（与列表页一致） */
.vr-vtype {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;

  &__dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
  }

  &--completeness {
    color: #1f6b5a;
    background: rgba(224, 246, 236, 0.7);
    border: 1px solid rgba(123, 203, 192, 0.55);
    .vr-vtype__dot { background: #2ab890; box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2); }
  }
  &--consistency {
    color: #2a548a;
    background: rgba(231, 241, 253, 0.7);
    border: 1px solid rgba(168, 199, 241, 0.55);
    .vr-vtype__dot { background: #78aaf2; box-shadow: 0 0 0 3px rgba(120, 170, 242, 0.22); }
  }
  &--conflict {
    color: #a0522d;
    background: rgba(248, 238, 236, 0.75);
    border: 1px solid rgba(240, 192, 180, 0.55);
    .vr-vtype__dot { background: #d87867; box-shadow: 0 0 0 3px rgba(216, 120, 103, 0.2); }
  }
  &--similarity {
    color: #5a4fbf;
    background: rgba(240, 238, 255, 0.75);
    border: 1px solid rgba(189, 184, 232, 0.55);
    .vr-vtype__dot { background: #a8a4e6; box-shadow: 0 0 0 3px rgba(168, 164, 230, 0.2); }
  }
  &--llm {
    color: #3759a0;
    background: rgba(228, 236, 252, 0.8);
    border: 1px solid rgba(172, 195, 238, 0.6);
    .vr-vtype__dot { background: #5a8ad4; box-shadow: 0 0 0 3px rgba(90, 138, 212, 0.22); }
  }
  &--other {
    color: #7a869a;
    background: rgba(236, 243, 253, 0.7);
    border: 1px solid rgba(195, 220, 248, 0.55);
    .vr-vtype__dot { background: #b6c2d4; }
  }
}

.vr-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;

  &__dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
  }

  &--passed {
    color: #1f6b5a;
    background: rgba(224, 246, 236, 0.7);
    border: 1px solid rgba(123, 203, 192, 0.55);
    .vr-status__dot { background: #2ab890; box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2); }
  }
  &--failed {
    color: #a0522d;
    background: rgba(248, 238, 236, 0.75);
    border: 1px solid rgba(240, 192, 180, 0.55);
    .vr-status__dot { background: #d87867; box-shadow: 0 0 0 3px rgba(216, 120, 103, 0.2); }
  }
  &--warning {
    color: #8a6d3b;
    background: rgba(255, 249, 230, 0.6);
    border: 1px solid rgba(250, 220, 146, 0.55);
    .vr-status__dot { background: #e6a23c; box-shadow: 0 0 0 3px rgba(230, 162, 60, 0.2); }
  }
  &--unknown {
    color: #7a869a;
    background: rgba(236, 243, 253, 0.7);
    border: 1px solid rgba(195, 220, 248, 0.55);
    .vr-status__dot { background: #b6c2d4; }
  }
}

/* 区块 */
.vr-section {
  margin-bottom: 22px;

  &--flush {
    margin-bottom: 0;
  }

  &__bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
    flex-wrap: wrap;
  }

  &__title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 12px;
    font-size: 15px;
    font-weight: 700;
    color: #3b4e66;

    .el-icon {
      color: var(--el-color-primary);
    }

    &--inline {
      margin: 0;
    }
  }
}

.vr-summary-card {
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(250, 252, 255, 0.95);
  border: 1px solid rgba(195, 220, 248, 0.5);
  color: #3b4e66;
  font-size: 14px;
  line-height: 1.75;
}

.vr-json {
  margin: 0;
  padding: 14px 16px;
  border-radius: 12px;
  background: #fcfdff;
  border: 1px solid rgba(195, 220, 248, 0.5);
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12.5px;
  line-height: 1.65;
  color: #2c3e50;
  overflow-x: auto;
  max-height: 420px;
}

.vr-muted {
  color: #a0aec0;
  font-size: 13px;
  margin-bottom: 8px;
}

/* 相似题表格 */
.vr-sim-empty {
  padding: 12px 0;
}

.vr-table {
  border-radius: 12px;
  overflow: hidden;

  :deep(.el-table__inner-wrapper)::before {
    display: none;
  }
  :deep(.el-table__row:hover > td) {
    background: rgba(235, 244, 255, 0.7) !important;
  }
}

.vr-sim-title {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.vr-sim-title__text {
  font-size: 13px;
  color: #3b4e66;
  line-height: 1.45;
}

.vr-pid {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  width: fit-content;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(236, 243, 253, 0.85);
  border: 1px solid rgba(195, 220, 248, 0.55);
  color: #3b5a80;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-weight: 600;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.15s ease;

  &:hover {
    color: #fff;
    background: linear-gradient(135deg, #78aaf2, #a8a4e6);
    border-color: transparent;
  }

  &__icon {
    font-size: 11px;
    color: #8fa1c2;
  }

  &:hover .vr-pid__icon {
    color: #fff;
  }
}

.vr-sim-type {
  font-size: 12.5px;
  color: #5a6b82;
}

.vr-sim-pct {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-weight: 700;
  font-size: 13px;

  &.is-high { color: #e6a23c; }
  &.is-mid  { color: #78aaf2; }
  &.is-low  { color: #2ab890; }
}

.vr-time {
  color: #7a869a;
  font-size: 12.5px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
}

@media (max-width: 640px) {
  .vr-hero__surface,
  .vr-main__surface {
    padding: 16px 18px;
  }
  .vr-meta__score {
    margin-left: 0;
    width: 100%;
  }
}
</style>
