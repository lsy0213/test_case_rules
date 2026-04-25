<template>
  <div class="app-container tpl-create-page">
    <!-- ============ Hero 头部 ============ -->
    <div class="neon-card tpl-hero">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface tpl-hero__surface">
        <div class="tpl-hero__topbar">
          <div class="tpl-hero__breadcrumb">
            <el-icon class="tpl-hero__crumb-icon"><Collection /></el-icon>
            <span>规则模板库</span>
            <el-icon class="tpl-hero__sep"><ArrowRight /></el-icon>
            <span class="tpl-hero__crumb-current">
              {{ isEdit ? '编辑模板' : '新建模板' }}
            </span>
          </div>
          <el-button plain :icon="ArrowLeft" size="small" @click="goBack">
            返回列表
          </el-button>
        </div>

        <h1 class="tpl-hero__title">
          <el-icon class="tpl-hero__title-icon">
            <EditPen v-if="isEdit" />
            <DocumentAdd v-else />
          </el-icon>
          {{ isEdit ? '编辑规则模板' : '新建规则模板' }}
        </h1>
        <p class="tpl-hero__sub">
          将通用的 <code>inputFormat</code> 与
          <code>testCaseRules</code>
          抽象成模板，在题目详情页一键应用到新题目，大幅加速规则录入。
        </p>
      </div>
    </div>

    <!-- ============ 表单卡 ============ -->
    <div class="neon-card tpl-form-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface tpl-form-card__surface">
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="tpl-form"
        >
          <!-- ====== 基础信息 ====== -->
          <div class="tpl-section">
            <h4 class="tpl-section__title">
              <span class="tpl-section__bar" />
              <el-icon><InfoFilled /></el-icon>
              基础信息
            </h4>

            <div class="tpl-grid tpl-grid--2col">
              <el-form-item label="模板名称" prop="name" class="tpl-form-item">
                <el-input
                  v-model="form.name"
                  placeholder="例如：一维数组求和"
                  clearable
                />
              </el-form-item>

              <el-form-item label="分类" prop="category" class="tpl-form-item">
                <el-select
                  v-model="form.category"
                  placeholder="选择分类"
                  clearable
                  style="width: 100%"
                >
                  <el-option
                    v-for="opt in categoryOptions"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  >
                    <span class="tpl-cat-option">
                      <el-icon><component :is="opt.icon" /></el-icon>
                      {{ opt.label }}
                    </span>
                  </el-option>
                </el-select>
              </el-form-item>
            </div>

            <el-form-item label="描述" prop="description" class="tpl-form-item">
              <el-input
                v-model="form.description"
                type="textarea"
                :rows="3"
                placeholder="简要说明该模板的适用场景，例如：适用于一维整数数组求和、求最大值等"
              />
            </el-form-item>
          </div>

          <!-- ====== 高级选项 ====== -->
          <div class="tpl-section">
            <h4 class="tpl-section__title">
              <span class="tpl-section__bar" />
              <el-icon><Setting /></el-icon>
              高级选项
            </h4>

            <div class="tpl-grid tpl-grid--2col">
              <el-form-item
                prop="parameters"
                class="tpl-form-item"
              >
                <template #label>
                  <span class="tpl-label-with-hint">
                    参数定义 (JSON)
                    <el-tag size="small" type="info" effect="plain" class="tpl-optional-tag">
                      可选
                    </el-tag>
                  </span>
                </template>
                <el-input
                  v-model="form.parameters"
                  type="textarea"
                  :rows="3"
                  placeholder='如 {"element":"元素范围 [1, 1000000]"}'
                />
                <div class="tpl-form-tip">
                  纯描述性字段，提醒使用者该模板哪些字段常需调整；留空即可
                </div>
              </el-form-item>

              <el-form-item prop="usage_example" class="tpl-form-item">
                <template #label>
                  <span class="tpl-label-with-hint">
                    使用示例
                    <el-tag size="small" type="info" effect="plain" class="tpl-optional-tag">
                      可选
                    </el-tag>
                  </span>
                </template>
                <el-input
                  v-model="form.usage_example"
                  type="textarea"
                  :rows="3"
                  placeholder="使用说明或示例输入，方便其他老师快速上手"
                />
              </el-form-item>
            </div>

            <div class="tpl-grid tpl-grid--inline">
              <el-form-item label="评分 (0-5)" prop="rating" class="tpl-form-item">
                <el-input-number
                  v-model="form.rating"
                  :min="0"
                  :max="5"
                  :step="0.5"
                  :precision="1"
                />
                <span class="tpl-rating-stars" aria-hidden="true">
                  <el-icon
                    v-for="i in 5"
                    :key="i"
                    :class="{
                      'tpl-rating-stars__on': form.rating >= i - 0.25,
                      'tpl-rating-stars__half': form.rating >= i - 0.75 && form.rating < i - 0.25,
                    }"
                  >
                    <StarFilled />
                  </el-icon>
                </span>
                <div class="tpl-form-tip">
                  自评质量分；同样使用次数的模板里，评分高的排前面
                </div>
              </el-form-item>
            </div>
          </div>

          <!-- ====== 规则 JSON ====== -->
          <div class="tpl-section">
            <h4 class="tpl-section__title">
              <span class="tpl-section__bar" />
              <el-icon><DocumentCopy /></el-icon>
              规则 JSON
              <el-tag size="small" type="danger" effect="plain" class="tpl-required-tag">
                必填
              </el-tag>
            </h4>

            <div class="tpl-json-tip">
              <el-icon><InfoFilled /></el-icon>
              <span>
                格式以
                <a
                  href="/api/docs/JSON格式说明.md"
                  target="_blank"
                  rel="noopener"
                >《JSON 格式说明》</a>
                与
                <a
                  href="/api/docs/测试数据生成补充规则-表达式约束.md"
                  target="_blank"
                  rel="noopener"
                >《表达式约束》</a>
                为准。表达式示例：
                <code>SUM(arr) &gt;= 100</code>
                <code>x + y == 50</code>
                <code>MAX(arr) - MIN(arr) &lt;= 500</code>
              </span>
            </div>

            <el-form-item prop="template_json" class="tpl-form-item tpl-form-item--json">
              <div class="tpl-json-wrap">
                <el-input
                  v-model="form.template_json"
                  type="textarea"
                  :rows="16"
                  spellcheck="false"
                  placeholder='{"problemId":"","solutionLanguage":"","inputFormat":{"type":"structured","variables":[],"format":""},"testCaseRules":{"totalCount":6,"strategies":[]}}'
                />
                <el-button
                  size="small"
                  plain
                  :icon="MagicStick"
                  class="tpl-json-format-btn"
                  @click="formatJson"
                >
                  格式化
                </el-button>
              </div>
            </el-form-item>
          </div>

          <!-- ====== 底部操作栏 ====== -->
          <div class="tpl-actions">
            <el-button size="default" :icon="CircleClose" @click="goBack">
              取消
            </el-button>
            <el-button
              size="default"
              plain
              :icon="MagicStick"
              @click="formatJson"
            >
              格式化 JSON
            </el-button>
            <el-button
              type="primary"
              size="default"
              :loading="submitting"
              :icon="isEdit ? CircleCheck : DocumentAdd"
              @click="submit"
            >
              {{ isEdit ? '保存修改' : '创建模板' }}
            </el-button>
          </div>
        </el-form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import {
  ArrowLeft,
  ArrowRight,
  DocumentAdd,
  DocumentCopy,
  MagicStick,
  EditPen,
  Collection,
  InfoFilled,
  Setting,
  StarFilled,
  CircleCheck,
  CircleClose,
  Files,
  Grid,
  TakeawayBox,
  SetUp,
  MoreFilled,
} from '@element-plus/icons-vue';
import { createTemplate, getTemplate, updateTemplate, getRuleTemplate } from '@/api/template';

