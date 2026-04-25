<template>
  <div class="app-container val-page">
    <!-- ============ Hero 头部 ============ -->
    <div class="neon-card val-hero">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface val-hero__surface">
        <div class="val-hero__topbar">
          <div class="val-hero__breadcrumb">
            <el-icon class="val-hero__crumb-icon"><CircleCheck /></el-icon>
            <span>规则校验记录</span>
          </div>
          <div class="val-hero__actions">
            <el-button
              plain
              :icon="Refresh"
              :loading="loading"
              size="small"
              @click="loadList"
            >
              刷新
            </el-button>
          </div>
        </div>

        <h1 class="val-hero__title">
          <el-icon class="val-hero__title-icon"><DocumentChecked /></el-icon>
          规则校验记录
        </h1>
        <p class="val-hero__sub">
          每次对题目规则执行校验都会在此留痕，支持按
          <strong>题目、校验类型、状态</strong>筛选；点击"报告"查看详细建议和问题列表。
        </p>

        <!-- ========= 过滤工具栏 ========= -->
        <div class="val-toolbar">
          <div class="val-toolbar__group">
            <el-input
              v-model="filters.problemId"
              placeholder="按题目 ID 筛选"
              clearable
              class="val-toolbar__input"
              :prefix-icon="Search"
              @keyup.enter="loadList"
              @clear="loadList"
            />
            <el-select
              v-model="filters.type"
              placeholder="全部校验类型"
              clearable
              class="val-toolbar__select"
            >
              <el-option
                v-for="opt in typeOptions"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              >
                <span class="val-opt">
                  <span
                    class="val-opt__dot"
                    :style="{ background: opt.color, boxShadow: `0 0 0 3px ${opt.shadow}` }"
                  />
                  {{ opt.label }}
                </span>
              </el-option>
            </el-select>
            <el-select
              v-model="filters.status"
              placeholder="全部状态"
              clearable
              class="val-toolbar__select val-toolbar__select--sm"
            >
              <el-option label="通过" value="passed" />
              <el-option label="失败" value="failed" />
              <el-option label="警告" value="warning" />
            </el-select>
            <el-button type="primary" :icon="Search" @click="loadList">
              查询
            </el-button>
            <el-button
              v-if="filters.problemId || filters.type || filters.status"
              plain
              :icon="RefreshLeft"
              @click="resetFilters"
            >
              重置
            </el-button>
          </div>
          <div class="val-toolbar__stat">
            <el-tag size="small" effect="plain">
              共 {{ list.length }} 条记录
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ 列表卡 ============ -->
    <div class="neon-card val-list-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <div v-if="loading" class="val-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty
          v-else-if="list.length === 0 && !hasActiveFilter"
          description="暂无校验记录"
          :image-size="90"
          class="val-empty"
        >
          <div class="val-empty__hint">
            对题目执行规则校验后，这里会列出每次校验的摘要、得分和报告。
          </div>
        </el-empty>
        <el-empty
          v-else-if="list.length === 0 && hasActiveFilter"
          description="没有匹配当前筛选条件的记录"
          :image-size="90"
          class="val-empty"
        >
          <el-button plain :icon="RefreshLeft" @click="resetFilters">
            清除筛选
          </el-button>
        </el-empty>
        <template v-else>
          <el-table
            :data="pagedList"
            size="default"
            class="val-table"
            :header-cell-style="{
              background: 'rgba(236, 243, 253, 0.6)',
              color: '#3b4e66',
              fontWeight: 600,
            }"
            stripe
            row-key="id"
          >
            <el-table-column
              label="题目"
              min-width="170"
              header-align="left"
              align="left"
            >
              <template #default="{ row }">
                <span
                  v-if="row.problem_id"
                  class="val-pid"
                  @click="goToProblem(row.problem_id)"
                >
                  <el-icon class="val-pid__icon"><Link /></el-icon>
                  <span class="val-pid__text">#{{ row.problem_id }}</span>
                </span>
                <span v-else class="val-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column
              label="校验类型"
              min-width="140"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span
                  class="val-vtype"
                  :class="`val-vtype--${row.validation_type || 'other'}`"
                >
                  <span class="val-vtype__dot" />
                  {{ typeMap[row.validation_type] || row.validation_type || '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column
              label="状态"
              min-width="130"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span class="val-status" :class="`val-status--${row.status || 'unknown'}`">
                  <span class="val-status__dot" />
                  {{ statusMap[row.status] || row.status || '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column
              label="得分"
              min-width="150"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <div class="val-score">
                  <span
                    class="val-score__num"
                    :class="scoreClass(row.score)"
                  >
                    {{ formatScore(row.score) }}
                  </span>
                  <div class="val-score__bar">
                    <div
                      class="val-score__fill"
                      :class="scoreClass(row.score)"
                      :style="{ width: `${clampPct(row.score)}%` }"
                    />
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column
              label="摘要"
              min-width="280"
              header-align="left"
              align="left"
            >
              <template #default="{ row }">
                <div v-if="row.result_summary" class="val-summary">
                  {{ row.result_summary }}
                </div>
                <span v-else class="val-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column
              label="校验时间"
              min-width="170"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span class="val-time">
                  <el-icon class="val-time__icon"><Clock /></el-icon>
                  {{ formatTime(row.validated_at) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column
              label="操作"
              width="130"
              fixed="right"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <el-button
                  size="small"
                  :icon="Document"
                  plain
                  @click="goReport(row.id)"
                >
                  报告
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            class="val-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            :total="list.length"
          />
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
  CircleCheck,
  DocumentChecked,
  Document,
  Refresh,
  RefreshLeft,
  Search,
  Clock,
  Link,
} from '@element-plus/icons-vue';
import { listValidations } from '@/api/validation';

const router = useRouter();
const route = useRoute();
const loading = ref(false);
const list = ref([]);
const filters = ref({
  problemId: '',
  type: '',
  status: '',
});
const pagination = ref({
  page: 1,
  pageSize: 10,
});

const typeMap = {
  completeness: '完整性',
  consistency: '一致性',
  conflict: '冲突',
  similarity: '相似度',
  llm: '大模型辅助',
};
const statusMap = { passed: '通过', failed: '失败', warning: '警告' };

const typeOptions = [
  { value: 'completeness', label: '完整性', color: '#2ab890', shadow: 'rgba(42, 184, 144, 0.2)' },
  { value: 'consistency', label: '一致性', color: '#78aaf2', shadow: 'rgba(120, 170, 242, 0.22)' },
  { value: 'conflict', label: '冲突', color: '#d87867', shadow: 'rgba(216, 120, 103, 0.22)' },
  { value: 'similarity', label: '相似度', color: '#a8a4e6', shadow: 'rgba(168, 164, 230, 0.22)' },
  { value: 'llm', label: '大模型辅助', color: '#5a8ad4', shadow: 'rgba(90, 138, 212, 0.22)' },
];

const hasActiveFilter = computed(
  () => !!(filters.value.problemId || filters.value.type || filters.value.status),
);

async function loadList() {
  try {
    loading.value = true;
    const resp = await listValidations({
      problem_id: filters.value.problemId || undefined,
      validation_type: filters.value.type || undefined,
      status: filters.value.status || undefined,
    });
    if (resp.data?.success) {
      list.value = Array.isArray(resp.data.data) ? resp.data.data : [];
      pagination.value.page = 1;
    } else {
      list.value = [];
      ElMessage.warning(resp.data?.message || '获取校验列表失败');
    }
  } catch (err) {
    console.error(err);
    list.value = [];
    if (err.response?.status === 401) {
      ElMessage.warning('请先登录');
    } else {
      ElMessage.error(err.response?.data?.message || '加载失败，请确认后端已启动');
    }
  } finally {
    loading.value = false;
  }
}

function resetFilters() {
  filters.value = { problemId: '', type: '', status: '' };
  loadList();
}

function goReport(id) {
  router.push({ name: 'validationReport', params: { id } });
}

function goToProblem(problemId) {
  if (!problemId) return;
  router.push({ path: `/problems/${problemId}` });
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
  // 分数一般在 0-100 或 0-1 之间，自动归一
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

const pagedList = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return list.value.slice(start, end);
});

onMounted(() => {
  // 支持 /validations?problem_id=123
  const q = route.query?.problem_id;
  if (q) {
    filters.value.problemId = String(q);
  }
  loadList();
});
</script>

<style lang="scss" scoped>
/* ================================================================
 * 规则校验记录 — Neon Glass 统一风格
 * ================================================================ */
.val-page {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%);
  border-radius: 18px;
}

/* ========== 通用 Neon Glass 卡 ========== */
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

/* ========== Hero 头部 ========== */
.val-hero__surface {
  padding: 20px 26px 22px;
}

.val-hero__topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.val-hero__breadcrumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;

  .val-hero__crumb-icon {
    color: #8fa1c2;
  }
}

.val-hero__actions {
  display: inline-flex;
  gap: 8px;
}

.val-hero__title {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 6px;
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;

  .val-hero__title-icon {
    font-size: 22px;
    color: var(--el-color-primary);
    background: linear-gradient(135deg, rgba(120, 170, 242, 0.2), rgba(168, 164, 230, 0.2));
    padding: 6px;
    border-radius: 10px;
  }
}

.val-hero__sub {
  margin: 0 0 14px;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.7;

  strong {
    color: #3b5a80;
    font-weight: 600;
  }
}

/* ========== 工具栏 ========== */
.val-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 10px 12px;
  background: rgba(236, 243, 253, 0.45);
  border: 1px solid rgba(195, 220, 248, 0.45);
  border-radius: 12px;
}

.val-toolbar__group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.val-toolbar__input {
  width: 180px;

  :deep(.el-input__wrapper) {
    background: #fff;
  }
}

.val-toolbar__select {
  width: 160px;

  :deep(.el-select__wrapper) {
    background: #fff;
  }

  &--sm {
    width: 128px;
  }
}

.val-toolbar__stat {
  color: #7a869a;
  font-size: 12.5px;
}

.val-opt {
  display: inline-flex;
  align-items: center;
  gap: 6px;

  &__dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
}

/* ========== 列表卡 ========== */
.val-loading {
  padding: 4px 0 8px;
}

.val-empty {
  padding: 20px 0;
}

.val-empty__hint {
  margin-top: 4px;
  font-size: 12.5px;
  color: #a0aec0;
}

.val-table {
  border-radius: 12px;
  overflow: hidden;

  :deep(.el-table__inner-wrapper)::before {
    display: none;
  }
  :deep(.el-table__row) {
    transition: background 0.15s ease;
  }
  :deep(.el-table__row:hover > td) {
    background: rgba(235, 244, 255, 0.7) !important;
  }
  :deep(.el-table__cell) {
    padding: 12px 0;
  }
}

/* 题目列 */
.val-pid {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(236, 243, 253, 0.8);
  border: 1px solid rgba(195, 220, 248, 0.55);
  color: #3b5a80;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s ease;

  &:hover {
    color: #fff;
    background: linear-gradient(135deg, #78aaf2, #a8a4e6);
    border-color: transparent;

    .val-pid__icon {
      color: #fff;
    }
  }

  &__icon {
    font-size: 12px;
    color: #8fa1c2;
    transition: color 0.15s ease;
  }
}

/* 校验类型胶囊 */
.val-vtype {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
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
    .val-vtype__dot { background: #2ab890; box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2); }
  }
  &--consistency {
    color: #2a548a;
    background: rgba(231, 241, 253, 0.7);
    border: 1px solid rgba(168, 199, 241, 0.55);
    .val-vtype__dot { background: #78aaf2; box-shadow: 0 0 0 3px rgba(120, 170, 242, 0.22); }
  }
  &--conflict {
    color: #a0522d;
    background: rgba(248, 238, 236, 0.75);
    border: 1px solid rgba(240, 192, 180, 0.55);
    .val-vtype__dot { background: #d87867; box-shadow: 0 0 0 3px rgba(216, 120, 103, 0.2); }
  }
  &--similarity {
    color: #5a4fbf;
    background: rgba(240, 238, 255, 0.75);
    border: 1px solid rgba(189, 184, 232, 0.55);
    .val-vtype__dot { background: #a8a4e6; box-shadow: 0 0 0 3px rgba(168, 164, 230, 0.2); }
  }
  &--llm {
    color: #3759a0;
    background: rgba(228, 236, 252, 0.8);
    border: 1px solid rgba(172, 195, 238, 0.6);
    .val-vtype__dot { background: #5a8ad4; box-shadow: 0 0 0 3px rgba(90, 138, 212, 0.22); }
  }
  &--other {
    color: #7a869a;
    background: rgba(236, 243, 253, 0.7);
    border: 1px solid rgba(195, 220, 248, 0.55);
    .val-vtype__dot { background: #b6c2d4; }
  }
}

/* 状态胶囊 */
.val-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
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
    .val-status__dot { background: #2ab890; box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2); }
  }
  &--failed {
    color: #a0522d;
    background: rgba(248, 238, 236, 0.75);
    border: 1px solid rgba(240, 192, 180, 0.55);
    .val-status__dot { background: #d87867; box-shadow: 0 0 0 3px rgba(216, 120, 103, 0.2); }
  }
  &--warning {
    color: #8a6d3b;
    background: rgba(255, 249, 230, 0.6);
    border: 1px solid rgba(250, 220, 146, 0.55);
    .val-status__dot { background: #e6a23c; box-shadow: 0 0 0 3px rgba(230, 162, 60, 0.2); }
  }
  &--unknown {
    color: #7a869a;
    background: rgba(236, 243, 253, 0.7);
    border: 1px solid rgba(195, 220, 248, 0.55);
    .val-status__dot { background: #b6c2d4; }
  }
}

/* 得分列 */
.val-score {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  min-width: 90px;
  margin: 0 auto;

  &__num {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    font-weight: 700;
    font-size: 14px;
    letter-spacing: 0.3px;

    &.is-high { color: #2ab890; }
    &.is-mid  { color: #e6a23c; }
    &.is-low  { color: #d87867; }
  }

  &__bar {
    width: 100%;
    height: 5px;
    border-radius: 999px;
    background: rgba(195, 220, 248, 0.35);
    overflow: hidden;
  }

  &__fill {
    height: 100%;
    border-radius: 999px;
    transition: width 0.3s ease;

    &.is-high { background: linear-gradient(90deg, #3cd6a5, #2ab890); }
    &.is-mid  { background: linear-gradient(90deg, #f0c46a, #e6a23c); }
    &.is-low  { background: linear-gradient(90deg, #eb9785, #d87867); }
  }
}

/* 摘要 / 时间 */
.val-summary {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  color: #3b4e66;
  font-size: 13px;
  line-height: 1.55;
}

.val-muted {
  color: #a0aec0;
  font-size: 13px;
}

.val-time {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #7a869a;
  font-size: 12.5px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;

  &__icon {
    font-size: 12px;
    color: #8fa1c2;
  }
}

/* 分页 */
.val-pagination {
  justify-content: flex-end;
  margin-top: 14px;
}

/* ========== 响应式 ========== */
@media (max-width: 640px) {
  .val-hero__surface {
    padding: 16px 18px 18px;
  }
  .neon-card .neon-card__surface {
    padding: 18px 16px;
  }
  .val-hero__title {
    font-size: 18px;
  }
  .val-toolbar {
    padding: 10px;
  }
  .val-toolbar__input,
  .val-toolbar__select {
    width: 100%;
  }
}
</style>
