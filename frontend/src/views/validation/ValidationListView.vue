<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>规则校验记录</span>
          <el-button size="small" :loading="loading" @click="loadList">刷新</el-button>
        </div>
      </template>

      <div class="toolbar">
        <el-select v-model="filterType" placeholder="校验类型" clearable style="width: 160px">
          <el-option label="完整性" value="completeness" />
          <el-option label="一致性" value="consistency" />
          <el-option label="冲突" value="conflict" />
          <el-option label="逻辑" value="logic" />
          <el-option label="相似度" value="similarity" />
          <el-option label="大模型辅助" value="llm" />
        </el-select>
        <el-select v-model="filterStatus" placeholder="状态" clearable style="width: 120px">
          <el-option label="通过" value="passed" />
          <el-option label="失败" value="failed" />
          <el-option label="警告" value="warning" />
        </el-select>
        <el-button type="primary" @click="loadList">查询</el-button>
      </div>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="5" animated />
      </div>
      <el-empty v-else-if="list.length === 0" description="暂无校验记录，后端接口就绪后将在此展示" />
      <el-table v-else :data="pagedList" size="small" style="width: 100%; margin-top: 12px">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="problem_id" label="题目ID" width="100" />
        <el-table-column prop="validation_type" label="校验类型" width="120">
          <template #default="{ row }">
            {{ typeMap[row.validation_type] || row.validation_type }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag
              :type="row.status === 'passed' ? 'success' : row.status === 'failed' ? 'danger' : 'warning'"
              size="small"
            >
              {{ statusMap[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="score" label="得分" width="90" />
        <el-table-column prop="result_summary" label="摘要" min-width="180" show-overflow-tooltip />
        <el-table-column prop="validated_at" label="校验时间" width="180" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" link @click="goReport(row.id)">
              报告
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="list.length > 0"
        class="pagination"
        background
        layout="total, prev, pager, next, sizes"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 30, 40, 50, 100]"
        :total="list.length"
        style="margin-top: 12px; text-align: right"
      />
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { listValidations } from '@/api/validation';

const router = useRouter();
const loading = ref(false);
const list = ref([]);
const filterType = ref('');
const filterStatus = ref('');
const pagination = ref({
  page: 1,
  pageSize: 10,
});

const typeMap = {
  completeness: '完整性',
  consistency: '一致性',
  conflict: '冲突',
  logic: '逻辑',
  similarity: '相似度',
  llm: '大模型辅助',
};
const statusMap = { passed: '通过', failed: '失败', warning: '警告' };

async function loadList() {
  try {
    loading.value = true;
    const resp = await listValidations({
      validation_type: filterType.value || undefined,
      status: filterStatus.value || undefined,
    });
    if (resp.data?.success) {
      list.value = resp.data.data || [];
      pagination.value.page = 1;
    } else {
      list.value = [];
    }
  } catch (err) {
    console.error(err);
    list.value = [];
    ElMessage.error('加载失败，接口可能未就绪');
  } finally {
    loading.value = false;
  }
}

function goReport(id) {
  router.push({ name: 'validationReport', params: { id } });
}

const pagedList = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return list.value.slice(start, end);
});

onMounted(() => {
  loadList();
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
</style>
