<template>
  <div class="app-container problems-page">
    <!-- 页头 -->
    <div class="problems-header">
      <div class="problems-header__title">
        <h2 class="problems-header__h2">
          题目列表
          <el-tag
            v-if="problems.length > 0"
            size="small"
            effect="light"
            class="problems-header__count"
          >
            共 {{ problems.length }} 题
          </el-tag>
        </h2>
        <p class="problems-header__sub">
          仅展示<strong>已发布</strong>的题目；解析或导入后默认为草稿，请在「我的草稿」中编辑并发布后再出现在此处。支持查看规则详情、导出或批量删除。
        </p>
      </div>
    </div>

    <!-- 筛选条 -->
    <div class="neon-card neon-card--problems">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--problems problems-toolbar">
        <el-input
          v-model="searchKeyword"
          placeholder="按 ID、标题或描述搜索"
          clearable
          :prefix-icon="Search"
          class="problems-toolbar__input"
          @keyup.enter="onSearch"
        />
        <el-select
          v-model="filterSubjectId"
          placeholder="按学科筛选"
          clearable
          class="problems-toolbar__select"
          :loading="loadingFilters"
          @change="onSubjectChange"
        >
          <el-option
            v-for="s in subjects"
            :key="s.id"
            :label="s.name + (s.code ? `（${s.code}）` : '')"
            :value="String(s.id)"
          />
        </el-select>
        <el-select
          v-model="filterChapterId"
          placeholder="按章节 / 知识点筛选"
          clearable
          class="problems-toolbar__select"
          :loading="loadingFilters"
        >
          <el-option
            v-for="c in chaptersForFilter"
            :key="c.id"
            :label="c.path || c.name"
            :value="String(c.id)"
          />
        </el-select>
        <el-select
          v-model="filterTagIds"
          placeholder="按标签筛选"
          clearable
          multiple
          collapse-tags
          collapse-tags-tooltip
          class="problems-toolbar__select problems-toolbar__select--wide"
          :loading="loadingFilters"
        >
          <el-option
            v-for="tag in tags"
            :key="tag.id"
            :label="tag.name"
            :value="tag.id"
          >
            <span class="problems-tag-option">
              <el-icon><PriceTag /></el-icon>
              <span>{{ tag.name }}</span>
            </span>
          </el-option>
        </el-select>
        <div class="problems-toolbar__actions">
          <el-button plain @click="onReset">重置</el-button>
          <el-button
            type="primary"
            :loading="loading"
            @click="onSearch"
          >
            查询
          </el-button>
        </div>
      </div>
    </div>

    <!-- 批量操作条（仅在有选中时展开） -->
    <transition name="problems-batch-fade">
      <div v-if="selectedRows.length > 0" class="problems-batch">
        <span class="problems-batch__count">
          已选中 <strong>{{ selectedRows.length }}</strong> 题
        </span>
        <div class="problems-batch__actions">
          <el-button
            type="primary"
            plain
            :loading="batchExporting"
            @click="batchExportSelected"
          >
            批量导出 JSON
          </el-button>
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
    <div class="neon-card neon-card--problems problems-table-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--problems">
        <div v-if="loading" class="problems-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty
          v-else-if="problems.length === 0"
          description="暂无题目，请先在「解析新题」或工作台完成题目解析"
          :image-size="80"
        />
        <template v-else>
          <el-table
            ref="tableRef"
            :data="pagedProblems"
            size="default"
            class="problems-table"
            :row-key="(row) => row.id"
            @selection-change="handleSelectionChange"
          >
            <el-table-column type="selection" width="46" :reserve-selection="false" />
            <el-table-column prop="id" label="ID" width="80" align="center">
              <template #default="{ row }">
                <span class="problems-mono problems-muted">#{{ row.id }}</span>
              </template>
            </el-table-column>
            <el-table-column label="题目描述" min-width="280">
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
                  <span class="problems-desc">
                    {{ plainPreview(row.description) }}
                  </span>
                </el-tooltip>
                <span v-else class="problems-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="语言" width="100" align="center">
              <template #default="{ row }">
                <span
                  v-if="row.solutionLanguage"
                  class="problems-lang"
                  :class="'problems-lang--' + langSlug(row.solutionLanguage)"
                >
                  {{ row.solutionLanguage }}
                </span>
                <span v-else class="problems-muted">—</span>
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
                <span v-else class="problems-muted">未关联</span>
              </template>
            </el-table-column>
            <el-table-column label="章节 / 知识点" width="180">
              <template #default="{ row }">
                <el-tag
                  v-if="row.chapter || row.category"
                  size="small"
                  effect="light"
                  round
                  :type="categoryTagType((row.chapter || row.category).id)"
                >
                  {{ (row.chapter || row.category).name }}
                </el-tag>
                <span v-else class="problems-muted">未归类</span>
              </template>
            </el-table-column>
            <el-table-column label="标签" min-width="200">
              <template #default="{ row }">
                <span v-if="!row.tags || row.tags.length === 0" class="problems-muted">
                  无
                </span>
                <template v-else>
                  <span
                    v-for="t in row.tags"
                    :key="t.id"
                    class="problems-pill"
                    :class="'problems-pill--' + pillBucket(t.id)"
                  >
                    {{ t.name }}
                  </span>
                </template>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="300" fixed="right" align="center">
              <template #default="{ row }">
                <div class="problems-ops">
                  <el-button
                    type="primary"
                    size="small"
                    link
                    :icon="Document"
                    @click="goToDetail(row.id)"
                  >
                    查看
                  </el-button>
                  <el-button
                    type="success"
                    size="small"
                    link
                    :icon="Download"
                    @click="exportRuleForProblem(row.id, 'json')"
                  >
                    JSON
                  </el-button>
                  <el-button
                    type="warning"
                    size="small"
                    link
                    :icon="Tickets"
                    @click="exportRuleForProblem(row.id, 'yaml')"
                  >
                    YAML
                  </el-button>
                  <el-popconfirm
                    title="确定删除此题目？规则将被标记失效"
                    confirm-button-text="删除"
                    cancel-button-text="取消"
                    confirm-button-type="danger"
                    @confirm="deleteProblem(row.id)"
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
            v-if="problems.length > 0"
            class="problems-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            :total="problems.length"
          />
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import http from '@/api/http';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Search, Document, Tickets, Delete, PriceTag, Download } from '@element-plus/icons-vue';
import { listCategories, listTags, listSubjects, listChapters } from '@/api/problem-meta';
import MarkdownContent from '@/components/MarkdownContent.vue';
import { plainTextPreview } from '@/utils/markdown';

