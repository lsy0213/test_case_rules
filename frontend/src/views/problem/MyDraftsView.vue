<template>
  <div class="app-container drafts-page">
    <!-- 页头 -->
    <div class="drafts-header">
      <div class="drafts-header__title">
        <h2 class="drafts-header__h2">
          我的草稿
          <el-tag
            v-if="drafts.length > 0"
            size="small"
            effect="light"
            class="drafts-header__count"
          >
            共 {{ drafts.length }} 条
          </el-tag>
        </h2>
        <p class="drafts-header__sub">
          仅显示当前登录用户创建且状态为草稿（draft）的题目，可跳转到规则详情继续编辑
        </p>
      </div>
    </div>

    <!-- 筛选条 -->
    <div class="neon-card neon-card--drafts drafts-filter-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--drafts drafts-toolbar">
        <el-select
          v-model="filterSubjectId"
          placeholder="按学科筛选"
          clearable
          class="drafts-toolbar__select"
          :loading="loadingFilters"
          @change="onFilterChange"
        >
          <el-option
            v-for="s in subjects"
            :key="s.id"
            :label="s.name + (s.code ? `（${s.code}）` : '')"
            :value="String(s.id)"
          />
        </el-select>
        <div class="drafts-toolbar__actions">
          <el-button plain @click="onResetFilter">重置</el-button>
        </div>
      </div>
    </div>

    <!-- 批量操作条（仅在有选中时展开） -->
    <transition name="drafts-batch-fade">
      <div v-if="selectedRows.length > 0" class="drafts-batch">
        <span class="drafts-batch__count">
          已选中 <strong>{{ selectedRows.length }}</strong> 个草稿
        </span>
        <div class="drafts-batch__actions">
          <el-button
            type="danger"
            plain
            :loading="batchDeleting"
            @click="batchDeleteSelected"
          >
            批量删除
          </el-button>
          <el-button
            type="danger"
            plain
            :loading="batchDeleting"
            @click="deleteAll"
          >
            全部删除
          </el-button>
          <el-button text @click="clearSelection">取消选中</el-button>
        </div>
      </div>
    </transition>

    <!-- 表格 -->
    <div class="neon-card neon-card--drafts drafts-table-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--drafts">
        <div v-if="loading" class="drafts-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty
          v-else-if="drafts.length === 0"
          description="暂无草稿，可在工作台或解析新题后保存题目以形成草稿"
          :image-size="80"
        />
        <template v-else>
          <el-table
            ref="tableRef"
            :data="pagedDrafts"
            size="default"
            class="drafts-table"
            :row-key="(row) => row.id"
            @selection-change="handleSelectionChange"
          >
            <el-table-column type="selection" width="46" :reserve-selection="false" />
            <el-table-column prop="id" label="ID" width="80" align="center">
              <template #default="{ row }">
                <span class="drafts-mono drafts-muted">#{{ row.id }}</span>
              </template>
            </el-table-column>
            <el-table-column label="描述" width="380">
              <template #default="{ row }">
                <el-tooltip
                  v-if="row.description"
                  effect="light"
                  placement="top-start"
                  :show-after="200"
                  popper-class="desc-tooltip-popper"
                >
                  <template #content>
                    <div class="desc-tooltip-content desc-tooltip-markdown">
                      <MarkdownContent :source="row.description" />
                    </div>
                  </template>
                  <span class="drafts-desc">{{ plainPreview(row.description) }}</span>
                </el-tooltip>
                <span v-else class="drafts-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="语言" width="100" align="center">
              <template #default="{ row }">
                <span
                  v-if="row.solutionLanguage"
                  class="drafts-lang"
                  :class="'drafts-lang--' + langSlug(row.solutionLanguage)"
                >
                  {{ row.solutionLanguage }}
                </span>
                <span v-else class="drafts-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="学科" width="140">
              <template #default="{ row }">
                <el-tag
                  v-if="row.subject"
                  size="small"
                  effect="light"
                  round
                  type="warning"
                >
                  {{ row.subject.name }}
                </el-tag>
                <span v-else class="drafts-muted">未关联</span>
              </template>
            </el-table-column>
            <el-table-column label="章节 / 知识点" width="180">
              <template #default="{ row }">
                <el-tag
                  v-if="row.chapter || row.category"
                  size="small"
                  effect="light"
                  round
                  type="info"
                >
                  {{ (row.chapter || row.category).name }}
                </el-tag>
                <span v-else class="drafts-muted">未归类</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default>
                <span class="drafts-status">
                  <span class="drafts-status__dot" />
                  草稿
                </span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right" align="center">
              <template #default="{ row }">
                <div class="drafts-ops">
                  <el-button
                    type="primary"
                    size="small"
                    link
                    :icon="Edit"
                    @click="goDetail(row.id)"
                  >
                    继续编辑
                  </el-button>
                  <el-popconfirm
                    title="确定删除此草稿？删除后不可恢复"
                    confirm-button-text="删除"
                    cancel-button-text="取消"
                    confirm-button-type="danger"
                    @confirm="deleteDraft(row.id)"
                  >
                    <template #reference>
                      <el-button type="danger" size="small" link :icon="Delete">
                        删除
                      </el-button>
                    </template>
                  </el-popconfirm>
                </div>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            v-if="drafts.length > 0"
            class="drafts-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            :total="drafts.length"
          />
        </template>
      </div>
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Edit, Delete } from '@element-plus/icons-vue';
import http from '@/api/http';
import MarkdownContent from '@/components/MarkdownContent.vue';
import { plainTextPreview } from '@/utils/markdown';
import { listSubjects } from '@/api/problem-meta';

