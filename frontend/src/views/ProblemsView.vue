<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>题目列表</span>
          <div class="header-actions">
            <template v-if="selectedRows.length > 0">
              <el-button
                type="danger"
                size="small"
                plain
                :loading="batchDeleting"
                @click="batchDeleteSelected"
              >
                删除选中 ({{ selectedRows.length }})
              </el-button>
              <el-button
                type="danger"
                size="small"
                plain
                :loading="batchDeleting"
                @click="deleteAll"
              >
                全部删除
              </el-button>
            </template>
            <el-button
              size="small"
              :loading="loading"
              :icon="Refresh"
              @click="loadProblems"
            >
              刷新
            </el-button>
          </div>
        </div>
      </template>

      <div class="toolbar">
        <div class="toolbar-left">
          <p class="muted">
            这里展示后端已记录的题目，可查看规则详情或直接导出该题目的规则。可按关键字、分类和标签快速筛选。
          </p>
          <div class="filters">
            <el-select
              v-model="filterCategoryId"
              placeholder="按分类筛选"
              clearable
              size="small"
              style="width: 180px"
              :loading="loadingFilters"
            >
              <el-option
                v-for="cat in categories"
                :key="cat.id"
                :label="cat.name"
                :value="String(cat.id)"
              />
            </el-select>
            <el-select
              v-model="filterTagIds"
              placeholder="按标签筛选"
              clearable
              multiple
              collapse-tags
              collapse-tags-tooltip
              size="small"
              style="width: 260px"
              :loading="loadingFilters"
            >
              <el-option
                v-for="tag in tags"
                :key="tag.id"
                :label="tag.name"
                :value="tag.id"
              >
                <span class="tag-option">
                  <el-icon><PriceTag /></el-icon>
                  <span class="tag-name">{{ tag.name }}</span>
                </span>
              </el-option>
            </el-select>
            <el-button type="primary" size="small" @click="loadProblems">
              应用筛选
            </el-button>
          </div>
        </div>
        <div class="search-box">
          <el-input
            v-model="searchKeyword"
            placeholder="按ID、标题或描述搜索"
            size="small"
            clearable
            @keyup.enter.native="loadProblems"
            style="width: 260px"
          >
            <template #append>
              <el-button :icon="Search" @click="loadProblems" />
            </template>
          </el-input>
        </div>
      </div>

      <div class="table-actions" style="margin-top: 8px">
        <el-button
          type="primary"
          size="small"
          :icon="Refresh"
          :loading="loading"
          @click="loadProblems"
        >
          刷新
        </el-button>
        <el-button
          v-if="selectedRows.length > 0"
          type="primary"
          size="small"
          plain
          :loading="batchExporting"
          @click="batchExportSelected"
          style="margin-left: 8px"
        >
          批量导出 JSON ({{ selectedRows.length }})
        </el-button>
        <el-button
          v-if="selectedRows.length > 0"
          type="danger"
          size="small"
          plain
          :loading="batchDeleting"
          @click="batchDeleteSelected"
          style="margin-left: 8px"
        >
          批量删除 ({{ selectedRows.length }})
        </el-button>
      </div>

      <el-skeleton v-if="loading" :rows="6" animated class="table-skeleton" />
      <el-empty
        v-else-if="problems.length === 0"
        description="暂无题目，请先在「解析新题」或工作台完成题目解析"
        :image-size="80"
      />
      <el-table
        v-else
        ref="tableRef"
        :data="pagedProblems"
        size="small"
        style="width: 100%; margin-top: 12px"
        stripe
        :row-key="(row) => row.id"
        @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" width="50" :reserve-selection="false" />
        <el-table-column prop="id" label="问题ID" width="100" />
        <el-table-column label="题目描述" min-width="260">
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
              <span class="desc-hover-text">
                {{ plainPreview(row.description) }}
              </span>
            </el-tooltip>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="语言" width="100">
          <template #default="{ row }">
            {{ row.solutionLanguage || '—' }}
          </template>
        </el-table-column>
        <el-table-column label="分类" width="140">
          <template #default="{ row }">
            <el-tag v-if="row.category" size="small">
              {{ row.category.name }}
            </el-tag>
            <span v-else class="muted">未分类</span>
          </template>
        </el-table-column>
        <el-table-column label="标签" min-width="180">
          <template #default="{ row }">
            <span v-if="!row.tags || row.tags.length === 0" class="muted">
              无
            </span>
            <el-tag
              v-else
              v-for="t in row.tags"
              :key="t.id"
              :type="'info'"
              size="small"
              class="problem-tag"
            >
              {{ t.name }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="380" fixed="right">
          <template #default="{ row }">
            <el-button
              type="primary"
              size="small"
              link
              :icon="Document"
              @click="goToDetail(row.id)"
            >
              查看规则
            </el-button>
            <el-button
              type="success"
              size="small"
              link
              :icon="Document"
              @click="exportRuleForProblem(row.id, 'json')"
            >
              导出 JSON
            </el-button>
            <el-button
              type="warning"
              size="small"
              link
              :icon="Tickets"
              @click="exportRuleForProblem(row.id, 'yaml')"
            >
              导出 YAML
            </el-button>
            <el-popconfirm
              title="确定要删除这个题目吗？该题目的规则将被标记为失效。"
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
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="problems.length > 0"
        class="pagination"
        background
        layout="total, prev, pager, next, sizes"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 30, 40, 50, 100]"
        :total="problems.length"
        style="margin-top: 12px; text-align: right"
      />
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import http from '@/api/http';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Refresh, Search, Document, Tickets, Delete, PriceTag } from '@element-plus/icons-vue';
import { listCategories, listTags } from '@/api/problem-meta';
import MarkdownContent from '@/components/MarkdownContent.vue';
import { plainTextPreview } from '@/utils/markdown';

