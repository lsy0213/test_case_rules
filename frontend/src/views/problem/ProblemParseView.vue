<template>
  <div class="app-container">
    <el-row :gutter="16">
      <!-- 左侧：题目输入与解析 -->
      <el-col :xs="24" :md="12">
        <el-card shadow="hover" class="card">
          <template #header>
            <div class="card-header">
              <span>题目输入与解析</span>
            </div>
          </template>
          <el-form label-position="top">
            <el-form-item label="题目描述">
              <el-input
                v-model="problemText"
                type="textarea"
                :rows="10"
                placeholder="在这里粘贴程序设计题目的描述..."
              />
            </el-form-item>
            <el-form-item label="参考解答语言（可选）">
              <el-select v-model="solutionLanguage" placeholder="未指定，由后续测试数据生成环节填写" style="width: 260px" clearable>
                <el-option label="未指定" value="" />
                <el-option label="C" value="c" />
                <el-option label="C++" value="cpp" />
                <el-option label="Java" value="java" />
                <el-option label="Python" value="python" />
              </el-select>
            </el-form-item>
            <el-form-item label="学科（建议选择，发布前必填）">
              <el-select
                v-model="selectedSubjectId"
                placeholder="选择学科（可稍后在详情页补选）"
                style="width: 260px"
                clearable
                filterable
                :loading="loadingClassify"
                @change="onSubjectChange"
              >
                <el-option
                  v-for="s in subjectOptions"
                  :key="s.id"
                  :label="s.name + (s.code ? `（${s.code}）` : '')"
                  :value="s.id"
                />
              </el-select>
              <span v-if="subjectOptions.length === 0 && !loadingClassify" class="muted classify-hint">
                当前没有可选学科，请联系管理员配置后再归类。
              </span>
            </el-form-item>
            <el-form-item label="章节 / 知识点（可选）">
              <el-select
                v-model="selectedChapterId"
                :placeholder="selectedSubjectId ? '选择章节 / 知识点' : '请先选择学科'"
                style="width: 260px"
                clearable
                filterable
                :disabled="!selectedSubjectId"
              >
                <el-option
                  v-for="c in chapterOptions"
                  :key="c.id"
                  :label="c.name"
                  :value="c.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                :loading="loadingAnalyze"
                @click="analyzeProblem"
              >
                分析问题
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧：解析结果 -->
      <el-col :xs="24" :md="12">
        <el-card shadow="hover" class="card">
          <template #header>
            <div class="card-header">
              <span>解析结果与规则预览</span>
            </div>
          </template>

          <div v-if="loadingAnalyze" class="muted">正在解析题目，请稍候...</div>
          <div v-else-if="!analysis" class="muted">请在左侧输入题目描述并点击“分析问题”。</div>

          <template v-else>
            <div class="summary">
              <p>
                <strong>问题ID：</strong>
                {{ analysis.problem_id || (analysis.preview ? '预览（未保存）' : '——') }}
              </p>
              <div v-if="analysis.description" class="parse-desc-md">
                <MarkdownContent :source="analysis.description" />
              </div>
              <p v-else class="muted">——</p>
              <p>
                <strong>置信度：</strong>
                <el-tag :type="confidenceTagType" v-if="analysis.confidence != null">
                  {{ (analysis.confidence * 100).toFixed(1) }}%
                </el-tag>
                <span v-else>—</span>
              </p>
            </div>

            <div v-if="analysis && !analysis.preview && analysis.problem_id" class="draft-actions">
              <p class="draft-hint">已保存为草稿，可前往「我的草稿」或进入规则详情继续编辑。</p>
              <div class="draft-btns">
                <el-button type="primary" size="small" @click="goToDetail">查看规则详情</el-button>
                <el-button size="small" @click="goToDrafts">我的草稿</el-button>
              </div>
            </div>

            <!-- 解析过程（论文：查看解析的中间结果和置信度得分） -->
            <template v-if="(analysis.parsing_steps || []).length > 0">
              <h4 class="section-title">解析过程</h4>
              <el-collapse class="parse-steps-collapse">
                <el-collapse-item
                  v-for="(item, idx) in analysis.parsing_steps"
                  :key="idx"
                  :name="idx"
                >
                  <template #title>
                    <span class="step-title">{{ item.step }}</span>
                    <el-tag v-if="item.step === '置信度评估' && item.data?.confidence != null" size="small" :type="item.data.confidence >= 0.7 ? 'success' : item.data.confidence >= 0.4 ? 'warning' : 'info'" style="margin-left: 8px">
                      {{ (item.data.confidence * 100).toFixed(0) }}%
                    </el-tag>
                  </template>
                  <p v-if="item.description" class="step-desc">{{ item.description }}</p>
                  <div v-if="item.data" class="step-data">
                    <template v-if="item.data.cleaned_text != null">
                      <div class="step-label">清洗后文本（片段）：</div>
                      <pre class="step-pre">{{ item.data.cleaned_text }}</pre>
                      <div v-if="item.data.tokens_sample?.length" class="step-label">词序列（前 80）：</div>
                      <div v-if="item.data.tokens_sample?.length" class="tokens-wrap">
                        <el-tag v-for="(t, i) in item.data.tokens_sample" :key="i" size="small" class="token-tag">{{ t }}</el-tag>
                      </div>
                    </template>
                    <template v-else-if="item.data.variables?.length">
                      <div class="step-label">识别变量：</div>
                      <el-tag v-for="v in item.data.variables" :key="v" size="small" class="var-tag">{{ v }}</el-tag>
                    </template>
                    <template v-else-if="item.data.type_mapping?.length">
                      <div class="step-label">类型映射：</div>
                      <ul class="step-list">
                        <li v-for="(m, i) in item.data.type_mapping" :key="i">{{ m.name }} → {{ m.type }}</li>
                      </ul>
                    </template>
                    <template v-else-if="item.data.ranges?.length">
                      <div class="step-label">取值范围：</div>
                      <ul class="step-list">
                        <li v-for="(r, i) in item.data.ranges" :key="i">{{ r.name }}: {{ Array.isArray(r.range) ? r.range.join(' ~ ') : r.range }}</li>
                      </ul>
                    </template>
                    <template v-else-if="item.data.constraints?.length">
                      <div class="step-label">约束关系：</div>
                      <ul class="step-list">
                        <li v-for="(c, i) in item.data.constraints" :key="i">{{ c }}</li>
                      </ul>
                    </template>
                    <template v-else-if="item.data.confidence != null">
                      <div class="step-label">整体置信度：</div>
                      <p>{{ (item.data.confidence * 100).toFixed(1) }}%</p>
                    </template>
                  </div>
                </el-collapse-item>
              </el-collapse>
            </template>

            <h4 class="rule-section-title">输入格式</h4>
            <el-timeline>
              <el-timeline-item
                v-for="line in unifiedInputLines"
                :key="line.line"
                :timestamp="'第 ' + line.line + ' 行'"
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

            <h4 class="rule-section-title">约束条件</h4>
            <div v-if="displayConstraints.length === 0" class="muted">
              未识别到约束条件。
            </div>
            <ul v-else class="constraint-list">
              <li
                v-for="(c, idx) in displayConstraints"
                :key="idx"
                class="constraint-list__item"
              >
                {{ c }}
              </li>
            </ul>

            <div class="rule-json-doc-tip">
              格式以
              <a href="/api/docs/JSON格式说明.md" target="_blank" rel="noopener">《JSON格式说明》</a>
              与
              <a href="/api/docs/测试数据生成补充规则-表达式约束.md" target="_blank" rel="noopener">《测试数据生成补充规则-表达式约束》</a>
              为准。表达式示例：<code>SUM(arr) >= 100</code>、<code>x + y == 50</code>、<code>MAX(arr) - MIN(arr) <= 500</code>。
            </div>
            <h4 class="rule-section-title rule-section-title--spaced">规则 JSON</h4>
            <el-input
              type="textarea"
              :rows="10"
              :model-value="formattedJson"
              readonly
            />

            <div class="actions">
              <el-button
                type="primary"
                :disabled="!analysis.problem_id"
                @click="goToDetail"
              >
                查看完整规则详情
              </el-button>
              <span v-if="analysis.preview" class="muted">
                （预览结果未保存为题库题目）
              </span>
            </div>

          </template>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import http from '@/api/http';