const problems = ref([]);
const searchKeyword = ref('');
const loading = ref(false);
const loadingFilters = ref(false);
const router = useRouter();
const categories = ref([]);
const tags = ref([]);
const subjects = ref([]);
const chapters = ref([]);
const filterSubjectId = ref('');
const filterChapterId = ref('');
const filterTagIds = ref([]);

const chaptersForFilter = computed(() => {
  if (!filterSubjectId.value) return chapters.value;
  const sid = Number(filterSubjectId.value);
  return chapters.value.filter((c) => Number(c.subject_id) === sid);
});

function onSubjectChange() {
  if (!filterSubjectId.value) return;
  // 切换学科后，若当前选中的章节不属于该学科则清空
  if (filterChapterId.value) {
    const cur = chapters.value.find((c) => String(c.id) === String(filterChapterId.value));
    if (!cur || String(cur.subject_id) !== String(filterSubjectId.value)) {
      filterChapterId.value = '';
    }
  }
}
const tableRef = ref(null);
const selectedRows = ref([]);
const batchDeleting = ref(false);
const batchExporting = ref(false);
const pagination = reactive({
  page: 1,
  pageSize: 10,
});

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

/** 把常见语言名归一化到一个小集合，供 CSS class 着色 */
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

/** 分类按 id 取循环色系，让不同分类有稳定区分 */
const CATEGORY_TAG_TYPES = ['primary', 'success', 'warning', 'info', 'danger'];
function categoryTagType(id) {
  if (id === null || id === undefined) return 'info';
  return CATEGORY_TAG_TYPES[Number(id) % CATEGORY_TAG_TYPES.length];
}

