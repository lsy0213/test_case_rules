<template>
  <el-dialog
    :model-value="modelValue"
    :title="`应用模板 · ${template?.name || ''}`"
    width="640px"
    :close-on-click-modal="false"
    align-center
    class="tpl-apply-dialog"
    @update:model-value="$emit('update:modelValue', $event)"
    @close="handleClose"
  >
    <div class="tpl-apply-sub">
      选择将该模板 <strong>「{{ template?.name || '—' }}」</strong>
      的规则 JSON 应用到哪个题目。
    </div>

    <el-tabs v-model="activeTab" class="tpl-apply-tabs">
      <!-- ========= 应用到已有题目 ========= -->
      <el-tab-pane name="exist">
        <template #label>
          <span class="tpl-apply-tablabel">
            <el-icon><Document /></el-icon>
            应用到已有题目
          </span>
        </template>

        <el-form label-position="top" @submit.prevent>
          <el-form-item label="选择题目（按标题/ID 搜索）">
            <el-select
              v-model="selectedProblemId"
              filterable
              remote
              reserve-keyword
              clearable
              :remote-method="searchProblems"
              :loading="searchingProblems"
              placeholder="输入题目关键字搜索…"
              style="width: 100%"
              value-key="id"
            >
              <el-option
                v-for="p in problemOptions"
                :key="p.id"
                :label="`#${p.id} ${p.title || '(未命名题目)'}`"
                :value="p.id"
              >
                <div class="tpl-apply-opt">
                  <span class="tpl-apply-opt__id">#{{ p.id }}</span>
                  <span class="tpl-apply-opt__title">
                    {{ p.title || '(未命名题目)' }}
                  </span>
                  <el-tag
                    v-if="p.category?.name"
                    size="small"
                    effect="plain"
                    class="tpl-apply-opt__tag"
                  >
                    {{ p.category.name }}
                  </el-tag>
                </div>
              </el-option>
            </el-select>
          </el-form-item>

          <el-alert
            type="warning"
            :closable="false"
            show-icon
            class="tpl-apply-alert"
          >
            <template #title>
              应用后将在该题目详情页自动填入模板 JSON，
              <strong>你需要手动点「保存」才会真正覆盖原规则</strong>。
            </template>
          </el-alert>
        </el-form>
      </el-tab-pane>

      <!-- ========= 应用到新题目 ========= -->
      <el-tab-pane name="new">
        <template #label>
          <span class="tpl-apply-tablabel">
            <el-icon><Plus /></el-icon>
            应用到新题目
          </span>
        </template>

        <el-form label-position="top" @submit.prevent>
          <el-form-item>
            <template #label>
              <span class="tpl-apply-label">
                题目标题
                <el-tag size="small" type="info" effect="plain" class="tpl-apply-optional">
                  可选
                </el-tag>
              </span>
            </template>
            <el-input
              v-model="newForm.title"
              placeholder="留空会自动生成，如「未命名题目 20260419-100500」"
              maxlength="200"
              show-word-limit
              clearable
            />
          </el-form-item>

          <el-form-item required>
            <template #label>
              <span class="tpl-apply-label">
                题目描述
                <el-tag size="small" type="danger" effect="plain" class="tpl-apply-optional">
                  必填
                </el-tag>
              </span>
            </template>
            <el-input
              v-model="newForm.description"
              type="textarea"
              :rows="6"
              placeholder="粘贴题目原文或简要说明。模板 JSON 会被写入该题目的规则字段，你可以之后再改。"
            />
          </el-form-item>

          <el-alert
            type="info"
            :closable="false"
            show-icon
            class="tpl-apply-alert"
          >
            <template #title>
              会立即创建一条草稿题目，并把模板 JSON 作为初始规则，随后跳转到规则详情。
            </template>
          </el-alert>
        </el-form>
      </el-tab-pane>
    </el-tabs>

    <template #footer>
      <div class="tpl-apply-footer">
        <el-button @click="handleClose">取消</el-button>
        <el-button
          v-if="activeTab === 'exist'"
          type="primary"
          :disabled="!selectedProblemId"
          @click="confirmExisting"
        >
          应用到 #{{ selectedProblemId || '—' }}
        </el-button>
        <el-button
          v-else
          type="primary"
          :loading="submittingNew"
          @click="confirmNew"
        >
          创建草稿题目并应用
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, reactive, watch } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Document, Plus } from '@element-plus/icons-vue';
import http from '@/api/http';
import { applyTemplateToNewProblem } from '@/api/template';

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  template: { type: Object, default: () => null },
});
const emit = defineEmits(['update:modelValue', 'applied']);

const router = useRouter();
const activeTab = ref('exist');