import MarkdownContent from '@/components/MarkdownContent.vue';
import {
  listSubjects,
  listChapters,
  listMyLeadSubjects,
} from '@/api/problem-meta';

const LS_LAST_SUBJECT = 'parse_last_subject_id';
const LS_LAST_CHAPTER = 'parse_last_chapter_id';

const router = useRouter();
const currentUser = ref(null);
const problemText = ref('');
const solutionLanguage = ref('');
const loadingAnalyze = ref(false);
const analysis = ref(null);

const allSubjects = ref([]);
const allChapters = ref([]);
const myLeadSubjectIds = ref([]);
const loadingClassify = ref(false);
const selectedSubjectId = ref(null);
const selectedChapterId = ref(null);

const subjectOptions = computed(() => {
  const role = currentUser.value?.role;
  if (role === 'course_lead' && myLeadSubjectIds.value.length > 0) {
    const allow = new Set(myLeadSubjectIds.value.map(Number));
    return allSubjects.value.filter((s) => allow.has(Number(s.id)));
  }
  return allSubjects.value;
});

const chapterOptions = computed(() => {
  if (!selectedSubjectId.value) return [];
  const sid = Number(selectedSubjectId.value);
  return allChapters.value.filter((c) => Number(c.subject_id) === sid);
});

// 新架构已删除 student 角色
const isStudent = computed(() => false);

