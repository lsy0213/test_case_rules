<template>
  <div class="app-container home-workspace">
    <el-row :gutter="20" class="workspace-main-row">
      <!-- 左侧：题目输入与解析 -->
      <el-col :xs="24" :md="12" class="workspace-input-col">
        <el-card shadow="hover" class="card workspace-input-card">
          <template #header>
            <div class="card-header card-header--split">
              <span>题目输入与解析</span>
              <span class="card-header-hint">支持 Markdown / LaTeX</span>
            </div>
          </template>
          <div class="workspace-input-body">
            <el-form label-position="top" class="workspace-form workspace-form--stretch">
              <el-form-item label="题目描述" class="workspace-form-item--grow">
                <el-input
                  v-model="problemText"
                  type="textarea"
                  :autosize="false"
                  placeholder="粘贴题目全文（可从 OJ 复制，含 #### 标题、$$ 公式等）"
                  class="workspace-textarea"
                />
              </el-form-item>
              <el-form-item class="workspace-form-actions">
                <el-button
                  type="primary"
                  :loading="loadingAnalyze"
                  :icon="Search"
                  @click="analyzeProblem"
                >
                  分析问题
                </el-button>
              </el-form-item>
            </el-form>

            <!-- 解析后的题目正文预览：放在输入框下方，避免占用右侧规则区 -->
            <div v-if="analysis" class="workspace-input-preview">
              <div class="workspace-input-preview__head">
                <span class="preview-section-title">题目正文预览</span>
                <span v-if="analysis.confidence != null" class="analysis-confidence">
                  <span class="meta-label">置信度</span>
                  <el-tag type="success" size="small">{{ (analysis.confidence * 100).toFixed(1) }}%</el-tag>
                </span>
                <span v-else class="muted meta-label">置信度 —</span>
              </div>
              <div v-if="analysis.description" class="analysis-desc-md analysis-desc-md--preview analysis-desc-md--under-input">
                <MarkdownContent :source="analysis.description" />
              </div>
              <p v-else class="muted workspace-empty-desc workspace-empty-desc--tight">暂无题目描述</p>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：解析结果 -->
      <el-col :xs="24" :md="12" v-if="loadingByProblemId" class="workspace-result-col result-col">
        <el-card shadow="hover" class="card workspace-result-card">
          <template #header><div class="card-header"><span>解析结果与规则</span></div></template>
          <el-skeleton :rows="6" animated />
        </el-card>
      </el-col>
      <el-col :xs="24" :md="12" v-else-if="analysis" class="workspace-result-col result-col">
        <el-card shadow="hover" class="card workspace-result-card">
          <template #header>
            <div class="result-card-header">
              <div class="result-card-header__row">
                <div class="result-card-header__title">
                  <span class="card-header">解析结果与规则</span>
                  <el-tag v-if="analysis.problem_id" size="small" type="info" effect="plain">
                    ID {{ analysis.problem_id }}
                  </el-tag>
                </div>
                <div v-if="showDraftToolbar" class="result-card-header__toolbar">
                  <el-tooltip
                    placement="bottom-end"
                    content="已保存为草稿，可前往「我的草稿」或进入规则详情继续编辑"
                  >
                    <el-tag size="small" type="success" effect="plain" class="draft-tag">已保存</el-tag>
                  </el-tooltip>
                  <div class="draft-toolbar__links">
                    <el-button link type="primary" size="small" @click="goToProblemDetail(analysis.problem_id)">
                      规则详情
                    </el-button>
                    <span class="draft-toolbar__sep" aria-hidden="true">·</span>
                    <el-button link type="primary" size="small" @click="goToDrafts">我的草稿</el-button>
                    <template v-if="!isStudent">
                      <span class="draft-toolbar__sep" aria-hidden="true">·</span>
                      <el-button
                        link
                        type="primary"
                        size="small"
                        :loading="loadingSaveDraft"
                        @click="saveAsDraft"
                      >
                        保存
                      </el-button>
                      <span class="draft-toolbar__sep" aria-hidden="true">·</span>
                      <el-button
                        link
                        type="warning"
                        size="small"
                        :loading="loadingPublish"
                        @click="publishFromHome"
                      >
                        发布
                      </el-button>
                    </template>
                  </div>
                </div>
              </div>
            </div>
          </template>

          <div class="workspace-result-layout">
            <div class="workspace-result-main workspace-result-main--only-rules">
              <el-divider content-position="left" class="workspace-divider">输入格式</el-divider>
              <el-timeline class="workspace-timeline">
                <el-timeline-item
                  v-for="(line, idx) in unifiedInputLines"
                  :key="idx"
                  :timestamp="'第 ' + (line.line ?? idx + 1) + ' 行'"
                >
                  <div>
                    <el-tag
                      v-for="v in line.variables"
                      :key="v.name"
                      size="small"
                      class="var-tag"
                    >
                      {{ v.name }} ({{ v.type }})
                    </el-tag>
                  </div>
                </el-timeline-item>
              </el-timeline>

              <el-divider content-position="left" class="workspace-divider">约束条件</el-divider>
              <div v-if="(analysis.constraints || []).length === 0" class="muted workspace-muted-block">
                未识别到约束条件。
              </div>
              <ul v-else class="constraint-list">
                <li
                  v-for="(c, idx) in analysis.constraints || []"
                  :key="idx"
                  class="constraint-list__item"
                >
                  {{ c }}
                </li>
              </ul>

              <el-divider content-position="left" class="workspace-divider">规则 JSON</el-divider>
              <div class="rule-json-doc-tip">
                格式以
                <a href="/api/docs/JSON格式说明.md" target="_blank" rel="noopener">《JSON格式说明》</a>
                与
                <a href="/api/docs/测试数据生成补充规则-表达式约束.md" target="_blank" rel="noopener">《测试数据生成补充规则-表达式约束》</a>
                为准。表达式示例：<code>SUM(arr) >= 100</code>、<code>x + y == 50</code>、<code>MAX(arr) - MIN(arr) <= 500</code>。
              </div>
              <div class="json-header json-toolbar">
                <span class="json-header-label">编辑区</span>
                <div class="json-header-actions json-toolbar__actions">
                  <el-button
                    text
                    bg
                    size="small"
                    :disabled="!ruleJsonText"
                    @click="formatRuleJson"
                  >
                    格式化
                  </el-button>
                  <el-button
                    text
                    bg
                    size="small"
                    type="primary"
                    :loading="loadingExport"
                    :disabled="!analysis"
                    @click="exportRule('json')"
                  >
                    <el-icon class="json-toolbar__icon"><Document /></el-icon>
                    导出 JSON
                  </el-button>
                  <el-button
                    text
                    bg
                    size="small"
                    :loading="loadingExport"
                    :disabled="!analysis"
                    @click="exportRule('yaml')"
                  >
                    <el-icon class="json-toolbar__icon"><Tickets /></el-icon>
                    导出 YAML
                  </el-button>
                </div>
              </div>
              <div class="workspace-json-block">
                <el-input
                  v-model="ruleJsonText"
                  type="textarea"
                  :autosize="false"
                  class="workspace-json-textarea workspace-json-textarea--grow"
                  placeholder="解析后将显示规则 JSON，可在此编辑后点击「保存为草稿」"
                />
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :md="12" v-else class="workspace-result-col result-col">
        <el-card shadow="hover" class="card workspace-result-card workspace-result-card--empty">
          <template #header>
            <div class="card-header"><span>解析结果与规则</span></div>
          </template>
          <el-empty
            description="在左侧粘贴题目并点击「分析问题」后，输入格式与规则将显示在此栏，题目预览在左侧下方"
            :image-size="72"
          />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import http from '@/api/http';
