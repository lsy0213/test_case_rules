<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>操作日志</span>
          <el-button size="small" :loading="loading" @click="loadList">刷新</el-button>
        </div>
      </template>

      <div class="toolbar">
        <el-input
          v-model="filterAction"
          placeholder="操作类型"
          clearable
          style="width: 160px"
          @keyup.enter="loadList"
        />
        <el-select v-model="filterTargetType" placeholder="目标类型" clearable style="width: 140px">
          <el-option label="problem" value="problem" />
          <el-option label="rule" value="rule" />
          <el-option label="template" value="template" />
        </el-select>
        <el-button type="primary" @click="loadList">查询</el-button>
      </div>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="5" animated />
      </div>
      <el-empty v-else-if="list.length === 0" description="暂无操作日志，后端接口就绪后将在此展示" />
      <el-table
        v-else
        :data="pagedList"
        size="small"
        style="width: 100%; margin-top: 12px"
      >
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="user_id" label="用户ID" width="90" />
        <el-table-column prop="action" label="操作" width="120" />
        <el-table-column prop="target_type" label="目标类型" width="100" />
        <el-table-column prop="target_id" label="目标ID" width="90" />
        <el-table-column prop="method" label="方法" width="80" />
        <el-table-column prop="ip_address" label="IP" width="140" />
        <el-table-column prop="status_code" label="状态码" width="90" />
        <el-table-column prop="created_at" label="时间" width="180" />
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
import { ElMessage } from 'element-plus';
import { listOperationLogs } from '@/api/operation';

const loading = ref(false);
const list = ref([]);
const filterAction = ref('');
const filterTargetType = ref('');
const pagination = ref({
  page: 1,
  pageSize: 10,
});

async function loadList() {
  try {
    loading.value = true;
    const resp = await listOperationLogs({
      action: filterAction.value || undefined,
      target_type: filterTargetType.value || undefined,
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
