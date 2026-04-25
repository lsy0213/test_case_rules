<template>
  <div class="app-container">
    <el-card shadow="hover" class="card ui-card-lift">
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
      <el-empty v-else-if="templates.length === 0" description="暂无模板，可点击「新建模板」添加；若数据库未建 rule_templates 表请先执行 schema 脚本" />
      <el-table v-else :data="pagedTemplates" size="small" row-key="id" style="width: 100%; margin-top: 12px">
        <el-table-column prop="id" label="ID" width="70" align="center">
          <template #default="{ row }">
            <span class="tpl-mono">#{{ row.id }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="模板名称" min-width="180">
          <template #default="{ row }">
            <div class="tpl-name-cell">
              <span class="tpl-name-cell__name">{{ row.name }}</span>
              <span v-if="row.creator_name" class="tpl-name-cell__creator">
                <el-icon><User /></el-icon>
                by {{ row.creator_name }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.category" size="small" effect="plain">
              {{ row.category }}
            </el-tag>
            <span v-else class="tpl-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column prop="use_count" label="使用次数" width="100" sortable align="center">
          <template #default="{ row }">
            <span class="tpl-mono">{{ row.use_count || 0 }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="rating" label="评分" width="150">
          <template #default="{ row }">
            <el-rate
              :model-value="Number(row.rating) || 0"
              disabled
              show-score
              text-color="#ff9900"
              :max="5"
              size="small"
            />
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="110" align="center">
          <template #default="{ row }">
            <el-tooltip
              :content="row.is_active ? '点击停用该模板' : '点击启用该模板'"
              placement="top"
              :show-after="200"
            >
              <el-switch
                :model-value="!!row.is_active"
                :loading="!!row.__toggling"
                active-text="启用"
                inactive-text="停用"
                inline-prompt
                style="--el-switch-on-color: #2ab890; --el-switch-off-color: #c0c4cc;"
                @change="(val) => toggleActive(row, val)"
              />
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170">
          <template #default="{ row }">
            <span class="tpl-muted">{{ row.created_at }}</span>
          </template>
        </el-table-column>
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
import { Refresh, DocumentAdd, User } from '@element-plus/icons-vue';
import { listTemplates, deleteTemplate, updateTemplate } from '@/api/template';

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
      templates.value = Array.isArray(resp.data.data) ? resp.data.data : [];
    } else {
      templates.value = [];
      const msg = resp.data?.message || '加载模板列表失败';
      ElMessage.warning(msg);
    }
  } catch (err) {
    console.error(err);
    templates.value = [];
    const status = err.response?.status;
    if (status === 401) {
      ElMessage.warning('请先登录后再查看规则模板');
    } else {
      ElMessage.error(err.response?.data?.message || '加载失败，请确认后端已启动且已登录');
    }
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

async function toggleActive(row, nextValue) {
  if (!row?.id) return;
  // 备份旧值，失败时回滚
  const prev = !!row.is_active;
  row.__toggling = true;
  try {
    const resp = await updateTemplate(row.id, { is_active: !!nextValue });
    if (resp.data?.success) {
      row.is_active = !!nextValue;
      ElMessage.success(nextValue ? '已启用' : '已停用');
    } else {
      row.is_active = prev;
      ElMessage.error(resp.data?.message || '操作失败');
    }
  } catch (err) {
    console.error(err);
    row.is_active = prev;
    ElMessage.error(err.response?.data?.message || '操作失败');
  } finally {
    row.__toggling = false;
  }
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
    ElMessage.error(err.response?.data?.message || '删除失败');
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

/* 模板名称单元格：名称 + 创建者副文本 */
.tpl-name-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;

  &__name {
    font-weight: 500;
    color: #1f2937;
    word-break: break-word;
  }

  &__creator {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: #8fa1c2;

    .el-icon {
      font-size: 11px;
    }
  }
}

.tpl-mono {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  color: #3b5a80;
  font-size: 12.5px;
}

.tpl-muted {
  color: #a0aec0;
  font-size: 12.5px;
}
</style>