import { ElMessage } from 'element-plus';
import { Search, Document, Tickets } from '@element-plus/icons-vue';
import MarkdownContent from '@/components/MarkdownContent.vue';

const route = useRoute();
const router = useRouter();
const currentUser = ref(null);

// 题目与解析
const problemText = ref('');
const loadingAnalyze = ref(false);
const analysis = ref(null);

const loadingExport = ref(false);
const loadingByProblemId = ref(false);
const loadingSaveDraft = ref(false);
const loadingPublish = ref(false);

const unifiedInputLines = computed(() => {
  if (!analysis.value) return [];
  const fmt = analysis.value.inputFormat || {};
  const vars = analysis.value.variables || fmt.variables || [];
  const raw = analysis.value.input_lines || analysis.value.input_spec || [];

  // 若多行的变量集合完全相同，则合并为单行展示（不依赖 format 是否含换行）
  if (raw && raw.length > 1) {
    const firstNames = (raw[0].variables || []).map((v) => v.name).sort();
    const firstKey = JSON.stringify(firstNames);
    const allSame = raw.every((item) => {
      const names = (item.variables || []).map((v) => v.name).sort();
      return JSON.stringify(names) === firstKey;
    });
    if (allSame) {
      return [
        {
          line: 1,
          variables: raw[0].variables || [],
        },
      ];
    }
  }

  if (raw && raw.length > 0) {
    return raw.map((item, idx) => ({
      ...item,
      line: item.line ?? item.line_number ?? idx + 1,
      variables: item.variables || [],
    }));
  }

  // 若后端未给 input_lines，则从 variables 推导为单行
  return vars.length
    ? [
        {
          line: 1,
          variables: vars,
        },
      ]
    : [];
});

