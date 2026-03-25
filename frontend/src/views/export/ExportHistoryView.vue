<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>导出记录</span>
          <el-button size="small" :loading="loading" @click="loadList">刷新</el-button>
        </div>
      </template>

      <p class="desc">
        导出记录基于系统操作日志生成，展示每次导出规则 JSON 的题目ID、格式、操作人和时间。可在下方按题目ID或格式进行快速筛选。
      </p>

      <div class="toolbar">
        <el-input
          v-model="filters.problemId"
          placeholder="按题目ID筛选"
          clearable
          style="width: 180px"
        />
        <el-select
          v-model="filters.format"
          placeholder="全部格式"
          clearable
          style="width: 140px"
        >
          <el-option label="JSON" value="json" />
          <el-option label="ZIP（历史记录）" value="zip" />
        </el-select>
      </div>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="4" animated />
      </div>
      <el-empty v-else-if="list.length === 0" description="暂无导出记录" />
      <el-table
        v-else
        :data="pagedList"
        size="small"
        style="width: 100%; margin-top: 12px"
      >
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="problem_id" label="题目ID" width="120" />
        <el-table-column prop="format" label="格式" width="120">
          <template #default="{ row }">
            <el-tag v-if="row.format === 'json'" size="small" type="success">JSON</el-tag>
            <el-tag v-else size="small" type="info">ZIP</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作人" width="140">
          <template #default="{ row }">
            {{ row.user_name || row.user_id || '—' }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="导出时间" width="200" />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.problem_id"
              type="primary"
              link
              size="small"
              @click="goToProblem(row.problem_id)"
            >
              查看规则
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="filteredList.length > 0"
        class="pagination"
        background
        layout="total, prev, pager, next, sizes"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 30, 40, 50, 100]"
        :total="filteredList.length"
        style="margin-top: 12px; text-align: right"
      />
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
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

.desc {
  color: #606266;
  font-size: 14px;
  margin-bottom: 12px;
}

.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 8px;
}

.loading-wrap {
  padding: 16px 0;
}
</style>