/** 标签 pill 按 id 桶映射到 4 种马卡龙色 */
function pillBucket(id) {
  if (id === null || id === undefined) return 'blue';
  const buckets = ['blue', 'mint', 'lavender', 'peach'];
  return buckets[Number(id) % buckets.length];
}

async function loadProblems() {
  try {
    loading.value = true;
    const resp = await http.get('/api/problems', {
      params: {
        q: searchKeyword.value || undefined,
        subject_id: filterSubjectId.value || undefined,
        // 后端兼容 chapter_id（新）与 category_id（旧），优先用 chapter_id
        chapter_id: filterChapterId.value || undefined,
        tag_ids: (filterTagIds.value || []).join(',') || undefined,
      },
    });
    if (resp.data && resp.data.success) {
      problems.value = resp.data.data || [];
      pagination.page = 1;
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('加载问题列表失败');
  } finally {
    loading.value = false;
  }
}

function onSearch() {
  pagination.page = 1;
  loadProblems();
}

function onReset() {
  searchKeyword.value = '';
  filterSubjectId.value = '';
  filterChapterId.value = '';
  filterTagIds.value = [];
  pagination.page = 1;
  loadProblems();
}

async function loadFilters() {
  try {
    loadingFilters.value = true;
    const [catResp, tagResp, subjResp, chapResp] = await Promise.all([
      listCategories(),
      listTags(),
      listSubjects(),
      listChapters(),
    ]);
    if (catResp.data?.success) {
      categories.value = catResp.data.data || [];
    }
    if (tagResp.data?.success) {
      tags.value = tagResp.data.data || [];
    }
    if (subjResp.data?.success) {
      subjects.value = subjResp.data.data || [];
    }
    if (chapResp.data?.success) {
      chapters.value = chapResp.data.data || [];
    }
  } catch (err) {
    console.error(err);
  } finally {
    loadingFilters.value = false;
  }
}

function goToDetail(problemId) {
  router.push({ path: `/problems/${problemId}` });
}

async function exportRuleForProblem(problemId, format = 'json') {
  try {
    const resp = await http.post(
      '/api/export',
      { problem_id: problemId, format },
      { responseType: 'blob' }
    );
    const blob = resp.data;
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const ext = format === 'yaml' ? 'yaml' : format === 'xml' ? 'xml' : 'json';
    a.download = `problem_${problemId}_rule.${ext}`;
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

async function deleteProblem(problemId) {
  try {
    const resp = await http.delete(`/api/problems/${problemId}`);
    if (!resp?.data?.success) {
      throw new Error(resp?.data?.message || '删除失败');
    }
    ElMessage.success('题目已删除');
    loadProblems();
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || err.message || '删除失败或网络错误');
  }
}

async function batchExportSelected() {
  if (selectedRows.value.length === 0) return;
  try {
    batchExporting.value = true;
    const ids = selectedRows.value.map((r) => r.id);
    for (const id of ids) {
      // eslint-disable-next-line no-await-in-loop
      await exportRuleForProblem(id, 'json');
    }
  } finally {
    batchExporting.value = false;
  }
}

const pagedProblems = computed(() => {
  const start = (pagination.page - 1) * pagination.pageSize;
  const end = start + pagination.pageSize;
  return problems.value.slice(start, end);
});

async function batchDeleteSelected() {
  if (selectedRows.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedRows.value.length} 道题目吗？该题目的规则将被标记为失效。`,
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
      ElMessage.warning(`已删除 ${ok} 道，${fail} 道删除失败`);
    } else {
      ElMessage.success(`已删除 ${ok} 道题目`);
    }
    selectedRows.value = [];
    await loadProblems();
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
  if (problems.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除当前列表中的全部 ${problems.value.length} 道题目吗？该操作不可恢复，规则将被标记为失效。`,
      '全部删除',
      {
        confirmButtonText: '全部删除',
        cancelButtonText: '取消',
        type: 'warning',
      }
    );
    batchDeleting.value = true;
    const ids = problems.value.map((r) => r.id);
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
      ElMessage.warning(`已删除 ${ok} 道，${fail} 道删除失败`);
    } else {
      ElMessage.success(`已全部删除 ${ok} 道题目`);
    }
    selectedRows.value = [];
    await loadProblems();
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
  loadFilters();
  loadProblems();
});
</script>