const formattedJson = computed(() => {
  if (!analysis.value) return '';
  const rule = {
    problemId: analysis.value.problemId || analysis.value.problem_id,
    solutionLanguage: analysis.value.solutionLanguage ?? '',
    inputFormat: analysis.value.inputFormat || {
      type: 'structured',
      variables: analysis.value.variables || [],
      format: analysis.value.format || ''
    },
    testCaseRules: analysis.value.testCaseRules || {}
  };
  // 添加表达式约束（如果有）
  if (analysis.value.expressionConstraints && analysis.value.expressionConstraints.length > 0) {
    rule.inputFormat.expressionConstraints = analysis.value.expressionConstraints;
  }
  return JSON.stringify(rule, null, 2);
});

// 可编辑的规则 JSON 文本（解析后初始化，用户可修改）
const ruleJsonText = ref('');

// 解析结果变化时，同步到可编辑区域
watch(
  () => formattedJson.value,
  (val) => {
    if (val) ruleJsonText.value = val;
  },
  { immediate: true }
);

const isStudent = computed(() => currentUser.value?.role === 'student');

/** 已落库草稿：在卡片标题栏展示操作，避免占用正文与规则区域 */
const showDraftToolbar = computed(
  () => !!(analysis.value && !analysis.value.preview && analysis.value.problem_id)
);

function goToProblemDetail(problemId) {
  if (!problemId) return;
  router.push({ name: 'problemDetail', params: { id: String(problemId) } });
}

function goToDrafts() {
  router.push({ path: '/problems/drafts' });
}

function formatRuleJson() {
  if (!ruleJsonText.value?.trim()) return;
  try {
    const parsed = JSON.parse(ruleJsonText.value);
    ruleJsonText.value = JSON.stringify(parsed, null, 2);
    ElMessage.success('格式化完成');
  } catch (e) {
    ElMessage.error('JSON 格式错误，无法格式化');
  }
}

async function saveAsDraft() {
  if (!analysis.value || !analysis.value.problem_id) {
    ElMessage.warning('当前无已保存的题目，请先完成解析');
    return;
  }
  try {
    loadingSaveDraft.value = true;
    const rule = JSON.parse(ruleJsonText.value || '{}');
    const resp = await http.post('/api/save_rule', { rule, set_status_draft: true });
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '已保存为草稿');
    } else {
      ElMessage.error(resp.data?.message || '保存失败');
    }
  } catch (err) {
    console.error(err);
    if (err instanceof SyntaxError) {
      ElMessage.error('规则 JSON 格式错误，请检查后重试');
    } else {
      ElMessage.error(err.response?.data?.message || '保存失败');
    }
  } finally {
    loadingSaveDraft.value = false;
  }
}

async function publishFromHome() {
  if (!analysis.value?.problem_id) return;
  try {
    loadingPublish.value = true;
    const resp = await http.post(`/api/problems/${analysis.value.problem_id}/publish`);
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '已发布');
    } else {
      ElMessage.error(resp.data?.message || '发布失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '发布失败');
  } finally {
    loadingPublish.value = false;
  }
}