const confidenceTagType = computed(() => {
  const c = analysis.value?.confidence;
  if (c == null) return 'info';
  if (c >= 0.7) return 'success';
  if (c >= 0.4) return 'warning';
  return 'info';
});

const unifiedInputLines = computed(() => {
  if (!analysis.value) return [];
  const fmt = analysis.value.inputFormat || {};
  const vars = analysis.value.variables || fmt.variables || [];
  const raw = analysis.value.input_lines || analysis.value.input_spec || [];
  // 若 format 中没有换行且所有行的变量集合完全相同，则视为单行输入展示，避免重复显示多行
  const formatStr = fmt.format || analysis.value.format || '';
  if (raw && raw.length > 1 && formatStr && !formatStr.includes('\\n') && !formatStr.includes('\n')) {
    const firstVars = JSON.stringify((raw[0].variables || []).map((v) => v.name).sort());
    const allSame = raw.every((item) => {
      const names = (item.variables || []).map((v) => v.name).sort();
      return JSON.stringify(names) === firstVars;
    });
    if (allSame) {
      return [{ line: 1, variables: raw[0].variables || [] }];
    }
  }
  if (raw && raw.length > 0) return raw;
  return vars.length ? [{ line: 1, variables: vars }] : [];
});

const displayConstraints = computed(() => {
  if (!analysis.value) return [];
  const direct = analysis.value.constraints || [];
  if (Array.isArray(direct) && direct.length > 0) {
    return direct.map((c) => (typeof c === 'string' ? c : JSON.stringify(c)));
  }
  const expr =
    analysis.value.expressionConstraints ||
    analysis.value.inputFormat?.expressionConstraints ||
    [];
  if (!Array.isArray(expr)) return [];
  return expr.map((c) => {
    if (typeof c === 'string') return c;
    if (c && typeof c === 'object') return c.description || c.expression || JSON.stringify(c);
    return String(c);
  });
});

const formattedJson = computed(() => {
  if (!analysis.value) return '';
  const rule = analysis.value.rule || {
    problemId: analysis.value.problemId || analysis.value.problem_id,
    solutionLanguage: analysis.value.solutionLanguage ?? solutionLanguage.value ?? '',
    inputFormat: analysis.value.inputFormat || {
      type: 'structured',
      variables: analysis.value.variables || [],
      format: analysis.value.format || '',
    },
    testCaseRules: analysis.value.testCaseRules || {
      totalCount: 10,
      strategies: [{ strategy: 'random', count: 10 }],
    },
  };
  if (
    analysis.value.expressionConstraints &&
    analysis.value.expressionConstraints.length > 0
  ) {
    rule.inputFormat = rule.inputFormat || {};
    rule.inputFormat.expressionConstraints = analysis.value.expressionConstraints;
  }
  return JSON.stringify(rule, null, 2);
});