<style lang="scss" scoped>
.problems-page {
  max-width: 1360px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* ========== 页头 ========== */
.problems-header {
  padding: 4px 6px 16px;
}

.problems-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.problems-header__h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.problems-header__count {
  font-weight: 500;
  border-color: rgba(120, 170, 242, 0.35);
  color: #5d90e0;
  background: rgba(195, 220, 248, 0.25);
}

.problems-header__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.5;
}

/* ========== 磨砂玻璃卡 ========== */
.neon-card--problems {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
}

.neon-card--problems + .neon-card--problems {
  margin-top: 14px;
}

.neon-card--problems .neon-card__border {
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

.neon-card__surface--problems {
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
.problems-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  padding: 14px 16px;
}

.problems-toolbar__input {
  width: 260px;
}
.problems-toolbar__select {
  width: 180px;
}
.problems-toolbar__select--wide {
  width: 260px;
}
.problems-toolbar__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.problems-tag-option {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

/* ========== 批量操作条 ========== */
.problems-batch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 14px;
  padding: 10px 16px;
  border-radius: 12px;
  background:
    linear-gradient(135deg, rgba(120, 170, 242, 0.14), rgba(168, 164, 230, 0.14));
  border: 1px solid rgba(120, 170, 242, 0.28);
  box-shadow: 0 4px 14px rgba(120, 170, 242, 0.14);
}

.problems-batch__count {
  font-size: 13px;
  color: #3b5a80;
}

.problems-batch__count strong {
  color: #1f6feb;
  font-size: 15px;
  margin: 0 2px;
}

.problems-batch__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.problems-batch-fade-enter-active,
.problems-batch-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.problems-batch-fade-enter-from,
.problems-batch-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ========== 表格卡 ========== */
.problems-table-card .neon-card__surface--problems {
  padding: 4px 6px 6px;
}

.problems-loading {
  padding: 24px 20px;
}

.problems-table {
  background: transparent;
}

.problems-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.problems-table :deep(th.el-table__cell) {
  background: transparent !important;
  color: #5f6b7a;
  font-weight: 600;
  font-size: 12px;
  letter-spacing: 0.4px;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(120, 170, 242, 0.18);
}

.problems-table :deep(td.el-table__cell) {
  background: transparent !important;
  border-bottom: 1px dashed rgba(120, 170, 242, 0.12);
}

.problems-table :deep(.el-table__row:hover > td.el-table__cell),
.problems-table :deep(.el-table__row.hover-row > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.18) !important;
}

.problems-table :deep(.el-table__body-wrapper) {
  background: transparent;
}

/* 固定列用纯白实底 + 微微蓝调径向光晕，完全遮挡水平滚动内容 */
.problems-table :deep(.el-table__fixed-right),
.problems-table :deep(.el-table__fixed) {
  background-color: #ffffff !important;
  background-image:
    radial-gradient(at 100% 0%, hsla(210, 100%, 99%, 0.95) 0%, transparent 60%),
    radial-gradient(at 0% 100%, hsla(210, 80%, 97%, 0.6) 0%, transparent 55%) !important;
}

.problems-table :deep(.el-table__fixed-right::before),
.problems-table :deep(.el-table__fixed::before) {
  display: none;
}

/* 固定列与主体之间的柔和过渡阴影，取代 Element 默认的硬线 */
.problems-table :deep(.el-table__fixed-right) {
  box-shadow: -8px 0 16px -8px rgba(48, 65, 86, 0.12);
}
.problems-table :deep(.el-table__fixed) {
  box-shadow: 8px 0 16px -8px rgba(48, 65, 86, 0.12);
}

