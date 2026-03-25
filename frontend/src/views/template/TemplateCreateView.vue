<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>{{ isEdit ? '编辑规则模板' : '新建规则模板' }}</span>
          <el-button size="small" :icon="ArrowLeft" @click="goBack">返回</el-button>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
        style="max-width: 720px"
      >
        <el-form-item label="模板名称" prop="name">
          <el-input v-model="form.name" placeholder="如：一维数组求和" />
        </el-form-item>
        <el-form-item label="分类" prop="category">
          <el-select v-model="form.category" placeholder="选择分类" clearable style="width: 200px">
            <el-option label="array" value="array" />
            <el-option label="matrix" value="matrix" />
            <el-option label="string" value="string" />
            <el-option label="number" value="number" />
            <el-option label="other" value="other" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="适用场景说明" />
        </el-form-item>
        <el-form-item label="参数定义 (JSON)" prop="parameters">
          <el-input
            v-model="form.parameters"
            type="textarea"
            :rows="4"
            placeholder='可选，如 {"varName":"变量名","bounds":"范围"}'
          />
          <div class="form-tip">模板可调参数，JSON 格式，可为空</div>
        </el-form-item>
        <el-form-item label="使用示例" prop="usage_example">
          <el-input v-model="form.usage_example" type="textarea" :rows="3" placeholder="使用说明或示例文本" />
        </el-form-item>
        <el-form-item label="评分 (0-5)" prop="rating">
          <el-input-number v-model="form.rating" :min="0" :max="5" :step="0.5" :precision="1" />
        </el-form-item>
        <el-form-item label="内置模板" prop="is_builtin">
          <el-checkbox v-model="form.is_builtin">设为内置模板（仅管理员/教师可勾选）</el-checkbox>
        </el-form-item>
        <el-form-item label="规则 JSON" prop="template_json">
          <div class="rule-json-doc-tip">
            格式以
            <a href="/api/docs/JSON格式说明.md" target="_blank" rel="noopener">《JSON格式说明》</a>
            与
            <a href="/api/docs/测试数据生成补充规则-表达式约束.md" target="_blank" rel="noopener">《测试数据生成补充规则-表达式约束》</a>
            为准。
          </div>
          <el-input
            v-model="form.template_json"
            type="textarea"
            :rows="14"
            placeholder='{"problemId":"","solutionLanguage":"","inputFormat":{"type":"structured","variables":[],"format":""},"testCaseRules":{"totalCount":6,"strategies":[]}}'
          />
          <div class="form-tip">
            表达式示例：<code>SUM(arr) >= 100</code>、<code>x + y == 50</code>、<code>MAX(arr) - MIN(arr) <= 500</code>（见《测试数据生成补充规则-表达式约束》）。
          </div>
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            :loading="submitting"
            :icon="DocumentAdd"
            @click="submit"
          >
            {{ isEdit ? '保存修改' : '创建模板' }}
          </el-button>
          <el-button :icon="MagicStick" @click="formatJson">格式化 JSON</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { ArrowLeft, DocumentAdd, MagicStick } from '@element-plus/icons-vue';
import { createTemplate, getTemplate, updateTemplate, getRuleTemplate } from '@/api/template';

const route = useRoute();
const router = useRouter();
const formRef = ref(null);
const submitting = ref(false);

const isEdit = computed(() => !!route.params.id);
const templateId = computed(() => route.params.id);

const form = reactive({
  name: '',
  category: '',
  description: '',
  parameters: '',
  usage_example: '',
  rating: 0,
  is_builtin: false,
  template_json: '', // 新建时由 onMounted 从规范模版接口填充
});

const rules = {
  name: [{ required: true, message: '请输入模板名称', trigger: 'blur' }],
  template_json: [{ required: true, message: '请输入规则 JSON', trigger: 'blur' }],
};

const defaultCanonicalTemplate = () => JSON.stringify({
  problemId: '',
  solutionLanguage: '',
  inputFormat: { type: 'structured', description: '', variables: [], format: '', expressionConstraints: [] },
  testCaseRules: { totalCount: 6, strategies: [{ strategy: 'random', count: 3 }, { strategy: 'boundary', count: 2 }, { strategy: 'error', count: 1 }] },
}, null, 2);