const router = useRouter();
const loading = ref(false);
const drafts = ref([]);
const tableRef = ref(null);
const selectedRows = ref([]);
const batchDeleting = ref(false);
const pagination = ref({
  page: 1,
  pageSize: 10,
});

const subjects = ref([]);
const loadingFilters = ref(false);
const filterSubjectId = ref('');
function handleSelectionChange(rows) {
  selectedRows.value = rows || [];
}

function clearSelection() {
  if (tableRef.value) {
    tableRef.value.clearSelection();
  }
  selectedRows.value = [];
}

function plainPreview(text) {
  return plainTextPreview(text, 120);
}

/** 与题目列表一致：语言标签着色 */
function langSlug(lang) {
  const s = (lang || '').toLowerCase();
  if (s.includes('python') || s === 'py') return 'python';
  if (s.includes('java')) return 'java';
  if (s.includes('cpp') || s.includes('c++')) return 'cpp';
  if (s === 'c') return 'c';
  if (s.includes('js') || s.includes('javascript') || s.includes('node')) return 'js';
  if (s.includes('ts') || s.includes('typescript')) return 'ts';
  if (s.includes('go')) return 'go';
  return 'other';
}

async function loadDrafts() {
  try {
    loading.value = true;
    const resp = await http.get('/api/my-drafts', {
      params: {
        subject_id: filterSubjectId.value || undefined,
      },
    });
    if (resp.data?.success) {
      drafts.value = resp.data.data || [];
      pagination.value.page = 1;
    } else {
      drafts.value = [];
      ElMessage.error(resp.data?.message || '加载草稿失败');
    }
  } catch (err) {
    console.error(err);
    drafts.value = [];
    ElMessage.error('加载草稿失败或接口未就绪');
  } finally {
    loading.value = false;
  }
}

async function loadSubjectsForFilter() {
  try {
    loadingFilters.value = true;
    const resp = await listSubjects();
    if (resp.data?.success) {
      subjects.value = resp.data.data || [];
    }
  } catch (err) {
    console.error(err);
  } finally {
    loadingFilters.value = false;
  }
}

function onFilterChange() {
  pagination.value.page = 1;
  loadDrafts();
}

function onResetFilter() {
  filterSubjectId.value = '';
  pagination.value.page = 1;
  loadDrafts();
}

const pagedDrafts = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return drafts.value.slice(start, end);
});

function goDetail(id) {
  router.push({ name: 'problemDetail', params: { id } });
}

async function deleteDraft(id) {
  try {
    const resp = await http.delete(`/api/problems/${id}`);
    if (!resp?.data?.success) {
      throw new Error(resp?.data?.message || '删除失败');
    }
    ElMessage.success('草稿已删除');
    loadDrafts();
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || err.message || '删除失败或网络错误');
  }
}

