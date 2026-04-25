<template>
  <div class="app-container exp-page">
    <!-- ============ Hero 头部 ============ -->
    <div class="neon-card exp-hero">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface exp-hero__surface">
        <div class="exp-hero__topbar">
          <div class="exp-hero__breadcrumb">
            <el-icon class="exp-hero__crumb-icon"><Download /></el-icon>
            <span>导出记录</span>
          </div>
          <div class="exp-hero__actions">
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

        <h1 class="exp-hero__title">
          <el-icon class="exp-hero__title-icon"><Folder /></el-icon>
          导出记录
        </h1>
        <p class="exp-hero__sub">
          基于系统操作日志生成，展示每次导出规则 JSON 的
          <strong>题目、格式、操作人、时间</strong>。
          下方可按题目 ID 或格式快速筛选。
        </p>

        <!-- ========= 过滤工具栏 ========= -->
        <div class="exp-toolbar">
          <div class="exp-toolbar__group">
            <el-input
              v-model="filters.problemId"
              placeholder="按题目 ID 筛选"
              clearable
              class="exp-toolbar__input"
              :prefix-icon="Search"
            />
            <el-select
              v-model="filters.format"
              placeholder="全部格式"
              clearable
              class="exp-toolbar__select"
            >
              <el-option label="JSON" value="json">
                <span class="exp-opt">
                  <span class="exp-opt__dot exp-opt__dot--json" />
                  JSON
                </span>
              </el-option>
              <el-option label="YAML" value="yaml">
                <span class="exp-opt">
                  <span class="exp-opt__dot exp-opt__dot--yaml" />
                  YAML
                </span>
              </el-option>
              <el-option label="XML" value="xml">
                <span class="exp-opt">
                  <span class="exp-opt__dot exp-opt__dot--xml" />
                  XML
                </span>
              </el-option>
              <el-option label="ZIP（历史记录）" value="zip">
                <span class="exp-opt">
                  <span class="exp-opt__dot exp-opt__dot--zip" />
                  ZIP（历史记录）
                </span>
              </el-option>
            </el-select>
            <el-button
              v-if="filters.problemId || filters.format"
              plain
              :icon="RefreshLeft"
              @click="resetFilters"
            >
              重置
            </el-button>
          </div>
          <div class="exp-toolbar__stat">
            <el-tag size="small" effect="plain">
              共 {{ filteredList.length }} 条记录
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ 列表卡 ============ -->
    <div class="neon-card exp-list-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <div v-if="loading" class="exp-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty
          v-else-if="list.length === 0"
          description="暂无导出记录"
          :image-size="90"
          class="exp-empty"
        >
          <div class="exp-empty__hint">
            每次在题目详情页导出 JSON / ZIP 后，这里都会留下记录。
          </div>
        </el-empty>
        <el-empty
          v-else-if="filteredList.length === 0"
          description="没有匹配当前筛选条件的记录"
          :image-size="90"
          class="exp-empty"
        >
          <el-button plain :icon="RefreshLeft" @click="resetFilters">
            清除筛选
          </el-button>
        </el-empty>
        <template v-else>
          <el-table
            :data="pagedList"
            size="default"
            class="exp-table"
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
              min-width="180"
              header-align="left"
              align="left"
            >
              <template #default="{ row }">
                <span
                  v-if="row.problem_id"
                  class="exp-pid"
                  @click="goToProblem(row.problem_id)"
                >
                  <el-icon class="exp-pid__icon"><Link /></el-icon>
                  <span class="exp-pid__text">#{{ row.problem_id }}</span>
                </span>
                <span v-else class="exp-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column
              label="格式"
              min-width="140"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span
                  class="exp-fmt"
                  :class="`exp-fmt--${(row.format || '').toLowerCase() || 'other'}`"
                >
                  <span class="exp-fmt__dot" />
                  {{ formatLabel(row.format) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column
              label="操作人"
              min-width="180"
              header-align="left"
              align="left"
            >
              <template #default="{ row }">
                <div class="exp-user">
                  <span class="exp-user__avatar">
                    {{ userInitial(row) }}
                  </span>
                  <div class="exp-user__meta">
                    <span class="exp-user__name">
                      {{ row.user_name || (row.user_id ? `用户 #${row.user_id}` : '—') }}
                    </span>
                    <span
                      v-if="row.user_name && row.user_id"
                      class="exp-user__id"
                    >
                      ID #{{ row.user_id }}
                    </span>
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column
              label="导出时间"
              min-width="180"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span class="exp-time">
                  <el-icon class="exp-time__icon"><Clock /></el-icon>
                  {{ formatTime(row.created_at) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column
              label="操作"
              width="150"
              fixed="right"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <el-button
                  v-if="row.problem_id"
                  size="small"
                  :icon="View"
                  plain
                  @click="goToProblem(row.problem_id)"
                >
                  查看规则
                </el-button>
                <span v-else class="exp-muted">—</span>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            v-if="filteredList.length > 0"
            class="exp-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            :total="filteredList.length"
          />
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import {
  Download,
  Folder,
  Refresh,
  RefreshLeft,
  Search,
  View,
  Clock,
  Link,
} from '@element-plus/icons-vue';
import http from '@/api/http';

const loading = ref(false);
const list = ref([]);
const filters = ref({
  problemId: '',
  format: '',
});
const pagination = ref({
  page: 1,
  pageSize: 10,
});
const router = useRouter();

async function loadList() {
  try {
    loading.value = true;
    const resp = await http.get('/api/exports', { params: {} });
    if (resp.data?.success) {
      list.value = resp.data.data || [];
      pagination.value.page = 1;
    } else {
      list.value = [];
    }
  } catch (err) {
    console.error(err);
    list.value = [];
  } finally {
    loading.value = false;
  }
}

const filteredList = computed(() => {
  const pid = (filters.value.problemId || '').trim();
  const fmt = (filters.value.format || '').trim();
  return (list.value || []).filter((item) => {
    if (pid && String(item.problem_id || '') !== pid) return false;
    if (fmt && item.format !== fmt) return false;
    return true;
  });
});

const pagedList = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return filteredList.value.slice(start, end);
});

function goToProblem(problemId) {
  if (!problemId) return;
  router.push({ path: `/problems/${problemId}` });
}

function resetFilters() {
  filters.value = { problemId: '', format: '' };
  pagination.value.page = 1;
}

function formatLabel(f) {
  if (!f) return '—';
  const s = String(f).toLowerCase();
  if (s === 'json') return 'JSON';
  if (s === 'yaml' || s === 'yml') return 'YAML';
  if (s === 'xml') return 'XML';
  if (s === 'zip') return 'ZIP';
  return s.toUpperCase();
}

function formatTime(s) {
  if (!s) return '—';
  return String(s).replace('T', ' ').slice(0, 19);
}

function userInitial(row) {
  const name = (row?.user_name || '').trim();
  if (name) return name.slice(0, 1).toUpperCase();
  if (row?.user_id) return String(row.user_id).slice(-1);
  return '?';
}

onMounted(() => {
  loadList();
});
</script>

<style lang="scss" scoped>
/* ================================================================
 * 导出记录 — Neon Glass 统一风格（与版本历史 / 模板库同一视觉系）
 * ================================================================ */
.exp-page {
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
.exp-hero__surface {
  padding: 20px 26px 22px;
}

.exp-hero__topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.exp-hero__breadcrumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;

  .exp-hero__crumb-icon {
    color: #8fa1c2;
  }
}

.exp-hero__actions {
  display: inline-flex;
  gap: 8px;
}

.exp-hero__title {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 6px;
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;

  .exp-hero__title-icon {
    font-size: 22px;
    color: var(--el-color-primary);
    background: linear-gradient(135deg, rgba(120, 170, 242, 0.2), rgba(168, 164, 230, 0.2));
    padding: 6px;
    border-radius: 10px;
  }
}

.exp-hero__sub {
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
.exp-toolbar {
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

.exp-toolbar__group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.exp-toolbar__input {
  width: 200px;

  :deep(.el-input__wrapper) {
    background: #fff;
  }
}

.exp-toolbar__select {
  width: 180px;

  :deep(.el-select__wrapper) {
    background: #fff;
  }
}

.exp-toolbar__stat {
  color: #7a869a;
  font-size: 12.5px;
}

/* 下拉选项小点 */
.exp-opt {
  display: inline-flex;
  align-items: center;
  gap: 6px;

  &__dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;

    &--json {
      background: #2ab890;
      box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.18);
    }
    &--yaml,
    &--yml {
      background: #e6a23c;
      box-shadow: 0 0 0 3px rgba(230, 162, 60, 0.2);
    }
    &--xml {
      background: #78aaf2;
      box-shadow: 0 0 0 3px rgba(120, 170, 242, 0.22);
    }
    &--zip {
      background: #a8a4e6;
      box-shadow: 0 0 0 3px rgba(168, 164, 230, 0.22);
    }
  }
}

/* ========== 列表卡 ========== */
.exp-loading {
  padding: 4px 0 8px;
}

.exp-empty {
  padding: 20px 0;
}

.exp-empty__hint {
  margin-top: 4px;
  font-size: 12.5px;
  color: #a0aec0;
}

.exp-table {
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

/* 题目列：可点击的 #id */
.exp-pid {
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

    .exp-pid__icon {
      color: #fff;
    }
  }

  &__icon {
    font-size: 12px;
    color: #8fa1c2;
    transition: color 0.15s ease;
  }
}

/* 格式胶囊 */
.exp-fmt {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.4px;

  &__dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
  }

  &--json {
    color: #1f6b5a;
    background: rgba(224, 246, 236, 0.7);
    border: 1px solid rgba(123, 203, 192, 0.55);

    .exp-fmt__dot {
      background: #2ab890;
      box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2);
    }
  }

  &--yaml,
  &--yml {
    color: #8a6d3b;
    background: rgba(255, 249, 230, 0.6);
    border: 1px solid rgba(250, 220, 146, 0.55);

    .exp-fmt__dot {
      background: #e6a23c;
      box-shadow: 0 0 0 3px rgba(230, 162, 60, 0.2);
    }
  }

  &--xml {
    color: #2a548a;
    background: rgba(231, 241, 253, 0.7);
    border: 1px solid rgba(168, 199, 241, 0.55);

    .exp-fmt__dot {
      background: #78aaf2;
      box-shadow: 0 0 0 3px rgba(120, 170, 242, 0.22);
    }
  }

  &--zip {
    color: #5a4fbf;
    background: rgba(240, 238, 255, 0.75);
    border: 1px solid rgba(189, 184, 232, 0.55);

    .exp-fmt__dot {
      background: #a8a4e6;
      box-shadow: 0 0 0 3px rgba(168, 164, 230, 0.2);
    }
  }

  &--other {
    color: #7a869a;
    background: rgba(236, 243, 253, 0.7);
    border: 1px solid rgba(195, 220, 248, 0.55);

    .exp-fmt__dot {
      background: #b6c2d4;
    }
  }
}

