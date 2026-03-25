<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>批量解析新题（Excel 导入）</span>
        </div>
      </template>

      <p class="muted">
        请上传包含 <code>description</code>（必填）、<code>solutionLanguage</code>（可选）、
        <code>tags</code>（可选）列的 Excel 文件，每行一题。系统会自动解析题目并保存为草稿。
      </p>

      <el-upload
        class="upload-block"
        :http-request="handleBatchImport"
        :show-file-list="false"
        accept=".xlsx,.xls"
      >
        <el-button type="primary" :loading="importLoading">
          选择 Excel 并开始导入
        </el-button>
      </el-upload>

      <div v-if="importResults.length" style="margin-top: 20px">
        <h4>导入结果</h4>
        <div v-if="selectedRows.length" style="margin-bottom: 8px">
          <el-button
            type="primary"
            size="small"
            :loading="batchExporting"
            @click="batchExport"
          >
            批量导出选中 JSON ({{ selectedRows.length }})
          </el-button>
        </div>
        <el-table
          :data="pagedImportResults"
          size="small"
          border
          row-key="row"
          @selection-change="handleSelectionChange"
        >
          <el-table-column type="selection" width="50" />
          <el-table-column prop="row" label="行号" width="80" />
          <el-table-column prop="problemId" label="题目ID" width="100" />
          <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
          <el-table-column prop="status" label="状态" width="80">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === 'ok' ? 'success' : 'danger'">
                {{ row.status === 'ok' ? '成功' : '失败' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="message" label="说明" min-width="220" show-overflow-tooltip />
          <el-table-column label="操作" width="180">
            <template #default="{ row }">
              <div class="op-buttons">
                <el-button
                  v-if="row.status === 'ok' && row.problemId"
                  type="primary"
                  size="small"
                  text
                  @click="goToDetail(row.problemId)"
                >
                  查看规则
                </el-button>
                <el-button
                  v-if="row.status === 'ok' && row.problemId"
                  type="success"
                  size="small"
                  text
                  @click="exportRule(row.problemId)"
                >
                  导出 JSON
                </el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="footer-hint" style="margin-top: 16px">
        <p class="muted">
          导入成功的题目会出现在
          <el-link type="primary" :underline="false" @click="goToDrafts">「我的草稿」</el-link>
          列表中，可在那里查看规则详情并继续编辑。
        </p>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import http from '@/api/http';

const router = useRouter();
const importLoading = ref(false);
const importResults = ref([]);
const selectedRows = ref([]);
const batchExporting = ref(false);
const pagination = ref({
  page: 1,
  pageSize: 10,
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
      pagination.value.page = 1;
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

function goToDrafts() {
  router.push({ name: 'myDrafts' });
}

function goToDetail(problemId) {
  if (!problemId) return;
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
    // 顺序导出选中且导入成功的题目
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

const pagedImportResults = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return importResults.value.slice(start, end);
});
</script>

<style lang="scss" scoped>
.card {
  border-radius: 4px;
  border: 1px solid #e6ebf5;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
  font-size: 15px;
  color: #303133;
}

.muted {
  color: #909399;
}

.upload-block {
  margin-top: 12px;
}
</style>

