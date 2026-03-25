<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>我的草稿</span>
          <div class="header-actions">
            <el-button
              size="small"
              type="primary"
              :loading="importLoading"
              @click="importDialogVisible = true"
            >
              批量导入 Excel
            </el-button>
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
            <el-button size="small" :loading="loading" @click="loadDrafts">刷新</el-button>
          </div>
        </div>
      </template>

      <p class="muted">
        这里只展示当前登录用户创建且状态为草稿（draft）的题目。可从这里跳转到规则详情继续编辑。
      </p>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="5" animated />
      </div>
      <el-empty
        v-else-if="drafts.length === 0"
        description="暂无草稿，可在工作台或解析新题后保存题目以形成草稿。"
      />
      <el-table
        v-else
        :data="pagedDrafts"
        size="small"
        style="width: 100%; margin-top: 12px"
        :row-key="(row) => row.id"
        @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" width="50" :reserve-selection="false" />
        <el-table-column prop="id" label="题目ID" width="100" />
        <el-table-column label="描述" min-width="260">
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
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column prop="updated_at" label="最近修改时间" width="180" />
        <el-table-column label="操作" width="320" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" link @click="goDetail(row.id)">
              规则详情
            </el-button>
            <el-popconfirm
              title="确定要删除这个草稿吗？删除后不可恢复。"
              confirm-button-text="删除"
              cancel-button-text="取消"
              confirm-button-type="danger"
              @confirm="deleteDraft(row.id)"
            >
              <template #reference>
                <el-button type="danger" size="small" link>删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <!-- 批量导入对话框 -->
      <el-dialog
        v-model="importDialogVisible"
        title="批量导入题目（Excel）"
        width="520px"
      >
        <p class="muted" style="margin-bottom: 12px">
          请上传包含 <code>description</code>（必填）、<code>solutionLanguage</code>（可选）、
          <code>tags</code>（可选）列的 Excel 文件，每行一题。
        </p>
        <el-upload
          :http-request="handleBatchImport"
          :show-file-list="false"
          accept=".xlsx,.xls"
        >
          <el-button type="primary" :loading="importLoading">
            选择 Excel 并开始导入
          </el-button>
        </el-upload>
        <div v-if="importResults.length" style="margin-top: 16px">
          <h4 style="margin-bottom: 8px">导入结果</h4>
          <el-table :data="importResults" size="small" border>
            <el-table-column prop="row" label="行号" width="80" />
            <el-table-column prop="problemId" label="题目ID" width="100" />
            <el-table-column prop="title" label="标题" min-width="160" />
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{ row }">
                <el-tag
                  size="small"
                  :type="row.status === 'ok' ? 'success' : 'danger'"
                >
                  {{ row.status === 'ok' ? '成功' : '失败' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="message" label="说明" min-width="200" show-overflow-tooltip />
          </el-table>
        </div>
        <template #footer>
          <el-button @click="importDialogVisible = false">关闭</el-button>
        </template>
      </el-dialog>
    </el-card>
    <el-pagination
      v-if="drafts.length > 0"
      class="pagination"
      background
      layout="total, prev, pager, next, sizes"
      v-model:current-page="pagination.page"
      v-model:page-size="pagination.pageSize"
      :page-sizes="[10, 20, 30, 40, 50, 100]"
      :total="drafts.length"
      style="margin-top: 12px; text-align: right"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import http from '@/api/http';
import MarkdownContent from '@/components/MarkdownContent.vue';
import { plainTextPreview } from '@/utils/markdown';

const router = useRouter();
const loading = ref(false);
const drafts = ref([]);
const selectedRows = ref([]);
const batchDeleting = ref(false);
const pagination = ref({
  page: 1,
  pageSize: 10,
});
const importDialogVisible = ref(false);
const importLoading = ref(false);
const importResults = ref([]);

function handleSelectionChange(rows) {
  selectedRows.value = rows || [];
}

function plainPreview(text) {
  return plainTextPreview(text, 120);
}

async function loadDrafts() {
  try {
    loading.value = true;
    const resp = await http.get('/api/my-drafts');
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

const pagedDrafts = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return drafts.value.slice(start, end);
});

async function handleBatchImport(options) {
  const file = options.file;
  if (!file) return;
  try {
    importLoading.value = true;
    importResults.value = [];
    const formData = new FormData();
    formData.append('file', file);
    const resp = await http.post('/api/analyze-batch', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    if (resp.data?.success) {
      importResults.value = resp.data.data || [];
      const okCount = importResults.value.filter((r) => r.status === 'ok').length;
      ElMessage.success(`导入完成，成功解析 ${okCount} 道题目`);
      loadDrafts();
    } else {
      ElMessage.error(resp.data?.message || '批量导入失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '批量导入失败或网络错误');
  } finally {
    importLoading.value = false;
  }
}

function goDetail(id) {
  router.push({ name: 'problemDetail', params: { id } });
}

async function deleteDraft(id) {
  try {
    await http.delete(`/api/problems/${id}`);
    ElMessage.success('草稿已删除');
    loadDrafts();
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '删除失败或网络错误');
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
        await http.delete(`/api/problems/${id}`);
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
        await http.delete(`/api/problems/${id}`);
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
  loadDrafts();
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

.loading-wrap {
  padding: 16px 0;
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

.desc-hover-text:hover {
  color: #1f6feb; /* 深蓝色 */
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
</style>