const route = useRoute();
const router = useRouter();
const formRef = ref(null);
const submitting = ref(false);

const isEdit = computed(() => !!route.params.id);
const templateId = computed(() => route.params.id);

const categoryOptions = [
  { value: 'array', label: 'array（一维数组）', icon: Files },
  { value: 'matrix', label: 'matrix（二维矩阵）', icon: Grid },
  { value: 'string', label: 'string（字符串）', icon: TakeawayBox },
  { value: 'number', label: 'number（数值）', icon: SetUp },
  { value: 'other', label: 'other（其他）', icon: MoreFilled },
];

const form = reactive({
  name: '',
  category: '',
  description: '',
  parameters: '',
  usage_example: '',
  rating: 0,
  template_json: '',
});

const rules = {
  name: [{ required: true, message: '请输入模板名称', trigger: 'blur' }],
  template_json: [{ required: true, message: '请输入规则 JSON', trigger: 'blur' }],
};

const defaultCanonicalTemplate = () => JSON.stringify({
  problemId: '',
  solutionLanguage: '',
  inputFormat: {
    type: 'structured',
    description: '',
    variables: [],
    format: '',
    expressionConstraints: [],
  },
  testCaseRules: {
    totalCount: 6,
    strategies: [
      { strategy: 'random', count: 3 },
      { strategy: 'boundary', count: 2 },
      { strategy: 'error', count: 1 },
    ],
  },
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
      let parametersPayload = null;
      if (form.parameters?.trim()) {
        try {
          parametersPayload = JSON.parse(form.parameters);
        } catch {
          ElMessage.warning('参数定义不是合法 JSON，已忽略');
        }
      }
      const payload = {
        name: form.name,
        category: form.category || null,
        description: form.description || null,
        parameters: parametersPayload,
        usage_example: form.usage_example || null,
        rating: form.rating,
        template_json: json,
      };
      if (isEdit.value) {
        const resp = await updateTemplate(templateId.value, payload);
        if (resp.data?.success) {
          ElMessage.success('保存成功');
          router.push({ name: 'templates' });
        } else {
          ElMessage.error(resp.data?.message || '保存失败');
        }
      } else {
        const resp = await createTemplate(payload);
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
        const params = data.parameters;
        form.parameters =
          params == null
            ? ''
            : typeof params === 'string'
              ? params
              : JSON.stringify(params, null, 2);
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
/* ================================================================
 * 新建 / 编辑规则模板 — Neon Glass 统一风格
 * ================================================================ */
.tpl-create-page {
  max-width: 1080px;
  margin: 0 auto;
  padding: 10px 6px 32px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* ========== 通用 Neon Glass 卡 ========== */
.neon-card {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
  margin-bottom: 16px;

  .neon-card__border {
    overflow: hidden;
    pointer-events: none;
    position: absolute;
    z-index: 0;
    inset: 0;
    border-radius: inherit;
    background-image: linear-gradient(
      145deg,
      hsl(210, 40%, 92%),
      hsl(210, 25%, 98%) 55%,
      hsl(210, 35%, 90%)
    );
  }

  .neon-card__surface {
    position: relative;
    z-index: 1;
    margin: 1px;
    border-radius: calc(1rem - 1px);
    background-color: rgba(255, 255, 255, 0.88);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    background-image:
      radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
      radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%);
    box-shadow:
      0 1px 0 rgba(255, 255, 255, 0.95) inset,
      0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
      0 10px 28px rgba(48, 65, 86, 0.06);
    padding: 22px 24px;
  }
}

/* ========== Hero 头部 ========== */
.tpl-hero__surface {
  padding: 20px 26px 22px;
}

.tpl-hero__topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.tpl-hero__breadcrumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;

  .tpl-hero__crumb-icon {
    color: #8fa1c2;
  }
  .tpl-hero__sep {
    font-size: 11px;
    color: #b6c2d4;
  }
  .tpl-hero__crumb-current {
    font-weight: 600;
    color: #3b5a80;
    background: rgba(195, 220, 248, 0.35);
    padding: 2px 10px;
    border-radius: 999px;
  }
}

.tpl-hero__title {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 6px;
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;

  .tpl-hero__title-icon {
    font-size: 22px;
    color: var(--el-color-primary);
    background: linear-gradient(135deg, rgba(120, 170, 242, 0.2), rgba(168, 164, 230, 0.2));
    padding: 6px;
    border-radius: 10px;
  }
}

.tpl-hero__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.7;

  code {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    padding: 1px 6px;
    margin: 0 2px;
    border-radius: 6px;
    background: rgba(195, 220, 248, 0.35);
    color: #3b5a80;
    font-size: 12px;
  }
}

/* ========== 表单卡 ========== */
.tpl-form-card__surface {
  padding: 10px 28px 24px;
}

.tpl-form :deep(.el-form-item__label) {
  font-size: 13px;
  font-weight: 500;
  color: #3b4e66;
  padding-bottom: 4px;
  line-height: 1.5;
}

.tpl-form-item {
  margin-bottom: 18px;
}

/* section 分块 */
.tpl-section {
  padding: 16px 0;
  border-bottom: 1px dashed rgba(195, 220, 248, 0.55);

  &:last-of-type {
    border-bottom: none;
  }

  &__title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 14px;
    font-size: 15px;
    font-weight: 600;
    color: #1f2937;

    > .el-icon {
      color: var(--el-color-primary);
      font-size: 16px;
    }
  }

  &__bar {
    display: inline-block;
    width: 3px;
    height: 16px;
    border-radius: 2px;
    background: linear-gradient(180deg, #7aaef2, #a8a4e6);
  }
}

.tpl-required-tag {
  margin-left: 4px;
  font-weight: 500;
}

.tpl-label-with-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
  color: #3b4e66;
}