/* 操作人列 */
.exp-user {
  display: inline-flex;
  align-items: center;
  gap: 8px;

  &__avatar {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #fff;
    font-weight: 700;
    font-size: 12px;
    letter-spacing: 0.5px;
    background: linear-gradient(135deg, #78aaf2, #a8a4e6);
    box-shadow: 0 2px 6px rgba(120, 170, 242, 0.3);
    flex-shrink: 0;
  }

  &__meta {
    display: flex;
    flex-direction: column;
    line-height: 1.25;
  }

  &__name {
    color: #2c3e50;
    font-size: 13px;
    font-weight: 500;
  }

  &__id {
    color: #a0aec0;
    font-size: 11.5px;
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  }
}

/* 时间列 */
.exp-time {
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

.exp-muted {
  color: #a0aec0;
  font-size: 13px;
}

/* 分页 */
.exp-pagination {
  justify-content: flex-end;
  margin-top: 14px;
}

/* ========== 响应式 ========== */
@media (max-width: 640px) {
  .exp-hero__surface {
    padding: 16px 18px 18px;
  }
  .neon-card .neon-card__surface {
    padding: 18px 16px;
  }
  .exp-hero__title {
    font-size: 18px;
  }
  .exp-toolbar {
    padding: 10px;
  }
  .exp-toolbar__input,
  .exp-toolbar__select {
    width: 100%;
  }
}
</style>