async function batchDeleteSelected() {
  if (selectedRows.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedRows.value.length} 个草稿吗？删除后不可恢复。`,
      '批量删除',
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
      }
    );
    batchDeleting.value = true;
    const ids = selectedRows.value.map((r) => r.id);
    let ok = 0;
    let fail = 0;
    for (const id of ids) {
      try {
        const resp = await http.delete(`/api/problems/${id}`);
        if (!resp?.data?.success) throw new Error(resp?.data?.message || '删除失败');
        ok += 1;
      } catch {
        fail += 1;
      }
    }
    if (fail > 0) {
      ElMessage.warning(`已删除 ${ok} 个，${fail} 个删除失败`);
    } else {
      ElMessage.success(`已删除 ${ok} 个草稿`);
    }
    selectedRows.value = [];
    await loadDrafts();
  } catch (e) {
    if (e !== 'cancel') {
      console.error(e);
      ElMessage.error('批量删除失败');
    }
  } finally {
    batchDeleting.value = false;
  }
}

async function deleteAll() {
  if (drafts.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除当前列表中的全部 ${drafts.value.length} 个草稿吗？删除后不可恢复。`,
      '全部删除',
      {
        confirmButtonText: '全部删除',
        cancelButtonText: '取消',
        type: 'warning',
      }
    );
    batchDeleting.value = true;
    const ids = drafts.value.map((r) => r.id);
    let ok = 0;
    let fail = 0;
    for (const id of ids) {
      try {
        const resp = await http.delete(`/api/problems/${id}`);
        if (!resp?.data?.success) throw new Error(resp?.data?.message || '删除失败');
        ok += 1;
      } catch {
        fail += 1;
      }
    }
    if (fail > 0) {
      ElMessage.warning(`已删除 ${ok} 个，${fail} 个删除失败`);
    } else {
      ElMessage.success(`已全部删除 ${ok} 个草稿`);
    }
    selectedRows.value = [];
    await loadDrafts();
  } catch (e) {
    if (e !== 'cancel') {
      console.error(e);
      ElMessage.error('全部删除失败');
    }
  } finally {
    batchDeleting.value = false;
  }
}

onMounted(() => {
  loadSubjectsForFilter();
  loadDrafts();
});
</script>

<style lang="scss" scoped>
.drafts-page {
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
.drafts-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 4px 6px 16px;
  flex-wrap: wrap;
}

.drafts-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.drafts-header__h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.drafts-header__count {
  font-weight: 500;
  border-color: rgba(120, 170, 242, 0.35);
  color: #5d90e0;
  background: rgba(195, 220, 248, 0.25);
}

.drafts-header__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.5;
}

/* ========== 磨砂玻璃卡 ========== */
.neon-card--drafts {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
}

.neon-card--drafts .neon-card__border {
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

.neon-card__surface--drafts {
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

/* ========== 筛选条 ========== */
.drafts-filter-card {
  margin-bottom: 14px;
}

.drafts-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  flex-wrap: wrap;
}

.drafts-toolbar__select {
  width: 240px;
  max-width: 100%;
}

.drafts-toolbar__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

/* ========== 批量操作条 ========== */
.drafts-batch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
  padding: 10px 16px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(120, 170, 242, 0.14), rgba(168, 164, 230, 0.14));
  border: 1px solid rgba(120, 170, 242, 0.28);
  box-shadow: 0 4px 14px rgba(120, 170, 242, 0.14);
}

.drafts-batch__count {
  font-size: 13px;
  color: #3b5a80;
}

.drafts-batch__count strong {
  color: #1f6feb;
  font-size: 15px;
  margin: 0 2px;
}

.drafts-batch__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.drafts-batch-fade-enter-active,
.drafts-batch-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.drafts-batch-fade-enter-from,
.drafts-batch-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ========== 表格卡 ========== */
.drafts-table-card .neon-card__surface--drafts {
  padding: 4px 6px 6px;
}

.drafts-loading {
  padding: 24px 20px;
}

.drafts-table {
  background: transparent;
}

.drafts-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.drafts-table :deep(th.el-table__cell) {
  background: transparent !important;
  color: #5f6b7a;
  font-weight: 600;
  font-size: 12px;
  letter-spacing: 0.4px;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(120, 170, 242, 0.18);
}

.drafts-table :deep(td.el-table__cell) {
  background: transparent !important;
  border-bottom: 1px dashed rgba(120, 170, 242, 0.12);
}

.drafts-table :deep(.el-table__row:hover > td.el-table__cell),
.drafts-table :deep(.el-table__row.hover-row > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.18) !important;
}

.drafts-table :deep(.el-table__body-wrapper) {
  background: transparent;
}