async function analyzeProblem() {
  if (!problemText.value.trim()) {
    ElMessage.warning('请输入问题描述');
    return;
  }
  try {
    loadingAnalyze.value = true;
    const resp = await http.post('/api/analyze', {
      problem_text: problemText.value,
    });
    if (resp.data && resp.data.success) {
      analysis.value = resp.data.data;
      if (analysis.value?.preview) {
        ElMessage.success('解析成功（预览模式，未保存）');
      } else {
        ElMessage.success('解析成功，已保存为草稿');
      }
    } else {
      ElMessage.error(resp.data?.message || '分析失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('网络错误或后端异常');
  } finally {
    loadingAnalyze.value = false;
  }
}

async function exportRule(format = 'json') {
  if (!analysis.value) {
    ElMessage.warning('请先完成问题分析');
    return;
  }
  try {
    loadingExport.value = true;
    const problemId = analysis.value.problem_id;
    const resp = await http.post(
      '/api/export',
      { problem_id: problemId, format },
      { responseType: 'blob' }
    );
    const blob = resp.data;
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const ext = format === 'yaml' ? 'yaml' : format === 'xml' ? 'xml' : 'json';
    a.download = `problem_${problemId}_rule.${ext}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
    ElMessage.success('规则已导出');
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '导出失败或网络错误');
  } finally {
    loadingExport.value = false;
  }
}

function loadUser() {
  const userStr = localStorage.getItem('auth_user');
  if (userStr) {
    try {
      currentUser.value = JSON.parse(userStr);
    } catch {
      currentUser.value = null;
    }
  } else {
    currentUser.value = null;
  }
}

async function loadProblemById(problemId) {
  if (!problemId) return;
  try {
    loadingByProblemId.value = true;
    const resp = await http.get(`/api/problems/${problemId}`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data;
      const variables = data.variables || data.inputFormat?.variables || [];
      // 根据当前规则结构重新推导输入行，避免使用历史的 input_lines（可能与最新规则不一致）
      const inputLines = variables.length ? [{ line: 1, variables }] : [];
      const constraints = (data.expressionConstraints || []).map((c) =>
        typeof c === 'string' ? c : (c && c.expression) || JSON.stringify(c)
      );
      analysis.value = {
        problem_id: data.problem_id || data.problemId,
        problemId: data.problemId || data.problem_id,
        title: data.title || '',
        description: data.description || '',
        // 统一使用推导出的 inputLines 作为输入行展示来源
        input_lines: inputLines,
        input_spec: inputLines,
        variables,
        inputFormat: data.inputFormat || {},
        format: data.format || '',
        expressionConstraints: data.expressionConstraints || [],
        testCaseRules: data.testCaseRules || {},
        rule: data.rule || null,
        constraints,
        confidence: 0.8,
      };
      generatedCases.value = [];
      executionResults.value = [];
      problemText.value = '';
    } else {
      ElMessage.error(resp.data?.message || '加载问题失败');
    }
  } catch (err) {
    console.error(err);
    const msg = err.response?.data?.message || err.message || '网络错误或后端异常';
    ElMessage.error(typeof msg === 'string' ? msg : '加载题目失败');
  } finally {
    loadingByProblemId.value = false;
  }
}


onMounted(() => {
  loadUser();
});
</script>

<style lang="scss" scoped>
.home-workspace {
  max-width: 1400px;
  margin: 0 auto;
  padding: 8px 4px 24px;
}

/* 工作台高度：与视窗对齐，左右两列同高 */
.workspace-main-row {
  align-items: stretch;
  min-height: min(720px, calc(100vh - 88px));
}

.workspace-input-col,
.workspace-result-col {
  display: flex;
  flex-direction: column;
}

.workspace-input-card,
.workspace-result-card:not(.workspace-result-card--empty) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-height: min(640px, calc(100vh - 88px));
}

.workspace-input-card :deep(.el-card__body),
.workspace-result-card:not(.workspace-result-card--empty) :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.workspace-input-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.workspace-input-preview {
  flex-shrink: 0;
  margin-top: 4px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
  max-height: min(380px, 42vh);
  overflow-x: hidden;
  overflow-y: auto;
  scrollbar-gutter: stable;
}

.workspace-input-preview__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  justify-content: flex-start;
}

.workspace-input-preview__head .preview-section-title {
  margin-right: auto;
}

.workspace-empty-desc--tight {
  margin-top: 0;
}

.workspace-form--stretch {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.workspace-form-item--grow {
  flex: 1;
  display: flex;
  flex-direction: column;
  margin-bottom: 12px;
  min-height: 0;

  :deep(.el-form-item__content) {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
}

.workspace-textarea {
  flex: 1;
  min-height: 200px;

  :deep(.el-textarea) {
    height: 100%;
  }
  :deep(textarea) {
    min-height: 240px;
    height: 100% !important;
    box-sizing: border-box;
    resize: vertical;
  }
}

/* 右侧：仅解析结果与规则（题目预览已移至左侧输入框下方） */
.workspace-result-layout {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  gap: 0;
}

.preview-section-title {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin-right: auto;
}

.workspace-result-main {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  /* 左侧留白，避免时间轴节点/轴线被裁切；勿用 overflow-x:hidden 裁掉时间轴 */
  overflow-x: clip;
  /* 左右对称，便于分节标题与正文左缘对齐 */
  padding: 8px 12px 16px 12px;
  display: flex;
  flex-direction: column;
  scrollbar-gutter: stable;
  gap: 0;
}

.workspace-result-main--only-rules {
  flex: 1 1 auto;
}

/* 输入格式 / 约束 / 说明等保持完整高度，不被下方 JSON 区域 flex 挤压 */
.workspace-result-main > .workspace-divider,
.workspace-result-main > .workspace-timeline,
.workspace-result-main > .workspace-muted-block,
.workspace-result-main > .rule-json-doc-tip,
.workspace-result-main > .json-toolbar {
  flex-shrink: 0;
}
.constraint-list {
  margin: 0;
  padding-left: 1.25rem;
  list-style: disc;
}
.constraint-list__item {
  margin: 0.35rem 0;
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.45;
  color: var(--el-text-color-regular);
}
.workspace-result-main > .el-tag.constraint-tag {
  flex-shrink: 0;
}

.workspace-json-block {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  margin-top: 4px;
}
.workspace-json-textarea--grow {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  :deep(.el-textarea) {
    flex: 1;
    display: flex;
    flex-direction: column;
  }
  :deep(textarea) {
    flex: 1;
    min-height: min(300px, 36vh);
    resize: vertical;
    box-sizing: border-box;
  }
}

.workspace-result-card--empty {
  min-height: min(400px, calc(100vh - 88px));
  :deep(.el-empty) {
    padding: 24px 0;
  }
}

@media (max-width: 991px) {
  .result-col {
    margin-top: 16px;
  }
  .workspace-main-row {
    min-height: min(560px, calc(100vh - 120px));
  }
}

/* 右侧解析卡片标题：标题 + 草稿快捷操作（不占正文高度） */
.result-card-header {
  width: 100%;
}
.result-card-header__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  width: 100%;
}
.result-card-header__title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}
.result-card-header__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  max-width: 100%;
}
.draft-toolbar__links {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0;
}
.draft-toolbar__sep {
  color: #dcdfe6;
  user-select: none;
  padding: 0 1px;
  font-weight: 600;
}
.draft-tag {
  cursor: default;
}

.card-header--split {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.card-header-hint {
  font-size: 12px;
  font-weight: 400;
  color: #909399;
}

.workspace-textarea :deep(textarea) {
  font-family: inherit;
  line-height: 1.55;
}
.workspace-form-actions {
  margin-bottom: 0;
}

.analysis-meta-row {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  margin-bottom: 10px;
}
.analysis-confidence {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.meta-label {
  font-size: 12px;
  color: #909399;
}
.workspace-empty-desc {
  margin: 8px 0 0;
  font-size: 13px;
}

.workspace-divider {
  margin: 2px 0 14px;
}
/* Element Plus 默认 left:20px + padding，导致「输入格式」等比正文更靠右；与正文统一左缘 */
:deep(.workspace-divider.el-divider--horizontal .el-divider__text) {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
}
:deep(.workspace-divider.el-divider--horizontal .el-divider__text.is-left) {
  left: 0;
  transform: translateY(-50%);
  padding-left: 0;
  padding-right: 12px;
}

.workspace-timeline {
  margin-top: 0;
  width: 100%;
  box-sizing: border-box;
}
/* 时间轴默认 ul 上 padding-left:40px，与分节标题左缘不齐；节点仍由 item wrapper 的 padding 留出 */
.workspace-timeline :deep(.el-timeline.is-start) {
  padding-left: 0;
}
.workspace-muted-block {
  margin-bottom: 8px;
  padding-left: 0;
}

.workspace-json-textarea :deep(textarea) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New',
    monospace;
  font-size: 12px;
  line-height: 1.45;
}

.json-header-label {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
}
.json-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
  margin-bottom: 8px;
}
.json-header-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

/* 规则 JSON 工具栏：浅色条 + 文字按钮，避免大块实心主色 */
.json-toolbar {
  padding: 6px 10px;
  margin-top: 8px;
  margin-left: 0;
  margin-right: 0;
  margin-bottom: 6px;
  background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}
.json-toolbar__actions {
  gap: 4px;
}
.json-toolbar__icon {
  margin-right: 4px;
  font-size: 14px;
  vertical-align: -2px;
}

.card {
  border-radius: 8px;
  border: 1px solid #e6ebf5;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
}

.card-header {
  font-weight: 600;
  font-size: 15px;
  color: #303133;
}

.row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 8px 0;
}

.grow {
  flex: 1;
}

textarea {
  width: 100%;
  padding: 8px;
  border-radius: 4px;
  border: 1px solid #d1d5db;
  font-family: monospace;
  resize: vertical;
  margin: 8px 0;
}

input[type='number'],
input[type='text'] {
  padding: 4px 8px;
  border-radius: 4px;
  border: 1px solid #d1d5db;
  min-width: 120px;
}

.analysis-desc-md {
  margin: 0;
  padding: 0;
  background: #fafafa;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  padding: 10px 12px;
  max-height: min(520px, 52vh);
  overflow-y: auto;
}

/* 题目正文预览（Markdown）：左侧在输入框下由父级滚动；样式复用 */
.analysis-desc-md--preview {
  flex: 1 1 auto;
  min-height: 120px;
  max-height: 100%;
  overflow-y: auto;
  font-size: 14px;
  line-height: 1.55;
}
.analysis-desc-md--under-input {
  flex: none;
  max-height: none;
  overflow: visible;
}
.analysis-desc-md--preview :deep(h1),
.analysis-desc-md--preview :deep(h2),
.analysis-desc-md--preview :deep(h3) {
  font-size: 1.12em;
  margin: 0.45em 0;
}

.rule-json-doc-tip {
  font-size: 12px;
  color: #606266;
  margin-top: 12px;
  margin-bottom: 6px;
  padding-left: 0;
}
.rule-json-doc-tip a {
  color: var(--el-color-primary);
}
.rule-json-doc-tip code {
  background: #f5f7fa;
  padding: 0 4px;
  border-radius: 2px;
}

.muted {
  color: #6b7280;
  font-size: 13px;
}

.pending-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 10px;
  margin-bottom: 8px;
  border-radius: 4px;
  background: #f5f7fa;
}

.pending-main {
  display: flex;
  flex-direction: column;
}

.pending-title {
  font-size: 13px;
  color: #606266;
}

.pending-count {
  font-size: 22px;
  font-weight: 600;
  color: #f56c6c;
  line-height: 1.2;
  margin-top: 2px;
}

.table {
  width: 100%;
  border-collapse: collapse;
  margin-top: 8px;
  font-size: 13px;
}

.table th,
.table td {
  border: 1px solid #e5e7eb;
  padding: 6px 8px;
  text-align: left;
}

.table th {
  background-color: #f9fafb;
}

code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas,
    'Liberation Mono', 'Courier New', monospace;
}

.tag {
  display: inline-block;
  padding: 2px 6px;
  border-radius: 999px;
  font-size: 12px;
  color: #fff;
}

.tag-normal {
  background-color: #16a34a;
}

.tag-boundary {
  background-color: #f59e0b;
}

.tag-exception {
  background-color: #dc2626;
}

.tag-success {
  background-color: #16a34a;
}

.tag-danger {
  background-color: #dc2626;
}
</style>

