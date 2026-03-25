<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>规则版本历史</span>
          <el-button size="small" :loading="loading" @click="loadVersions">刷新</el-button>
        </div>
      </template>

      <div class="toolbar">
        <el-input
          v-model="problemIdFilter"
          placeholder="题目ID"
          clearable
          style="width: 160px"
          @keyup.enter="loadVersions"
        />
        <el-button type="primary" @click="loadVersions">查询</el-button>
      </div>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="5" animated />
      </div>
      <el-empty v-else-if="versions.length === 0" description="暂无版本记录，后端接口就绪后将在此展示" />
      <el-table v-else :data="pagedVersions" size="small" style="width: 100%; margin-top: 12px">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="problem_id" label="题目ID" width="100" />
        <el-table-column prop="version_number" label="版本号" width="100" />
        <el-table-column prop="version_name" label="版本名" width="120" />
        <el-table-column prop="change_type" label="变更类型" width="100">
          <template #default="{ row }">
            {{ changeTypeMap[row.change_type] || row.change_type }}
          </template>
        </el-table-column>
        <el-table-column prop="validation_status" label="校验状态" width="100">
          <template #default="{ row }">
            <el-tag
              :type="row.validation_status === 'passed' ? 'success' : row.validation_status === 'failed' ? 'danger' : 'info'"
              size="small"
            >
              {{ validationMap[row.validation_status] || row.validation_status || '—' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="change_summary" label="变更说明" min-width="180" show-overflow-tooltip />
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="openView(row)">
              查看详情
            </el-button>
            <el-button type="info" size="small" @click="openDiff(row)">
              对比当前
            </el-button>
            <el-button type="warning" size="small" @click="doRollback(row)">
              回滚
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="versions.length > 0"
        class="pagination"
        background
        layout="total, prev, pager, next, sizes"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 30, 40, 50, 100]"
        :total="versions.length"
        style="margin-top: 12px; text-align: right"
      />
    </el-card>

    <el-dialog v-model="viewDialogVisible" title="版本详情" width="70%">
      <div v-if="viewVersionInfo" class="muted" style="margin-bottom: 8px">
        版本 ID：{{ viewVersionInfo.id }}，
        题目 ID：{{ viewVersionInfo.problem_id }}，
        版本号：v{{ viewVersionInfo.version_number }}
      </div>
      <el-input
        type="textarea"
        :rows="22"
        :model-value="viewJson"
        readonly
        spellcheck="false"
      />
    </el-dialog>

    <el-dialog v-model="diffDialogVisible" title="版本对比" width="80%">
      <div class="compare-dialog">
        <div class="json-container">
          <div class="json-pane">
            <h4>历史版本（ID: {{ diffInfo?.versionId || '-' }}）</h4>
            <el-input
              type="textarea"
              :rows="20"
              :model-value="diffOldJson"
              readonly
              spellcheck="false"
            />
          </div>
          <div class="json-pane">
            <h4>当前规则（题目 ID: {{ diffInfo?.problemId || '-' }}）</h4>
            <el-input
              type="textarea"
              :rows="20"
              :model-value="diffCurrentJson"
              readonly
              spellcheck="false"
            />
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { ElMessage } from 'element-plus';
import { listVersions, getVersion, rollbackVersion } from '@/api/version';
import http from '@/api/http';

const loading = ref(false);
const versions = ref([]);
const pagination = ref({
  page: 1,
  pageSize: 10,
});
const problemIdFilter = ref('');

const changeTypeMap = { major: '主版本', minor: '小版本', patch: '补丁' };
const validationMap = { pending: '待校验', passed: '通过', failed: '失败' };

const viewDialogVisible = ref(false);
const viewJson = ref('');
const viewVersionInfo = ref(null);

const diffDialogVisible = ref(false);
const diffOldJson = ref('');
const diffCurrentJson = ref('');
const diffInfo = ref(null);

async function loadVersions() {
  try {
    loading.value = true;
    const resp = await listVersions({
      problem_id: problemIdFilter.value || undefined,
    });
    if (resp.data?.success) {
      versions.value = resp.data.data || [];
      pagination.value.page = 1;
    } else {
      versions.value = [];
    }
  } catch (err) {
    console.error(err);
    versions.value = [];
    ElMessage.error('加载失败，接口可能未就绪');
  } finally {
    loading.value = false;
  }
}

const pagedVersions = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return versions.value.slice(start, end);
});

async function openView(row) {
  if (!row?.id) return;
  try {
    const resp = await getVersion(row.id);
    if (resp.data?.success && resp.data.data) {
      const data = resp.data.data;
      viewVersionInfo.value = data;
      const snapshot = data.rule_json || data.rule || null;
      viewJson.value = snapshot ? JSON.stringify(snapshot, null, 2) : '（该版本没有规则快照）';
      viewDialogVisible.value = true;
    } else {
      ElMessage.error(resp.data?.message || '获取版本详情失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('获取版本详情失败或网络错误');
  }
}

async function openDiff(row) {
  if (!row?.id || !row.problem_id) return;
  try {
    const [verResp, curResp] = await Promise.all([
      getVersion(row.id),
      http.get(`/api/problems/${row.problem_id}`),
    ]);
    if (!verResp.data?.success || !verResp.data.data) {
      ElMessage.error(verResp.data?.message || '获取历史版本失败');
      return;
    }
    if (!curResp.data?.success || !curResp.data.data) {
      ElMessage.error(curResp.data?.message || '获取当前规则失败');
      return;
    }
    const verData = verResp.data.data;
    const snapshot = verData.rule_json || verData.rule || null;
    if (!snapshot) {
      ElMessage.warning('该版本没有规则快照');
      return;
    }
    diffInfo.value = {
      versionId: verData.id,
      problemId: row.problem_id,
    };
    diffOldJson.value = JSON.stringify(snapshot, null, 2);
    const currentRule = curResp.data.data.rule || null;
    diffCurrentJson.value = currentRule ? JSON.stringify(currentRule, null, 2) : '（当前规则为空）';
    diffDialogVisible.value = true;
  } catch (err) {
    console.error(err);
    ElMessage.error('对比失败或网络错误');
  }
}

async function doRollback(row) {
  if (!row?.id) return;
  try {
    const resp = await rollbackVersion(row.id);
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '已回滚到该版本');
      await loadVersions();
    } else {
      ElMessage.error(resp.data?.message || '回滚失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '回滚失败或网络错误');
  }
}

onMounted(() => {
  loadVersions();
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

.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
}

.loading-wrap {
  padding: 16px 0;
}

.compare-dialog {
  .json-container {
    display: flex;
    gap: 12px;
  }
  .json-pane {
    flex: 1;
  }
}
</style>
