<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>规则详情 - 题目 #{{ problemId }}</span>
          <div class="header-actions">
            <el-tag
              v-if="detail?.status"
              size="small"
              :type="detail.status === 'published' ? 'success' : 'info'"
            >
              {{ detail.status === 'published' ? '已发布' : '草稿' }}
            </el-tag>
            <el-button
              v-if="!isStudent"
              type="primary"
              size="small"
              :loading="validating"
              :icon="CircleCheck"
              @click="runValidation"
            >
              规则校验
            </el-button>
            <el-button
              v-if="!isStudent"
              type="warning"
              size="small"
              :loading="conflictValidating"
              :icon="Warning"
              @click="runConflictValidation"
            >
              冲突检测
            </el-button>
            <el-button
              v-if="!isStudent"
              type="info"
              size="small"
              :loading="logicValidating"
              :icon="CircleCheck"
              @click="runLogicValidation"
            >
              逻辑校验
            </el-button>
            <el-button
              v-if="!isStudent"
              type="success"
              size="small"
              :loading="consistencyValidating"
              :icon="CircleCheck"
              @click="runConsistencyValidation"
            >
              一致性校验
            </el-button>
            <el-button
              v-if="!isStudent"
              type="success"
              size="small"
              :loading="similarityValidating"
              :icon="Collection"
              @click="runSimilarityValidation"
            >
              相似度校验
            </el-button>
            <el-button
              type="primary"
              size="small"
              :loading="llmValidating"
              :icon="CircleCheck"
              @click="runLlmValidation"
            >
              大模型辅助校验
            </el-button>
            <el-button
              v-if="!isStudent && detail?.status === 'draft'"
              type="success"
              size="small"
              :loading="publishing"
              :icon="Promotion"
              @click="publishProblem"
            >
              发布
            </el-button>
            <el-button
              v-if="!isStudent && detail?.status === 'published'"
              type="warning"
              size="small"
              :loading="publishing"
              :icon="Finished"
              @click="unpublishProblem"
            >
              撤销发布为草稿
            </el-button>
            <el-button size="small" :icon="ArrowLeft" @click="goBack">
              返回列表
            </el-button>
          </div>
        </div>
      </template>

      <el-skeleton v-if="loading" :rows="6" animated />

      <template v-else>
        <div v-if="!detail" class="muted">未找到该题目的规则信息。</div>

        <template v-else>
          <div class="summary">
            <p>
              <strong>标题：</strong>
              {{ detail.title || `题目 #${problemId}` }}
            </p>
            <p>
              <strong>语言：</strong>
              {{ detail.solutionLanguage || '—' }}
            </p>
            <p><strong>描述：</strong></p>
            <div v-if="detail.description" class="problem-description-wrap">
              <MarkdownContent :source="detail.description" />
            </div>
            <p v-else class="muted">——</p>
            <p>
              <strong>分类：</strong>
              <el-tag v-if="detail.category" size="small">
                {{ detail.category.name }}
              </el-tag>
              <span v-else class="muted">未分类</span>
            </p>
            <p>
              <strong>标签：</strong>
              <template v-if="!tagEditMode">
                <span v-if="!detail.tags || detail.tags.length === 0" class="muted">
                  无
                </span>
                <el-tag
                  v-else
                  v-for="t in detail.tags"
                  :key="t.id"
                  size="small"
                  class="constraint-tag"
                >
                  {{ t.name }}
                </el-tag>
                <el-button
                  v-if="!isStudent"
                  type="primary"
                  link
                  size="small"
                  style="margin-left: 8px"
                  @click="startTagEdit"
                >
                  编辑
                </el-button>
              </template>
              <template v-else>
                <el-select
                  v-model="editingTagIds"
                  multiple
                  filterable
                  allow-create
                  default-first-option
                  placeholder="选择或输入新标签"
                  size="small"
                  style="width: 320px; margin-right: 8px"
                  :loading="loadingAllTags"
                  @create="handleCreateTag"
                >
                  <el-option
                    v-for="t in allTags"
                    :key="t.id"
                    :label="t.name"
                    :value="t.id"
                  />
                </el-select>
                <el-button type="primary" size="small" :loading="savingTags" @click="saveTags">
                  保存
                </el-button>
                <el-button size="small" @click="cancelTagEdit">取消</el-button>
              </template>
            </p>
          </div>

          <el-tabs v-model="activeTab" style="margin-top: 12px">
            <el-tab-pane label="规则概览" name="overview">
              <h4 class="rule-section-title">输入格式</h4>
              <div v-if="!inputVariables.length" class="muted">暂无输入变量信息。</div>
              <el-table
                v-else
                :data="inputVariables"
                size="small"
                style="width: 100%; margin-top: 8px"
              >
                <el-table-column prop="name" label="变量名" width="140" />
                <el-table-column prop="type" label="类型" width="140" />
                <el-table-column prop="description" label="说明" />
              </el-table>

              <h4 class="rule-section-title rule-section-title--spaced">约束条件</h4>
              <div v-if="!expressionConstraints.length" class="muted">
                未配置表达式约束。
              </div>
              <el-tag
                v-else
                v-for="(c, idx) in expressionConstraints"
                :key="idx"
                size="small"
                class="constraint-tag"
                type="info"
              >
                {{ c.expression || c }}
              </el-tag>

              <h4 class="rule-section-title rule-section-title--spaced">测试用例规则</h4>
              <div v-if="!testCaseRules">
                <span class="muted">尚未配置测试用例规则。</span>
              </div>
              <div v-else>
                <p class="muted">
                  总用例数：
                  <strong>{{ testCaseRules.totalCount ?? '未指定' }}</strong>
                </p>
                <el-table
                  v-if="(testCaseRules.strategies || []).length"
                  :data="testCaseRules.strategies"
                  size="small"
                  style="width: 100%; margin-top: 8px"
                >
                  <el-table-column prop="strategy" label="策略" width="160" />
                  <el-table-column prop="count" label="数量" width="120" />
                  <el-table-column prop="description" label="说明" />
                </el-table>
              </div>
            </el-tab-pane>

            <el-tab-pane label="规则 JSON" name="json">
              <div class="rule-json-doc-tip">
                格式以
                <a href="/api/docs/JSON格式说明.md" target="_blank" rel="noopener">《JSON格式说明》</a>
                与
                <a href="/api/docs/测试数据生成补充规则-表达式约束.md" target="_blank" rel="noopener">《测试数据生成补充规则-表达式约束》</a>
                为准。表达式示例：<code>SUM(arr) >= 100</code>、<code>x + y == 50</code>、<code>MAX(arr) - MIN(arr) <= 500</code>。
              </div>
              <div class="json-toolbar">
                <div class="left-actions">
                  <el-button type="primary" size="small" :icon="MagicStick" @click="formatJson">
                    格式化
                  </el-button>
                  <el-button
                    type="success"
                    size="small"
                    :loading="savingRule"
                    :disabled="isStudent"
                    :icon="CircleCheck"
                    @click="saveRule"
                  >
                    保存规则
                  </el-button>
                  <el-button
                    v-if="!isStudent"
                    type="primary"
                    size="small"
                    :icon="Collection"
                    @click="saveAsTemplate"
                  >
                    保存为模板
                  </el-button>
                </div>
                <div
                  v-if="!isStudent && recommendedTemplates.length"
                  class="right-recommend"
                >
                  <span class="muted" style="margin-right: 4px">推荐模板：</span>
                  <el-tag
                    v-for="tpl in recommendedTemplates"
                    :key="tpl.id"
                    size="small"
                    type="info"
                    class="recommend-tag"
                    @click="applyTemplate(tpl)"
                  >
                    {{ tpl.name }}
                  </el-tag>
                </div>
              </div>
              <el-input
                v-model="ruleJson"
                type="textarea"
                :rows="18"
                spellcheck="false"
                placeholder='{"problemId":"","solutionLanguage":"","inputFormat":{"type":"structured","variables":[],"format":""},"testCaseRules":{"totalCount":6,"strategies":[]}}'
              />
            </el-tab-pane>

            <el-tab-pane label="版本历史" name="versions">
              <div class="versions-toolbar">
                <el-button
                  type="primary"
                  size="small"
                  :loading="loadingVersions"
                  @click="loadVersions"
                >
                  刷新版本
                </el-button>
              </div>
              <el-skeleton v-if="loadingVersions" :rows="4" animated />
              <el-empty
                v-else-if="versions.length === 0"
                description="暂无版本记录"
              />
              <el-table
                v-else
                :data="versions"
                size="small"
                style="width: 100%; margin-top: 8px"
              >
                <el-table-column prop="id" label="ID" width="80" />
                <el-table-column prop="version_number" label="版本号" width="90" />
                <el-table-column prop="version_name" label="版本名" width="120" />
                <el-table-column prop="change_type" label="变更类型" width="100" />
                <el-table-column prop="validation_status" label="校验状态" width="100">
                  <template #default="{ row }">
                    <el-tag
                      :type="row.validation_status === 'passed' ? 'success' : row.validation_status === 'failed' ? 'danger' : 'info'"
                      size="small"
                    >
                      {{
                        row.validation_status === 'passed'
                          ? '通过'
                          : row.validation_status === 'failed'
                            ? '失败'
                            : '待校验'
                      }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column
                  prop="change_summary"
                  label="变更说明"
                  min-width="200"
                  show-overflow-tooltip
                />
                <el-table-column prop="created_at" label="创建时间" width="180" />
                <el-table-column
                  v-if="!isStudent"
                  label="操作"
                  min-width="320"
                  fixed="right"
                >
                  <template #default="{ row }">
                    <div class="version-actions">
                      <el-button
                        type="primary"
                        size="small"
                        @click="applyVersion(row)"
                      >
                        载入到编辑区
                      </el-button>
                      <el-button
                        type="info"
                        size="small"
                        @click="compareWithCurrent(row)"
                      >
                        对比当前
                      </el-button>
                      <el-button
                        type="warning"
                        size="small"
                        @click="rollbackVersionRow(row)"
                      >
                        回滚到此版本
                      </el-button>
                    </div>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>

            <el-tab-pane label="校验结果" name="validation">
              <div class="validations-toolbar">
                <el-button
                  type="primary"
                  size="small"
                  :loading="loadingValidations"
                  @click="loadValidations"
                >
                  刷新校验记录
                </el-button>
                <el-button
                  type="default"
                  size="small"
                  :loading="loadingSimilarities"
                  @click="loadSimilarities"
                >
                  刷新相似题目
                </el-button>
              </div>
              <h4 class="section-title">相似题目</h4>
              <el-skeleton v-if="loadingSimilarities" :rows="2" animated />
              <el-empty
                v-else-if="similarities.length === 0"
                description="暂无相似题目记录，请先点击上方「相似度校验」"
              />
              <el-table
                v-else
                :data="similarities"
                size="small"
                style="width: 100%; margin-bottom: 16px"
              >
                <el-table-column prop="other_problem_id" label="题目 ID" width="100" />
                <el-table-column prop="other_title" label="题目名称" min-width="180" show-overflow-tooltip />
                <el-table-column prop="similarity_type" label="类型" width="100">
                  <template #default="{ row }">
                    {{ row.similarity_type === 'structure' ? '结构' : row.similarity_type }}
                  </template>
                </el-table-column>
                <el-table-column prop="similarity_score" label="相似度" width="100">
                  <template #default="{ row }">
                    <el-tag :type="row.similarity_score >= 0.8 ? 'warning' : row.similarity_score >= 0.5 ? 'info' : 'success'" size="small">
                      {{ (Number(row.similarity_score) * 100).toFixed(0) }}%
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="computed_at" label="计算时间" width="170" />
                <el-table-column label="操作" width="100" fixed="right">
                  <template #default="{ row }">
                    <el-button type="primary" size="small" link @click="goProblem(row.other_problem_id)">
                      查看题目
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
              <h4 class="section-title">校验记录</h4>
              <el-skeleton v-if="loadingValidations" :rows="4" animated />
              <el-empty
                v-else-if="validations.length === 0"
                description="暂无校验记录，请先在上方触发“规则校验”或“冲突检测”"
              />
              <el-table
                v-else
                :data="validations"
                size="small"
                style="width: 100%; margin-top: 8px"
              >
                <el-table-column prop="id" label="ID" width="80" />
                <el-table-column prop="validation_type" label="类型" width="120">
                  <template #default="{ row }">
                    {{ validationTypeMap[row.validation_type] || row.validation_type }}
                  </template>
                </el-table-column>
                <el-table-column prop="status" label="状态" width="100">
                  <template #default="{ row }">
                    <el-tag
                      :type="row.status === 'passed' ? 'success' : row.status === 'failed' ? 'danger' : 'warning'"
                      size="small"
                    >
                      {{ validationStatusMap[row.status] || row.status }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="score" label="得分" width="90" />
                <el-table-column
                  prop="result_summary"
                  label="摘要"
                  min-width="220"
                  show-overflow-tooltip
                />
                <el-table-column prop="validated_at" label="时间" width="180" />
                <el-table-column label="操作" width="100" fixed="right">
                  <template #default="{ row }">
                    <el-button type="primary" size="small" link @click="goValidationReport(row.id)">
                      报告
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </template>
      </template>
    </el-card>

    <el-dialog
      v-model="compareDialogVisible"
      title="版本对比"
      width="80%"
    >
      <div class="compare-dialog">
        <div class="json-container">
          <div class="json-pane">
            <h4>历史版本（ID: {{ compareTargetVersion?.id || '-' }}）</h4>
            <el-input
              type="textarea"
              :rows="20"
              :model-value="compareOldJson"
              readonly
            />
          </div>
          <div class="json-pane">
            <h4>当前编辑区</h4>
            <el-input
              type="textarea"
              :rows="20"
              :model-value="compareCurrentJson"
              readonly
            />
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import {
  CircleCheck,
  Warning,
  Promotion,
  Finished,
  ArrowLeft,
  MagicStick,
  Collection,
} from '@element-plus/icons-vue';
import http from '@/api/http';
import { listTags, createTag, updateProblemTags } from '@/api/problem-meta';
import { createTemplate, recommendTemplatesByProblem, applyTemplateRecord } from '@/api/template';
import { rollbackVersion as apiRollbackVersion } from '@/api/version';
import MarkdownContent from '@/components/MarkdownContent.vue';

const route = useRoute();
const router = useRouter();
const savingRule = ref(false);
const publishing = ref(false);
const currentUser = ref(null);

const problemId = computed(() => route.params.id);
const activeTab = ref('overview');
const loading = ref(false);
const detail = ref(null);
const ruleJson = ref('');
const versions = ref([]);
const loadingVersions = ref(false);
const validating = ref(false);
const conflictValidating = ref(false);
const validations = ref([]);
const loadingValidations = ref(false);
const logicValidating = ref(false);
const similarityValidating = ref(false);
const consistencyValidating = ref(false);
const llmValidating = ref(false);
const similarities = ref([]);
const loadingSimilarities = ref(false);
const recommendedTemplates = ref([]);

const compareDialogVisible = ref(false);
const compareTargetVersion = ref(null);
const compareCurrentJson = ref('');
const compareOldJson = ref('');

const tagEditMode = ref(false);
const allTags = ref([]);
const loadingAllTags = ref(false);
const editingTagIds = ref([]);
const savingTags = ref(false);

const validationTypeMap = {
  completeness: '完整性',
  conflict: '冲突',
  logic: '逻辑',
  consistency: '一致性',
  similarity: '相似度',
  llm: '大模型辅助',
};

const validationStatusMap = { passed: '通过', failed: '失败', warning: '警告' };

const inputVariables = computed(() => {
  if (!detail.value) return [];
  const fmt = detail.value.inputFormat || {};
  return fmt.variables || [];
});

const expressionConstraints = computed(() => {
  if (!detail.value) return [];
  return (
    detail.value.expressionConstraints ||
    detail.value.inputFormat?.expressionConstraints ||
    []
  );
});

const testCaseRules = computed(() => {
  if (!detail.value) return null;
  return detail.value.testCaseRules || null;
});

const isStudent = computed(() => currentUser.value?.role === 'student');

async function loadDetail() {
  try {
    loading.value = true;
    const resp = await http.get(`/api/problems/${problemId.value}`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data || {};
      detail.value = {
        problemId: data.problemId || data.problem_id || problemId.value,
        solutionLanguage: data.solutionLanguage ?? '',
        inputFormat: data.inputFormat || {},
        testCaseRules: data.testCaseRules || null,
        expressionConstraints: data.expressionConstraints || [],
        title: data.title || '',
        description: data.description || '',
        variables: data.variables || [],
        format: data.format || '',
        rule: data.rule || null,
        status: data.status || 'draft',
        visibility: data.visibility || 'private',
        category: data.category || null,
        tags: data.tags || [],
      };

      const rule =
        detail.value.rule ||
        {
          problemId: detail.value.problemId,
          solutionLanguage: detail.value.solutionLanguage,
          inputFormat: detail.value.inputFormat,
          testCaseRules: detail.value.testCaseRules || {},
        };
      ruleJson.value = JSON.stringify(rule, null, 2);
      await loadRecommendedTemplates();
    } else {
      ElMessage.error(resp.data?.message || '加载规则详情失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('网络错误或后端异常');
  } finally {
    loading.value = false;
  }
}

async function loadVersions() {
  if (!problemId.value) return;
  try {
    loadingVersions.value = true;
    const resp = await http.get('/api/versions', {
      params: { problem_id: problemId.value },
    });
    if (resp.data && resp.data.success) {
      versions.value = resp.data.data || [];
    } else {
      versions.value = [];
    }
  } catch (err) {
    console.error(err);
    versions.value = [];
    ElMessage.error('加载版本历史失败');
  } finally {
    loadingVersions.value = false;
  }
}

async function applyVersion(row) {
  if (!row || !row.id) return;
  try {
    const resp = await http.get(`/api/versions/${row.id}`);
    if (resp.data && resp.data.success && resp.data.data) {
      const data = resp.data.data;
      const snapshot = data.rule_json || data.rule || null;
      if (!snapshot) {
        ElMessage.warning('该版本没有规则快照');
        return;
      }
      ruleJson.value = JSON.stringify(snapshot, null, 2);
      activeTab.value = 'json';
      ElMessage.success('已载入该版本到编辑区，请确认后点击“保存规则”生效');
    } else {
      ElMessage.error(resp.data?.message || '获取版本详情失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('获取版本详情失败或网络错误');
  }
}

async function compareWithCurrent(row) {
  if (!row || !row.id) return;
  try {
    const resp = await http.get(`/api/versions/${row.id}`);
    if (resp.data && resp.data.success && resp.data.data) {
      const data = resp.data.data;
      const snapshot = data.rule_json || data.rule || null;
      if (!snapshot) {
        ElMessage.warning('该版本没有规则快照');
        return;
      }
      compareTargetVersion.value = data;
      compareOldJson.value = JSON.stringify(snapshot, null, 2);
      compareCurrentJson.value = ruleJson.value || '';
      compareDialogVisible.value = true;
    } else {
      ElMessage.error(resp.data?.message || '获取版本详情失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('获取版本详情失败或网络错误');
  }
}

async function rollbackVersionRow(row) {
  if (!row || !row.id) return;
  try {
    const resp = await apiRollbackVersion(row.id);
    if (resp.data && resp.data.success) {
      ElMessage.success(resp.data.message || '已回滚到该版本');
      await loadDetail();
      await loadVersions();
    } else {
      ElMessage.error(resp.data?.message || '回滚失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '回滚失败或网络错误');
  }
}

async function loadSimilarities() {
  if (!problemId.value) return;
  try {
    loadingSimilarities.value = true;
    const resp = await http.get(`/api/problems/${problemId.value}/similarities`);
    if (resp.data?.success) {
      similarities.value = resp.data.data || [];
    } else {
      similarities.value = [];
    }
  } catch (err) {
    console.error(err);
    similarities.value = [];
  } finally {
    loadingSimilarities.value = false;
  }
}

function goProblem(id) {
  if (!id) return;
  router.push({ name: 'problemDetail', params: { id: String(id) } });
}

async function loadValidations() {
  if (!problemId.value) return;
  try {
    loadingValidations.value = true;
    const resp = await http.get('/api/validations', {
      params: { problem_id: problemId.value },
    });
    if (resp.data && resp.data.success) {
      validations.value = resp.data.data || [];
    } else {
      validations.value = [];
    }
  } catch (err) {
    console.error(err);
    validations.value = [];
    ElMessage.error('加载校验记录失败');
  } finally {
    loadingValidations.value = false;
  }
}

function goValidationReport(id) {
  if (!id) return;
  router.push({ name: 'validationReport', params: { id } });
}

function formatJson() {
  if (!ruleJson.value.trim()) return;
  try {
    const parsed = JSON.parse(ruleJson.value);
    ruleJson.value = JSON.stringify(parsed, null, 2);
    ElMessage.success('格式化完成');
  } catch (e) {
    ElMessage.error('JSON 格式错误，无法解析');
  }
}

async function saveRule() {
  if (!ruleJson.value.trim()) {
    ElMessage.warning('规则内容为空');
    return;
  }
  try {
    savingRule.value = true;
    const parsed = JSON.parse(ruleJson.value);
    const resp = await http.post('/api/save_rule', { rule: parsed });
    if (resp.data && resp.data.success) {
      ElMessage.success(resp.data.message || '保存成功');
      await loadDetail();
    } else {
      const msg = resp.data?.message || '保存失败';
      const schemaErrors = resp.data?.schemaErrors;
      ElMessage.error(schemaErrors?.length ? `${msg}：${schemaErrors.join('；')}` : msg);
    }
  } catch (e) {
    console.error(e);
    if (e instanceof SyntaxError) {
      ElMessage.error('规则 JSON 不是合法的 JSON 格式');
    } else if (e.response?.status === 400 && e.response?.data?.schemaErrors?.length) {
      ElMessage.error((e.response.data.message || '规则不符合规范') + '：' + e.response.data.schemaErrors.join('；'));
    } else {
      ElMessage.error(e.response?.data?.message || '保存失败或网络错误');
    }
  } finally {
    savingRule.value = false;
  }
}

async function startTagEdit() {
  tagEditMode.value = true;
  editingTagIds.value = (detail.value?.tags || []).map((t) => t.id);
  try {
    loadingAllTags.value = true;
    const resp = await listTags();
    if (resp.data?.success && Array.isArray(resp.data.data)) {
      allTags.value = resp.data.data;
    } else {
      allTags.value = [];
    }
  } catch (err) {
    console.error(err);
    allTags.value = [];
  } finally {
    loadingAllTags.value = false;
  }
}

function cancelTagEdit() {
  tagEditMode.value = false;
  editingTagIds.value = [];
}

async function handleCreateTag(name) {
  const n = (name || '').trim();
  if (!n) return;
  try {
    const resp = await createTag({ name: n });
    if (resp.data?.success && resp.data.data) {
      const t = resp.data.data;
      if (!allTags.value.some((x) => x.id === t.id)) {
        allTags.value.push(t);
      }
      if (!editingTagIds.value.includes(t.id)) {
        editingTagIds.value = [...editingTagIds.value, t.id];
      }
      ElMessage.success(`已创建标签「${t.name}」`);
    } else {
      ElMessage.error(resp.data?.message || '创建标签失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '创建标签失败');
  }
}

async function saveTags() {
  if (!problemId.value) return;
  try {
    savingTags.value = true;
    const resp = await updateProblemTags(problemId.value, editingTagIds.value);
    if (resp.data?.success) {
      ElMessage.success('标签已保存');
      if (detail.value) {
        detail.value.tags = allTags.value.filter((t) => editingTagIds.value.includes(t.id));
      }
      tagEditMode.value = false;
    } else {
      ElMessage.error(resp.data?.message || '保存标签失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '保存标签失败');
  } finally {
    savingTags.value = false;
  }
}

async function loadRecommendedTemplates() {
  if (!detail.value?.problemId) return;
  try {
    const resp = await recommendTemplatesByProblem(detail.value.problemId, {
      limit: 3,
    });
    if (resp.data?.success) {
      recommendedTemplates.value = resp.data.data || [];
    } else {
      recommendedTemplates.value = [];
    }
  } catch (err) {
    console.error(err);
    recommendedTemplates.value = [];
  }
}

async function applyTemplate(tpl) {
  if (!tpl || !tpl.template_json) {
    ElMessage.warning('该模板没有规则内容');
    return;
  }
  try {
    if (tpl.id) {
      try {
        await applyTemplateRecord(tpl.id);
      } catch (_) { /* 忽略统计失败 */ }
    }
    const merged = JSON.stringify(tpl.template_json, null, 2);
    ruleJson.value = merged;
    activeTab.value = 'json';
    ElMessage.success(`已应用模板「${tpl.name}」，请根据题目实际情况微调后保存。`);
  } catch (e) {
    console.error(e);
    ElMessage.error('应用模板失败');
  }
}

async function saveAsTemplate() {
  if (!ruleJson.value.trim()) {
    ElMessage.warning('规则内容为空，无法保存为模板');
    return;
  }
  try {
    const parsed = JSON.parse(ruleJson.value);
    const name =
      (detail.value?.title && `${detail.value.title}（规则模板）`) ||
      `题目 ${detail.value?.problemId || problemId.value} 规则模板`;
    const category =
      parsed.inputFormat?.type === 'structured'
        ? (parsed.inputFormat.variables || []).some((v) => v.type === 'array' || v.type === 'array2d')
          ? 'array'
          : 'number'
        : 'other';
    const description =
      detail.value?.description ||
      parsed.inputFormat?.description ||
      '由题目规则自动生成的模板';
    const resp = await createTemplate({
      name,
      category,
      description,
      template_json: parsed,
    });
    if (resp.data?.success) {
      ElMessage.success('已保存为规则模板，可在模板库查看');
    } else {
      ElMessage.error(resp.data?.message || '保存模板失败');
    }
  } catch (e) {
    console.error(e);
    if (e instanceof SyntaxError) {
      ElMessage.error('当前规则 JSON 不是合法的 JSON，无法保存为模板');
    } else {
      ElMessage.error(e.response?.data?.message || '保存模板失败或网络错误');
    }
  }
}

function goBack() {
  router.push({ name: 'problems' });
}

async function publishProblem() {
  if (!detail.value) return;
  try {
    publishing.value = true;
    const resp = await http.post(`/api/problems/${detail.value.problemId}/publish`);
    if (resp.data && resp.data.success) {
      ElMessage.success(resp.data.message || '发布成功');
      await loadDetail();
    } else {
      ElMessage.error(resp.data?.message || '发布失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '发布失败或接口错误');
  } finally {
    publishing.value = false;
  }
}

async function runValidation() {
  if (!problemId.value) return;
  try {
    validating.value = true;
    const resp = await http.post(`/api/problems/${problemId.value}/validate`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data || {};
      ElMessage.success(
        `规则校验完成，状态：${data.status || '未知'}，得分：${
          data.score != null ? data.score.toFixed(2) : '—'
        }`,
      );
      // 刷新版本 Tab 中的校验状态
      if (activeTab.value === 'versions') {
        await loadVersions();
      }
      // 跳转到校验报告（如果有记录ID）
      if (data.id) {
        router.push({ name: 'validationReport', params: { id: data.id } });
      }
    } else {
      ElMessage.error(resp.data?.message || '规则校验失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '规则校验失败或网络错误');
  } finally {
    validating.value = false;
  }
}

async function runConflictValidation() {
  if (!problemId.value) return;
  try {
    conflictValidating.value = true;
    const resp = await http.post(`/api/problems/${problemId.value}/validate-conflict`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data || {};
      ElMessage.success(
        `冲突检测完成，状态：${data.status || '未知'}，得分：${
          data.score != null ? data.score.toFixed(2) : '—'
        }`,
      );
      if (activeTab.value === 'versions') {
        await loadVersions();
      }
      if (data.id) {
        router.push({ name: 'validationReport', params: { id: data.id } });
      }
    } else {
      ElMessage.error(resp.data?.message || '冲突检测失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '冲突检测失败或网络错误');
  } finally {
    conflictValidating.value = false;
  }
}

async function runLogicValidation() {
  if (!problemId.value) return;
  try {
    logicValidating.value = true;
    const resp = await http.post(`/api/problems/${problemId.value}/validate-logic`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data || {};
      ElMessage.success(
        `逻辑校验完成，状态：${data.status || '未知'}，得分：${
          data.score != null ? data.score.toFixed(2) : '—'
        }`,
      );
      if (activeTab.value === 'versions') {
        await loadVersions();
      }
      if (data.id) {
        router.push({ name: 'validationReport', params: { id: data.id } });
      }
    } else {
      ElMessage.error(resp.data?.message || '逻辑校验失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '逻辑校验失败或网络错误');
  } finally {
    logicValidating.value = false;
  }
}

async function runConsistencyValidation() {
  if (!problemId.value) return;
  try {
    consistencyValidating.value = true;
    const resp = await http.post(`/api/problems/${problemId.value}/validate-consistency`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data || {};
      ElMessage.success(
        `一致性校验完成，状态：${data.status || '未知'}，得分：${
          data.score != null ? data.score.toFixed(2) : '—'
        }`,
      );
      if (activeTab.value === 'versions') {
        await loadVersions();
      }
      await loadValidations();
      if (data.id) {
        router.push({ name: 'validationReport', params: { id: data.id } });
      }
    } else {
      ElMessage.error(resp.data?.message || '一致性校验失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '一致性校验失败或网络错误');
  } finally {
    consistencyValidating.value = false;
  }
}

async function runSimilarityValidation() {
  if (!problemId.value) return;
  try {
    similarityValidating.value = true;
    const resp = await http.post(`/api/problems/${problemId.value}/validate-similarity`);
    if (resp.data?.success) {
      const data = resp.data.data || {};
      ElMessage.success(
        `相似度校验完成，状态：${data.status || '未知'}，共 ${data.similar_count ?? 0} 道相似题目，最高相似度 ${(data.max_similarity != null ? data.max_similarity * 100 : 0).toFixed(0)}%`,
      );
      await loadValidations();
      await loadSimilarities();
      if (data.id) {
        router.push({ name: 'validationReport', params: { id: data.id } });
      }
    } else {
      ElMessage.error(resp.data?.message || '相似度校验失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '相似度校验失败或网络错误');
  } finally {
    similarityValidating.value = false;
  }
}

async function runLlmValidation() {
  if (!problemId.value) return;
  try {
    llmValidating.value = true;
    const resp = await http.post(`/api/problems/${problemId.value}/validate-llm`);
    if (resp.data && resp.data.success) {
      const data = resp.data.data || {};
      ElMessage.success(
        `大模型辅助校验完成，状态：${data.status || '未知'}，得分：${
          data.score != null ? data.score.toFixed(2) : '—'
        }`,
      );
      if (activeTab.value === 'versions') {
        await loadVersions();
      }
      await loadValidations();
      if (data.id) {
        router.push({ name: 'validationReport', params: { id: data.id } });
      }
    } else {
      ElMessage.error(resp.data?.message || '大模型辅助校验失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '大模型辅助校验失败或网络错误');
  } finally {
    llmValidating.value = false;
  }
}

async function unpublishProblem() {
  if (!detail.value) return;
  try {
    publishing.value = true;
    const resp = await http.post(`/api/problems/${detail.value.problemId}/unpublish`);
    if (resp.data && resp.data.success) {
      ElMessage.success(resp.data.message || '已撤销发布为草稿');
      await loadDetail();
    } else {
      ElMessage.error(resp.data?.message || '操作失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '操作失败或接口错误');
  } finally {
    publishing.value = false;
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

onMounted(() => {
  loadUser();
  loadDetail();
});

watch(
  activeTab,
  (val) => {
    if (val === 'versions') {
      loadVersions();
    } else if (val === 'validation') {
      loadValidations();
      loadSimilarities();
    }
  },
  { immediate: false },
);
</script>

<style lang="scss" scoped>
.rule-section-title {
  text-align: left;
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin: 0 0 8px;
}
.rule-section-title--spaced {
  margin-top: 16px;
}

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
  gap: 10px;
  align-items: center;
}

.summary p {
  margin: 2px 0;
}

.problem-description-wrap {
  margin-top: 4px;
  padding: 8px 12px;
  background: #fafafa;
  border-radius: 6px;
  border: 1px solid #ebeef5;
}

.muted {
  font-size: 13px;
  color: #909399;
}

.constraint-tag {
  margin-right: 6px;
  margin-bottom: 6px;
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

.json-toolbar {
  margin-bottom: 8px;
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.version-actions {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 8px;
}

.validations-toolbar {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-bottom: 4px;
}

.section-title {
  margin: 12px 0 8px;
  font-size: 14px;
  color: #303133;
}
.section-title:first-of-type {
  margin-top: 0;
}

.left-actions {
  display: flex;
  gap: 8px;
}

.right-recommend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}

.recommend-tag {
  cursor: pointer;
}

.compare-dialog {
  .json-container {
    display: flex;
    gap: 12px;
  }
  .json-pane {
    flex: 1;
  }
}
</style>