.tpl-optional-tag {
  font-weight: 400;
  transform: scale(0.9);
  transform-origin: left center;
}

/* grid 双列布局 */
.tpl-grid {
  display: grid;
  gap: 0 20px;

  &--2col {
    grid-template-columns: repeat(2, 1fr);
  }

  &--inline {
    grid-template-columns: auto auto;
    justify-content: start;
    align-items: flex-start;
    gap: 0 32px;
  }
}

.tpl-form-tip {
  font-size: 12px;
  color: #909aa8;
  margin-top: 6px;
  line-height: 1.6;
}

/* 分类下拉选项 */
.tpl-cat-option {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  .el-icon {
    color: #7a869a;
  }
}

/* 评分小星星展示 */
.tpl-rating-stars {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-left: 10px;
  vertical-align: middle;
  color: #e0e4eb;
  font-size: 16px;

  &__on {
    color: #f7b955;
  }
  &__half {
    color: #f7d48a;
  }
}

/* ========== 规则 JSON 区 ========== */
.tpl-json-tip {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(195, 220, 248, 0.14);
  border: 1px solid rgba(195, 220, 248, 0.4);
  color: #3b5a80;
  font-size: 12.5px;
  line-height: 1.7;
  margin-bottom: 10px;

  > .el-icon {
    font-size: 16px;
    flex-shrink: 0;
    margin-top: 2px;
    color: #5d90e0;
  }

  a {
    color: var(--el-color-primary);
    text-decoration: none;
    font-weight: 500;

    &:hover {
      text-decoration: underline;
    }
  }

  code {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    display: inline-block;
    padding: 1px 6px;
    margin: 0 3px;
    border-radius: 5px;
    background: rgba(255, 255, 255, 0.75);
    color: #3b5a80;
    font-size: 12px;
    border: 1px solid rgba(195, 220, 248, 0.5);
  }
}

