<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>模板详情 #{{ templateId }}</span>
          <el-button size="small" :icon="ArrowLeft" @click="goBack">返回</el-button>
        </div>
      </template>

      <el-skeleton v-if="loading" :rows="6" animated />
      <template v-else>
        <div v-if="!detail" class="muted">未找到该模板</div>
        <template v-else>
          <div class="summary">
            <p><strong>名称：</strong>{{ detail.name }}</p>
            <p><strong>分类：</strong>{{ detail.category || '—' }}</p>
            <p><strong>使用次数：</strong>{{ detail.use_count ?? 0 }}</p>
            <p>
              <strong>评分：</strong>
              <el-rate
                v-model="userRating"
                :max="5"
                allow-half
                show-score
                text-color="#ff9900"
                @change="submitRating"
              />
              <span class="rating-num">({{ detail.rating ?? 0 }})</span>
            </p>
            <p v-if="detail.is_builtin"><el-tag type="info" size="small">内置模板</el-tag></p>
            <p v-if="detail.description"><strong>描述：</strong>{{ detail.description }}</p>
            <p v-if="detail.usage_example"><strong>使用示例：</strong>{{ detail.usage_example }}</p>
            <p v-if="parametersDisplay"><strong>参数定义：</strong><pre class="params-pre">{{ parametersDisplay }}</pre></p>
          </div>
          <div class="rule-json-doc-tip">
            格式以
            <a href="/api/docs/JSON格式说明.md" target="_blank" rel="noopener">《JSON格式说明》</a>
            与
            <a href="/api/docs/测试数据生成补充规则-表达式约束.md" target="_blank" rel="noopener">《测试数据生成补充规则-表达式约束》</a>
            为准。表达式示例：<code>SUM(arr) >= 100</code>、<code>x + y == 50</code>、<code>MAX(arr) - MIN(arr) <= 500</code>。
          </div>
          <h4>规则 JSON</h4>
          <el-input
            v-model="ruleJsonDisplay"
            type="textarea"
            :rows="16"
            readonly
          />
          <div class="actions">
            <el-button type="primary" :icon="Promotion" @click="applyToNew">
              应用到新题目
            </el-button>
            <el-button type="primary" @click="goEdit">
              编辑
            </el-button>
            <el-button type="danger" @click="confirmDelete">
              删除
            </el-button>
          </div>
        </template>
      </template>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { ArrowLeft, Promotion } from '@element-plus/icons-vue';
import { getTemplate, deleteTemplate, applyTemplateRecord, rateTemplate } from '@/api/template';

const route = useRoute();
const router = useRouter();

const templateId = computed(() => route.params.id);
const loading = ref(false);
const detail = ref(null);
const ruleJsonDisplay = ref('');
const userRating = ref(0);
const ratingSubmitting = ref(false);

const parametersDisplay = computed(() => {
  if (!detail.value?.parameters) return '';
  const p = detail.value.parameters;
  if (typeof p === 'string') {
    try {
      return JSON.stringify(JSON.parse(p), null, 2);
    } catch {
      return p;
    }
  }
  return JSON.stringify(p, null, 2);
});

async function loadDetail() {
  try {
    loading.value = true;
    const resp = await getTemplate(templateId.value);
    if (resp.data?.success && resp.data.data) {
      detail.value = resp.data.data;
      userRating.value = detail.value.rating != null ? Number(detail.value.rating) : 0;
      const json = detail.value.template_json;
      ruleJsonDisplay.value =
        typeof json === 'string' ? json : JSON.stringify(json || {}, null, 2);
    } else {
      detail.value = null;
      ElMessage.info('模板接口尚未实现或数据不存在');
    }
  } catch (err) {
    console.error(err);
    detail.value = null;
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

async function applyToNew() {
  if (!detail.value?.template_json) {
    ElMessage.warning('无可用规则内容');
    return;
  }
  try {
    await applyTemplateRecord(templateId.value);
  } catch (e) {
    // 忽略统计失败，继续跳转
  }
  try {
    const payload =
      typeof detail.value.template_json === 'string'
        ? detail.value.template_json
        : JSON.stringify(detail.value.template_json || {}, null, 2);
    localStorage.setItem(
      'parse_template_rule_template',
      JSON.stringify({
        id: detail.value.id,
        name: detail.value.name,
        json: payload,
      }),
    );
    ElMessage.success('已选中该模板，将在解析页右侧显示作为参考。');
  } catch (e) {
    console.error(e);
    ElMessage.error('保存模板内容失败');
    return;
  }
  router.push({ name: 'problemParse' });
}

async function submitRating(value) {
  if (ratingSubmitting.value || value == null) return;
  try {
    ratingSubmitting.value = true;
    const resp = await rateTemplate(templateId.value, value);
    if (resp.data?.success && resp.data.data) {
      detail.value = resp.data.data;
      ElMessage.success('评分已更新');
    }
  } catch (e) {
    console.error(e);
    ElMessage.error('评分提交失败');
  } finally {
    ratingSubmitting.value = false;
  }
}

function goEdit() {
  router.push({ name: 'templateEdit', params: { id: templateId.value } });
}

async function confirmDelete() {
  if (!templateId.value) return;
  try {
    await ElMessageBox.confirm('确认要删除该模板吗？此操作仅会将其标记为停用。', '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    });
  } catch {
    return;
  }
  try {
    const resp = await deleteTemplate(templateId.value);
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '已删除');
      router.push({ name: 'templates' });
    } else {
      ElMessage.error(resp.data?.message || '删除失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('删除失败，接口可能未就绪');
  }
}

function goBack() {
  router.push({ name: 'templates' });
}

onMounted(() => {
  loadDetail();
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

.summary p {
  margin: 4px 0;
}

.muted {
  color: #909399;
  font-size: 13px;
}

.actions {
  margin-top: 16px;
}

.rating-num {
  margin-left: 8px;
  color: #606266;
  font-size: 13px;
}

.rule-json-doc-tip {
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
}
.rule-json-doc-tip a {
  color: var(--el-color-primary);
}
.rule-json-doc-tip code {
  background: #f5f7fa;
  padding: 0 4px;
  border-radius: 2px;
}

.params-pre {
  margin: 4px 0 0;
  padding: 8px;
  background: #f5f7fa;
  border-radius: 4px;
  font-size: 12px;
  white-space: pre-wrap;
  max-height: 120px;
  overflow: auto;
}
</style>