/* 固定列纯白实底，彻底遮挡水平滚动内容 */
.drafts-table :deep(.el-table__fixed-right),
.drafts-table :deep(.el-table__fixed) {
  background-color: #ffffff !important;
  background-image:
    radial-gradient(at 100% 0%, hsla(210, 100%, 99%, 0.95) 0%, transparent 60%),
    radial-gradient(at 0% 100%, hsla(210, 80%, 97%, 0.6) 0%, transparent 55%) !important;
}
.drafts-table :deep(.el-table__fixed-right::before),
.drafts-table :deep(.el-table__fixed::before) {
  display: none;
}
.drafts-table :deep(.el-table__fixed-right) {
  box-shadow: -8px 0 16px -8px rgba(48, 65, 86, 0.12);
}
.drafts-table :deep(.el-table__fixed-right .el-table__cell) {
  background: transparent !important;
}
.drafts-table :deep(.el-table__fixed-right .el-table__row:hover > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.22) !important;
}

/* ========== 字段 ========== */
.drafts-mono {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;
}

.drafts-muted {
  color: #97a3b7;
}

.drafts-desc {
  display: inline-block;
  max-width: 340px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #344054;
  font-size: 13px;
  line-height: 1.5;
  cursor: default;
  transition: color 0.15s ease;
}

.drafts-desc:hover {
  color: #1f6feb;
}

/* 语言标签（与题目列表 problems-lang 一致） */
.drafts-lang {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid transparent;
}
.drafts-lang--python { color: #3b7ad0; background: rgba(120, 170, 242, 0.14); border-color: rgba(120, 170, 242, 0.28); }
.drafts-lang--java   { color: #b97a3a; background: rgba(245, 184, 148, 0.2);  border-color: rgba(245, 184, 148, 0.38); }
.drafts-lang--cpp    { color: #8a83d9; background: rgba(168, 164, 230, 0.18); border-color: rgba(168, 164, 230, 0.32); }
.drafts-lang--c      { color: #5f6b7a; background: rgba(177, 187, 202, 0.18); border-color: rgba(177, 187, 202, 0.32); }
.drafts-lang--js     { color: #b97a3a; background: rgba(245, 216, 134, 0.22); border-color: rgba(245, 216, 134, 0.38); }
.drafts-lang--ts     { color: #3b7ad0; background: rgba(120, 170, 242, 0.16); border-color: rgba(120, 170, 242, 0.3); }
.drafts-lang--go     { color: #2f9482; background: rgba(123, 203, 192, 0.16); border-color: rgba(123, 203, 192, 0.32); }
.drafts-lang--other  { color: #5f6b7a; background: rgba(195, 220, 248, 0.2);  border-color: rgba(195, 220, 248, 0.38); }

/* ========== 状态（草稿始终是薰衣草色） ========== */
.drafts-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #8a83d9;
  background: rgba(168, 164, 230, 0.14);
  border: 1px solid rgba(168, 164, 230, 0.3);
}
.drafts-status__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #a8a4e6;
  box-shadow: 0 0 0 3px rgba(168, 164, 230, 0.25);
}

/* ========== 操作列 ========== */
.drafts-ops {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 2px 6px;
  flex-wrap: wrap;
}

/* ========== 分页 ========== */
.drafts-pagination {
  display: flex;
  justify-content: flex-end;
  padding: 14px 16px 10px;
}

/* ========== 描述 tooltip 保留白底样式 ========== */
.desc-tooltip-content {
  max-width: 520px;
  white-space: normal;
  color: #303133;
  font-size: 13px;
  line-height: 1.5;
}

.desc-tooltip-markdown {
  max-height: 420px;
  overflow-y: auto;
}

:deep(.el-popper),
:deep(.el-tooltip__popper),
:deep(.el-tooltip__popper .el-popper__arrow),
:deep(.el-popper.is-dark),
:deep(.el-popper.is-light) {
  background-color: #fff !important;
  border: 1px solid #e4e7ed !important;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1) !important;
}

:deep(.el-popper .el-tooltip__content) {
  background-color: #fff !important;
  box-shadow: none !important;
  padding: 8px 12px !important;
}

/* ========== 响应式 ========== */
@media (max-width: 768px) {
  .drafts-batch {
    flex-direction: column;
    align-items: stretch;
  }
  .drafts-batch__actions {
    justify-content: flex-end;
  }
}
</style>