/* ---------- 应用到已有题目 ---------- */
const selectedProblemId = ref(null);
const problemOptions = ref([]);
const searchingProblems = ref(false);
let searchTimer = null;

async function searchProblems(q) {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    try {
      searchingProblems.value = true;
      const resp = await http.get('/api/problems', {
        params: { q: (q || '').trim() || undefined },
      });
      const items = resp.data?.data || resp.data?.items || resp.data || [];
      const list = Array.isArray(items) ? items : (items.items || []);
      problemOptions.value = list.slice(0, 30).map((p) => ({
        id: p.id || p.problemId,
        title: p.title || '',
        category: p.category || null,
      }));
    } catch (err) {
      console.error(err);
      problemOptions.value = [];
    } finally {
      searchingProblems.value = false;
    }
  }, 250);
}

async function confirmExisting() {
  if (!selectedProblemId.value || !props.template) return;
  const pid = selectedProblemId.value;
  try {
    await ElMessageBox.confirm(
      `确认要把模板「${props.template.name}」的规则 JSON 应用到题目 #${pid} 吗？若该题已有规则，应用后需你手动保存才会覆盖。`,
      '应用到已有题目',
      {
        type: 'warning',
        confirmButtonText: '确认应用',
        cancelButtonText: '取消',
      },
    );
  } catch {
    return;
  }

  // 把模板内容放入 sessionStorage，让题目详情页捕获
  try {
    const tplJson = props.template.template_json;
    const payloadStr =
      typeof tplJson === 'string'
        ? tplJson
        : JSON.stringify(tplJson || {}, null, 2);
    sessionStorage.setItem(
      'pending_apply_template',
      JSON.stringify({
        problemId: pid,
        templateId: props.template.id,
        templateName: props.template.name,
        templateJson: payloadStr,
      }),
    );
  } catch (e) {
    console.error(e);
    ElMessage.error('无法暂存模板内容，请重试');
    return;
  }

  emit('applied', { mode: 'exist', problemId: pid });
  emit('update:modelValue', false);
  router.push({ name: 'problemDetail', params: { id: pid } });
}

/* ---------- 应用到新题目 ---------- */
const newForm = reactive({
  title: '',
  description: '',
});
const submittingNew = ref(false);

async function confirmNew() {
  if (!props.template) return;
  if (!newForm.description.trim()) {
    ElMessage.warning('请填写题目描述');
    return;
  }
  try {
    submittingNew.value = true;
    const resp = await applyTemplateToNewProblem(props.template.id, {
      title: newForm.title.trim(),
      description: newForm.description.trim(),
    });
    if (resp.data?.success && resp.data.data?.problemId) {
      const newId = resp.data.data.problemId;
      ElMessage.success('已创建草稿题目');
      emit('applied', { mode: 'new', problemId: newId });
      emit('update:modelValue', false);
      router.push({ name: 'problemDetail', params: { id: newId } });
    } else {
      ElMessage.error(resp.data?.message || '创建失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '创建失败');
  } finally {
    submittingNew.value = false;
  }
}

/* ---------- 控制 ---------- */
function handleClose() {
  emit('update:modelValue', false);
}

watch(
  () => props.modelValue,
  (v) => {
    if (v) {
      activeTab.value = 'exist';
      selectedProblemId.value = null;
      problemOptions.value = [];
      newForm.title = '';
      newForm.description = '';
      // 默认拉一批最新题目
      searchProblems('');
    }
  },
);
</script>

<style lang="scss" scoped>
.tpl-apply-dialog :deep(.el-dialog) {
  border-radius: 14px;
  overflow: hidden;
}
.tpl-apply-dialog :deep(.el-dialog__header) {
  padding: 16px 20px 10px;
  border-bottom: 1px solid rgba(195, 220, 248, 0.4);
}
.tpl-apply-dialog :deep(.el-dialog__body) {
  padding: 14px 20px 4px;
}

.tpl-apply-sub {
  font-size: 13px;
  color: #5f6f85;
  margin-bottom: 8px;
  line-height: 1.65;

  strong {
    color: #1f2937;
    font-weight: 600;
  }
}

.tpl-apply-tabs :deep(.el-tabs__item) {
  padding: 0 14px;
  font-size: 13.5px;
}

.tpl-apply-tablabel {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  .el-icon {
    font-size: 13px;
  }
}

.tpl-apply-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 500;
  color: #3b4e66;
}

.tpl-apply-optional {
  font-weight: 400;
  transform: scale(0.9);
  transform-origin: left center;
}

.tpl-apply-alert {
  margin-top: 4px;
}

.tpl-apply-opt {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;

  &__id {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    color: #7a869a;
    font-size: 12px;
  }
  &__title {
    flex: 1;
    color: #1f2937;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  &__tag {
    flex-shrink: 0;
  }
}

.tpl-apply-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