function onSubjectChange() {
  // 切换学科后，若当前选中的章节不属于新学科，则清空章节
  if (!selectedChapterId.value) return;
  const cur = allChapters.value.find((c) => c.id === selectedChapterId.value);
  if (!cur || Number(cur.subject_id) !== Number(selectedSubjectId.value)) {
    selectedChapterId.value = null;
  }
}

async function analyzeProblem() {
  if (!problemText.value.trim()) {
    ElMessage.warning('请输入问题描述');
    return;
  }
  try {
    loadingAnalyze.value = true;
    analysis.value = null;
    const resp = await http.post('/api/analyze', {
      problem_text: problemText.value,
      solution_language: solutionLanguage.value,
      subject_id: selectedSubjectId.value || null,
      chapter_id: selectedChapterId.value || null,
    });
    if (resp.data && resp.data.success) {
      analysis.value = resp.data.data;
      // 记住本次选择，下次进入默认回填
      try {
        if (selectedSubjectId.value) {
          localStorage.setItem(LS_LAST_SUBJECT, String(selectedSubjectId.value));
        } else {
          localStorage.removeItem(LS_LAST_SUBJECT);
        }
        if (selectedChapterId.value) {
          localStorage.setItem(LS_LAST_CHAPTER, String(selectedChapterId.value));
        } else {
          localStorage.removeItem(LS_LAST_CHAPTER);
        }
      } catch (_) { /* noop */ }
      if (analysis.value?.preview) {
        ElMessage.success('解析成功（预览模式，未保存到题库）');
      } else if (!selectedSubjectId.value) {
        ElMessage.success('解析成功，已保存为草稿；请在详情页补选学科后再发布');
      } else {
        ElMessage.success('解析成功，已保存为草稿');
      }
    } else {
      ElMessage.error(resp.data?.message || '分析失败');
    }
  } catch (err) {
    console.error(err);
    const msg = err?.response?.data?.message || '网络错误或后端异常';
    ElMessage.error(msg);
  } finally {
    loadingAnalyze.value = false;
  }
}

function goToDetail() {
  if (!analysis.value || !analysis.value.problem_id) {
    ElMessage.warning('当前解析为预览模式，未保存为题库题目');
    return;
  }
  router.push({ name: 'problemDetail', params: { id: analysis.value.problem_id } });
}