const problems = ref([]);
const searchKeyword = ref('');
const loading = ref(false);
const loadingFilters = ref(false);
const router = useRouter();
const categories = ref([]);
const tags = ref([]);
const filterCategoryId = ref('');
const filterTagIds = ref([]);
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

function plainPreview(text) {
  return plainTextPreview(text, 120);
}

async function loadProblems() {
  try {
    loading.value = true;
    const resp = await http.get('/api/problems', {
      params: {
        q: searchKeyword.value || undefined,
        category_id: filterCategoryId.value || undefined,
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

async function loadFilters() {
  try {
    loadingFilters.value = true;
    const [catResp, tagResp] = await Promise.all([listCategories(), listTags()]);
    if (catResp.data?.success) {
      categories.value = catResp.data.data || [];
    }
    if (tagResp.data?.success) {
      tags.value = tagResp.data.data || [];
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
    await http.delete(`/api/problems/${problemId}`);
    ElMessage.success('题目已删除');
    loadProblems();
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '删除失败或网络错误');
  }
}

async function batchExportSelected() {
  if (selectedRows.value.length === 0) return;
  try {
    batchExporting.value = true;
    const ids = selectedRows.value.map((r) => r.id);
    for (const id of ids) {
      // 逐个导出选中的题目为 JSON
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
        await http.delete(`/api/problems/${id}`);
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
        await http.delete(`/api/problems/${id}`);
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
.card {
  border-radius: 4px;
  border: 1px solid #e6ebf5;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
  font-size: 15px;
  color: #303133;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.muted {
  font-size: 13px;
  color: #909399;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.toolbar-left {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.filters {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.search-box {
  flex-shrink: 0;
}

.tag-option {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.tag-name {
  display: inline-block;
}

.problem-tag {
  margin-right: 4px;
  margin-bottom: 2px;
}

.desc-hover-text {
  display: inline-block;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #606266;
  transition: color 0.15s ease;
  cursor: default;
}

.desc-tooltip-content {
  max-width: 520px;
  white-space: normal;
  color: #1f6feb; /* 深蓝色 */
  font-size: 13px;
  line-height: 1.5;
}

.desc-tooltip-markdown {
  color: #303133;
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

.table-skeleton {
  margin-top: 12px;
}
</style>

