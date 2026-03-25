<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>规则模板库</span>
          <div class="header-actions">
            <el-button
              size="small"
              :loading="loading"
              :icon="Refresh"
              @click="loadTemplates"
            >
              刷新
            </el-button>
            <el-button
              type="primary"
              size="small"
              :icon="DocumentAdd"
              @click="goCreate"
            >
              新建模板
            </el-button>
          </div>
        </div>
      </template>

      <div class="toolbar">
        <el-input
          v-model="searchName"
          placeholder="搜索模板名称"
          clearable
          style="width: 200px"
          @keyup.enter="loadTemplates"
        />
        <el-select
          v-model="filterCategory"
          placeholder="分类"
          clearable
          style="width: 140px"
        >
          <el-option label="array" value="array" />
          <el-option label="matrix" value="matrix" />
          <el-option label="string" value="string" />
          <el-option label="number" value="number" />
          <el-option label="其他" value="other" />
        </el-select>
        <el-button type="primary" @click="loadTemplates">查询</el-button>
      </div>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="5" animated />
      </div>
      <el-empty v-else-if="templates.length === 0" description="暂无模板数据，后端接口就绪后将在此展示" />
      <el-table v-else :data="pagedTemplates" size="small" style="width: 100%; margin-top: 12px">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" label="模板名称" min-width="140" />
        <el-table-column prop="category" label="分类" width="100" />
        <el-table-column prop="use_count" label="使用次数" width="100" sortable />
        <el-table-column prop="rating" label="评分" width="90">
          <template #default="{ row }">
            <el-rate :model-value="Number(row.rating) || 0" disabled show-score text-color="#ff9900" :max="5" size="small" />
          </template>
        </el-table-column>
        <el-table-column prop="is_builtin" label="内置" width="70">
          <template #default="{ row }">
            <el-tag v-if="row.is_builtin" type="info" size="small">是</el-tag>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" link @click="goDetail(row.id)">
              查看
            </el-button>
            <el-button type="primary" size="small" link @click="goEdit(row.id)">
              编辑
            </el-button>
            <el-button type="danger" size="small" link @click="confirmDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="templates.length > 0"
        class="pagination"
        background
        layout="total, prev, pager, next, sizes"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 30, 40, 50, 100]"
        :total="templates.length"
        style="margin-top: 12px; text-align: right"
      />
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Refresh, DocumentAdd } from '@element-plus/icons-vue';
import { listTemplates, deleteTemplate } from '@/api/template';

const router = useRouter();
const loading = ref(false);
const templates = ref([]);
const pagination = ref({
  page: 1,
  pageSize: 10,
});
const searchName = ref('');
const filterCategory = ref('');

async function loadTemplates() {
  try {
    loading.value = true;
    const resp = await listTemplates({
      name: searchName.value || undefined,
      category: filterCategory.value || undefined,
    });
    if (resp.data?.success) {
      templates.value = resp.data.data || [];
    } else {
      templates.value = [];
      if (resp.status === 404 || resp.response?.status === 404) {
        ElMessage.info('规则模板接口尚未实现');
      }
    }
  } catch (err) {
    console.error(err);
    templates.value = [];
    ElMessage.error('加载失败，接口可能未就绪');
  } finally {
    loading.value = false;
  }
}

const pagedTemplates = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return templates.value.slice(start, end);
});

function goCreate() {
  router.push({ name: 'templateCreate' });
}

function goDetail(id) {
  router.push({ name: 'templateDetail', params: { id } });
}

function goEdit(id) {
  router.push({ name: 'templateEdit', params: { id } });
}

async function confirmDelete(row) {
  if (!row?.id) return;
  try {
    await ElMessageBox.confirm(
      `确认要删除模板「${row.name}」吗？此操作仅会将其标记为停用。`,
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      },
    );
  } catch {
    return;
  }
  try {
    const resp = await deleteTemplate(row.id);
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '已删除');
      await loadTemplates();
    } else {
      ElMessage.error(resp.data?.message || '删除失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('删除失败，接口可能未就绪');
  }
}

onMounted(() => {
  loadTemplates();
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
  gap: 8px;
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