function goToDrafts() {
  router.push({ path: '/problems/drafts' });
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

async function loadClassifyOptions() {
  loadingClassify.value = true;
  try {
    const tasks = [
      listSubjects({ active_only: true }).catch(() => ({ data: { success: false } })),
      listChapters({ active_only: true }).catch(() => ({ data: { success: false } })),
    ];
    const role = currentUser.value?.role;
    if (role && role !== 'teacher') {
      tasks.push(
        listMyLeadSubjects().catch(() => ({ data: { success: false } }))
      );
    }
    const [subjectsResp, chaptersResp, leadsResp] = await Promise.all(tasks);
    if (subjectsResp?.data?.success) {
      allSubjects.value = subjectsResp.data.data || [];
    }
    if (chaptersResp?.data?.success) {
      allChapters.value = chaptersResp.data.data || [];
    }
    if (leadsResp?.data?.success) {
      myLeadSubjectIds.value = (leadsResp.data.data?.subject_ids || []).map(Number);
    }

    preselectClassification();
  } finally {
    loadingClassify.value = false;
  }
}

function preselectClassification() {
  const role = currentUser.value?.role;

  // 1) 优先尝试从 localStorage 恢复上次选择
  let preferredSubject = null;
  let preferredChapter = null;
  try {
    const sRaw = localStorage.getItem(LS_LAST_SUBJECT);
    const cRaw = localStorage.getItem(LS_LAST_CHAPTER);
    preferredSubject = sRaw ? Number(sRaw) : null;
    preferredChapter = cRaw ? Number(cRaw) : null;
  } catch (_) { /* noop */ }

  const candidateIds = new Set(subjectOptions.value.map((s) => Number(s.id)));

  // 上次选择仍然合法 → 直接回填
  if (preferredSubject && candidateIds.has(preferredSubject)) {
    selectedSubjectId.value = preferredSubject;
    if (preferredChapter) {
      const chap = allChapters.value.find((c) => Number(c.id) === preferredChapter);
      if (chap && Number(chap.subject_id) === preferredSubject) {
        selectedChapterId.value = preferredChapter;
      }
    }
    return;
  }

  // 2) 无历史偏好时的角色推断
  if (role === 'course_lead' && subjectOptions.value.length > 0) {
    // 仅负责一个学科 → 自动选中；多个 → 选第一个作为缺省（老师可切）
    selectedSubjectId.value = Number(subjectOptions.value[0].id);
  }
  // admin / teacher：不主动预选，避免把题目误归到错误学科
}

onMounted(async () => {
  loadUser();
  try {
    localStorage.removeItem('parse_template_rule_template');
  } catch (e) {
    /* noop */
  }
  await loadClassifyOptions();
});
</script>

<style lang="scss" scoped>
/* 分节标题（左对齐） */
.rule-section-title {
  text-align: left;
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin: 0 0 10px;
}
.rule-section-title--spaced {
  margin-top: 12px;
}

.rule-json-doc-tip {
  font-size: 12px;
  color: #606266;
  margin-top: 12px;
  margin-bottom: 6px;
}
.rule-json-doc-tip a {
  color: var(--el-color-primary);
}
.rule-json-doc-tip code {
  background: #f5f7fa;
  padding: 0 4px;
  border-radius: 2px;
}

.parse-desc-md {
  margin-top: 4px;
  padding: 8px 12px;
  background: #fafafa;
  border-radius: 6px;
  border: 1px solid #ebeef5;
}

.card {
  border-radius: 4px;
  border: 1px solid #e6ebf5;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
}

.card-header {
  font-weight: 600;
  font-size: 15px;
  color: #303133;
}

.muted {
  color: #6b7280;
  font-size: 13px;
}

.classify-hint {
  margin-left: 10px;
  display: inline-block;
}

.summary p {
  margin: 2px 0;
}

.draft-actions {
  margin-top: 12px;
  padding: 10px 12px;
  background: #f0f9ff;
  border-radius: 6px;
  border: 1px solid #bae6fd;
}
.draft-hint {
  margin: 0 0 10px 0;
  font-size: 13px;
  color: #0369a1;
}
.draft-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.var-tag {
  margin-right: 4px;
  margin-bottom: 4px;
}

.constraint-tag {
  margin-right: 6px;
  margin-bottom: 6px;
}

.constraint-list {
  margin: 8px 0 0;
  padding-left: 1.25rem;
  list-style: disc;
}
.constraint-list__item {
  margin: 0.35rem 0;
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.45;
  color: #606266;
}

.actions {
  margin-top: 12px;
  text-align: right;
}

.section-title {
  margin: 14px 0 8px;
  font-size: 14px;
  color: #303133;
}

.parse-steps-collapse {
  margin-bottom: 12px;
}

.step-title {
  font-weight: 500;
}

.step-desc {
  font-size: 12px;
  color: #606266;
  margin: 0 0 8px;
}

.step-data {
  font-size: 13px;
}

.step-label {
  font-weight: 500;
  margin-bottom: 4px;
  color: #303133;
}

.step-pre {
  background: #f5f7fa;
  padding: 8px;
  border-radius: 4px;
  font-size: 12px;
  white-space: pre-wrap;
  margin: 0 0 8px;
  max-height: 120px;
  overflow: auto;
}

.step-list {
  margin: 0;
  padding-left: 18px;
}

.step-list li {
  margin: 2px 0;
}

.tokens-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.token-tag {
  margin: 0;
}
</style>