.tpl-form-item--json {
  margin-bottom: 4px;
}

.tpl-json-wrap {
  position: relative;
  width: 100%;

  :deep(.el-textarea__inner) {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    font-size: 12.5px;
    line-height: 1.75;
    border-radius: 10px;
    border: 1px solid rgba(195, 220, 248, 0.5);
    background: #fcfdff;
    color: #2c3e50;
    padding-right: 96px;

    &:focus {
      border-color: var(--el-color-primary);
      box-shadow: 0 0 0 2px rgba(120, 170, 242, 0.18);
    }
  }
}

.tpl-json-format-btn {
  position: absolute;
  top: 8px;
  right: 8px;
  backdrop-filter: blur(4px);
  background: rgba(255, 255, 255, 0.85) !important;
}

/* ========== 底部操作 ========== */
.tpl-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 10px;
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid rgba(195, 220, 248, 0.5);
}

/* ========== 输入框通用美化 ========== */
.tpl-form :deep(.el-input__wrapper),
.tpl-form :deep(.el-textarea__inner) {
  transition: box-shadow 0.2s ease, border-color 0.2s ease;
}

.tpl-form :deep(.el-input__wrapper) {
  border-radius: 8px;
}

.tpl-form :deep(.el-input-number) {
  width: 140px;
}

/* ========== 响应式 ========== */
@media (max-width: 900px) {
  .tpl-create-page {
    padding: 8px 4px 20px;
  }

  .neon-card .neon-card__surface {
    padding: 18px 16px;
  }

  .tpl-form-card__surface {
    padding: 6px 18px 20px;
  }

  .tpl-hero__title {
    font-size: 19px;
  }

  .tpl-grid--2col {
    grid-template-columns: 1fr;
    gap: 0;
  }

  .tpl-grid--inline {
    grid-template-columns: 1fr;
    gap: 8px 0;
  }

  .tpl-actions {
    flex-direction: column-reverse;
    align-items: stretch;

    .el-button {
      width: 100%;
      margin-left: 0 !important;
    }
  }
}

@media (max-width: 600px) {
  .tpl-hero__topbar {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
