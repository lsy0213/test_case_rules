<template>
  <el-dialog
    :model-value="modelValue"
    title="从模板库选择模板"
    width="720px"
    :close-on-click-modal="false"
    align-center
    class="tpl-picker-dialog"
    @update:model-value="$emit('update:modelValue', $event)"
    @close="handleClose"
  >
    <div class="tpl-picker-toolbar">
      <el-input
        v-model="searchName"
        placeholder="搜索模板名称"
        clearable
        :prefix-icon="Search"
        style="width: 220px"
        @keyup.enter="load"
        @clear="load"
      />
      <el-select
        v-model="filterCategory"
        placeholder="分类"
        clearable
        style="width: 140px"
        @change="load"
        @clear="load"
      >
        <el-option label="array" value="array" />
        <el-option label="matrix" value="matrix" />
        <el-option label="string" value="string" />
        <el-option label="number" value="number" />
        <el-option label="其他" value="other" />
      </el-select>
      <el-button type="primary" plain :icon="Refresh" @click="load">
        刷新
      </el-button>
    </div>

    <div class="tpl-picker-list">
      <el-skeleton v-if="loading" :rows="5" animated />
      <el-empty
        v-else-if="list.length === 0"
        description="没有匹配的模板"
        :image-size="70"
      />
      <template v-else>
        <div
          v-for="tpl in list"
          :key="tpl.id"
          class="tpl-picker-item"
          :class="{ 'is-selected': selectedId === tpl.id }"
          @click="selectedId = tpl.id"
          @dblclick="confirm"
        >
          <div class="tpl-picker-item__head">
            <span class="tpl-picker-item__name">{{ tpl.name }}</span>
            <el-tag v-if="tpl.category" size="small" effect="plain">
              {{ tpl.category }}
            </el-tag>
            <el-tag v-if="!tpl.is_active" size="small" type="info" effect="light">
              已停用
            </el-tag>
          </div>
          <div class="tpl-picker-item__desc">
            {{ tpl.description || '该模板没有描述' }}
          </div>
          <div class="tpl-picker-item__meta">
            <span v-if="tpl.creator_name">
              <el-icon><User /></el-icon>
              {{ tpl.creator_name }}
            </span>
            <span>
              <el-icon><Star /></el-icon>
              使用 {{ tpl.use_count ?? 0 }} 次
            </span>
            <span>
              <el-rate
                :model-value="Number(tpl.rating) || 0"
                disabled
                :max="5"
                size="small"
              />
            </span>
          </div>
        </div>
      </template>
    </div>

    <template #footer>
      <div class="tpl-picker-footer">
        <span class="tpl-picker-tip">
          点击卡片选中，双击卡片可快速应用。
        </span>
        <div>
          <el-button @click="handleClose">取消</el-button>
          <el-button
            type="primary"
            :disabled="!selectedId"
            @click="confirm"
          >
            应用选中模板
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { Search, Refresh, User, Star } from '@element-plus/icons-vue';
import { listTemplates } from '@/api/template';

const props = defineProps({
  modelValue: { type: Boolean, default: false },
});
const emit = defineEmits(['update:modelValue', 'select']);

const loading = ref(false);
const list = ref([]);
const searchName = ref('');
const filterCategory = ref('');
const selectedId = ref(null);

async function load() {
  try {
    loading.value = true;
    const resp = await listTemplates({
      name: searchName.value || undefined,
      category: filterCategory.value || undefined,
    });
    if (resp.data?.success) {
      const all = Array.isArray(resp.data.data) ? resp.data.data : [];
      list.value = all.filter((t) => t.is_active);
    } else {
      list.value = [];
      ElMessage.warning(resp.data?.message || '加载模板失败');
    }
  } catch (err) {
    console.error(err);
    list.value = [];
  } finally {
    loading.value = false;
  }
}

function confirm() {
  const tpl = list.value.find((t) => t.id === selectedId.value);
  if (!tpl) {
    ElMessage.warning('请先选择一个模板');
    return;
  }
  emit('select', tpl);
  emit('update:modelValue', false);
}

function handleClose() {
  emit('update:modelValue', false);
}

watch(
  () => props.modelValue,
  (v) => {
    if (v) {
      selectedId.value = null;
      searchName.value = '';
      filterCategory.value = '';
      load();
    }
  },
);
</script>

<style lang="scss" scoped>
.tpl-picker-dialog :deep(.el-dialog) {
  border-radius: 14px;
  overflow: hidden;
}
.tpl-picker-dialog :deep(.el-dialog__header) {
  padding: 16px 20px 10px;
  border-bottom: 1px solid rgba(195, 220, 248, 0.4);
}
.tpl-picker-dialog :deep(.el-dialog__body) {
  padding: 14px 20px 8px;
}

.tpl-picker-toolbar {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.tpl-picker-list {
  max-height: 58vh;
  overflow-y: auto;
  padding-right: 4px;
}

.tpl-picker-item {
  padding: 12px 14px;
  border: 1px solid rgba(195, 220, 248, 0.5);
  border-radius: 10px;
  margin-bottom: 10px;
  cursor: pointer;
  background: rgba(250, 252, 255, 0.7);
  transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;

  &:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 14px rgba(120, 170, 242, 0.15);
    border-color: rgba(120, 170, 242, 0.6);
  }

  &.is-selected {
    border-color: var(--el-color-primary);
    background: rgba(235, 244, 255, 0.85);
    box-shadow: 0 0 0 2px rgba(120, 170, 242, 0.18);
  }

  &__head {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 4px;
  }

  &__name {
    font-size: 14px;
    font-weight: 600;
    color: #1f2937;
  }

  &__desc {
    font-size: 12.5px;
    color: #5f6f85;
    line-height: 1.6;
    margin-bottom: 6px;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  &__meta {
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    font-size: 12px;
    color: #7a869a;

    > span {
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }

    .el-icon {
      font-size: 12px;
      color: #8fa1c2;
    }
  }
}

.tpl-picker-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tpl-picker-tip {
  font-size: 12px;
  color: #8fa1c2;
}
</style>