/* 固定列内的单元格也要保持同步透明，避免双层叠底 */
.problems-table :deep(.el-table__fixed-right .el-table__cell),
.problems-table :deep(.el-table__fixed .el-table__cell) {
  background: transparent !important;
}

/* 固定列下 hover 行的高亮要能穿透过来 */
.problems-table :deep(.el-table__fixed-right .el-table__row:hover > td.el-table__cell),
.problems-table :deep(.el-table__fixed .el-table__row:hover > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.22) !important;
}

/* ========== 字段 ========== */
.problems-mono {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;
}

.problems-muted {
  color: #97a3b7;
}

.problems-desc {
  display: inline-block;
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #344054;
  font-size: 13px;
  line-height: 1.5;
  cursor: default;
  transition: color 0.15s ease;
}

.problems-desc:hover {
  color: #1f6feb;
}

/* ========== 语言 chip ========== */
.problems-lang {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 52px;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.3px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  border: 1px solid transparent;
  text-transform: lowercase;
}
.problems-lang--python { color: #3b7ad0; background: rgba(120, 170, 242, 0.14); border-color: rgba(120, 170, 242, 0.28); }
.problems-lang--java   { color: #b97a3a; background: rgba(245, 184, 148, 0.2);  border-color: rgba(245, 184, 148, 0.38); }
.problems-lang--cpp    { color: #8a83d9; background: rgba(168, 164, 230, 0.18); border-color: rgba(168, 164, 230, 0.32); }
.problems-lang--c      { color: #5f6b7a; background: rgba(177, 187, 202, 0.18); border-color: rgba(177, 187, 202, 0.32); }
.problems-lang--js     { color: #b97a3a; background: rgba(245, 216, 134, 0.22); border-color: rgba(245, 216, 134, 0.38); }
.problems-lang--ts     { color: #3b7ad0; background: rgba(120, 170, 242, 0.16); border-color: rgba(120, 170, 242, 0.3); }
.problems-lang--go     { color: #2f9482; background: rgba(123, 203, 192, 0.16); border-color: rgba(123, 203, 192, 0.32); }
.problems-lang--other  { color: #5f6b7a; background: rgba(195, 220, 248, 0.2);  border-color: rgba(195, 220, 248, 0.38); }

/* ========== 标签 pill（与分类 el-tag 区分：无边框、圆角胶囊） ========== */
.problems-pill {
  display: inline-block;
  margin: 2px 4px 2px 0;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 11px;
  line-height: 18px;
  font-weight: 500;
  letter-spacing: 0.2px;
  border: 1px solid transparent;
  white-space: nowrap;
}

.problems-pill--blue {
  color: #3b7ad0;
  background: rgba(120, 170, 242, 0.14);
  border-color: rgba(120, 170, 242, 0.28);
}
.problems-pill--mint {
  color: #2f9482;
  background: rgba(123, 203, 192, 0.14);
  border-color: rgba(123, 203, 192, 0.28);
}
.problems-pill--lavender {
  color: #8a83d9;
  background: rgba(168, 164, 230, 0.16);
  border-color: rgba(168, 164, 230, 0.3);
}
.problems-pill--peach {
  color: #b97a3a;
  background: rgba(245, 184, 148, 0.18);
  border-color: rgba(245, 184, 148, 0.35);
}

/* ========== 操作列 ========== */
.problems-ops {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: center;
  gap: 2px 6px;
}

/* ========== 分页 ========== */
.problems-pagination {
  display: flex;
  justify-content: flex-end;
  padding: 14px 16px 10px;
}

/* ========== 描述 tooltip（保留原有白底样式） ========== */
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
  .problems-toolbar__input,
  .problems-toolbar__select,
  .problems-toolbar__select--wide {
    width: 100%;
  }
  .problems-toolbar__actions {
    margin-left: 0;
    width: 100%;
    justify-content: flex-end;
  }
  .problems-batch {
    flex-direction: column;
    align-items: stretch;
  }
  .problems-batch__actions {
    justify-content: flex-end;
  }
}
</style>