function formatJson() {
  if (!form.template_json?.trim()) return;
  try {
    const parsed = JSON.parse(form.template_json);
    form.template_json = JSON.stringify(parsed, null, 2);
    ElMessage.success('格式化完成');
  } catch (e) {
    ElMessage.error('JSON 格式错误');
  }
}

async function submit() {
  if (!formRef.value) return;
  await formRef.value.validate(async (valid) => {
    if (!valid) return;
    let json = null;
    try {
      json = JSON.parse(form.template_json);
    } catch (e) {
      ElMessage.error('规则 JSON 格式错误');
      return;
    }
    try {
      submitting.value = true;
      if (isEdit.value) {
        let parametersPayload = null;
        if (form.parameters?.trim()) {
          try {
            parametersPayload = JSON.parse(form.parameters);
          } catch {
            ElMessage.warning('参数定义不是合法 JSON，已忽略');
          }
        }
        const resp = await updateTemplate(templateId.value, {
          name: form.name,
          category: form.category || null,
          description: form.description || null,
          parameters: parametersPayload,
          usage_example: form.usage_example || null,
          rating: form.rating,
          is_builtin: form.is_builtin,
          template_json: json,
        });
        if (resp.data?.success) {
          ElMessage.success('保存成功');
          router.push({ name: 'templates' });
        } else {
          ElMessage.error(resp.data?.message || '保存失败');
        }
      } else {
        let parametersPayload = null;
        if (form.parameters?.trim()) {
          try {
            parametersPayload = JSON.parse(form.parameters);
          } catch {
            ElMessage.warning('参数定义不是合法 JSON，已忽略');
          }
        }
        const resp = await createTemplate({
          name: form.name,
          category: form.category || null,
          description: form.description || null,
          parameters: parametersPayload,
          usage_example: form.usage_example || null,
          rating: form.rating,
          is_builtin: form.is_builtin,
          template_json: json,
        });
        if (resp.data?.success) {
          ElMessage.success('创建成功');
          router.push({ name: 'templates' });
        } else {
          ElMessage.error(resp.data?.message || '创建失败');
        }
      }
    } catch (err) {
      console.error(err);
      ElMessage.error(err.response?.data?.message || '接口未就绪或网络错误');
    } finally {
      submitting.value = false;
    }
  });
}

function goBack() {
  router.push({ name: 'templates' });
}

async function initForm() {
  if (isEdit.value) {
    try {
      const resp = await getTemplate(templateId.value);
      if (resp.data?.success && resp.data.data) {
        const data = resp.data.data;
        form.name = data.name || '';
        form.category = data.category || '';
        form.description = data.description || '';
        form.usage_example = data.usage_example || '';
        form.rating = data.rating != null ? Number(data.rating) : 0;
        form.is_builtin = !!data.is_builtin;
        const params = data.parameters;
        form.parameters = params == null ? '' : (typeof params === 'string' ? params : JSON.stringify(params, null, 2));
        const json = data.template_json;
        form.template_json =
          typeof json === 'string' ? json : JSON.stringify(json || {}, null, 2);
      } else {
        ElMessage.error(resp.data?.message || '加载模板失败');
      }
    } catch (err) {
      console.error(err);
      ElMessage.error('加载模板失败或网络错误');
    }
  } else {
    try {
      const res = await getRuleTemplate(false);
      if (res.data?.success && res.data?.template) {
        form.template_json = JSON.stringify(res.data.template, null, 2);
      } else {
        form.template_json = defaultCanonicalTemplate();
      }
    } catch (_) {
      form.template_json = defaultCanonicalTemplate();
    }
  }
}

onMounted(() => {
  initForm();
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

.rule-json-doc-tip {
  font-size: 12px;
  color: #606266;
  margin-bottom: 6px;
}
.rule-json-doc-tip a {
  color: var(--el-color-primary);
}
.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
.form-tip code {
  background: #f5f7fa;
  padding: 0 4px;
  border-radius: 2px;
}
</style>
