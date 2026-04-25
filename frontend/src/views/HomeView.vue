<template>
  <div class="app-container home-workspace">
    <!-- 未分屏时的工作台仪表盘：统计条（题目 / 草稿 / 已发布 / 校验） -->
    <div v-if="!splitWorkspace" class="workspace-dashboard-strip">
      <div
        v-for="stat in workspaceStats"
        :key="stat.key"
        class="workspace-stat-tile"
        :class="'workspace-stat-tile--' + stat.type"
        :tabindex="stat.to ? 0 : -1"
        :role="stat.to ? 'button' : undefined"
        @click="stat.to && router.push(stat.to)"
        @keydown.enter.prevent="stat.to && router.push(stat.to)"
      >
        <div class="workspace-stat-tile__icon" aria-hidden="true">{{ stat.icon }}</div>
        <div class="workspace-stat-tile__body">
          <div class="workspace-stat-tile__label">{{ stat.title }}</div>
          <div class="workspace-stat-tile__value">
            <template v-if="workspaceStatsLoading">
              <el-skeleton-item variant="text" style="width:40px;height:20px" />
            </template>
            <template v-else>{{ stat.value }}</template>
            <span v-if="stat.suffix && !workspaceStatsLoading" class="workspace-stat-tile__suffix">
              {{ stat.suffix }}
            </span>
          </div>
        </div>
      </div>
    </div>

    <el-row
      :gutter="20"
      class="workspace-main-row"
      :class="{ 'workspace-main-row--split': splitWorkspace }"
    >
      <!-- 左侧：题目输入与解析 -->
      <el-col
        :xs="24"
        :md="splitWorkspace ? 12 : 16"
        class="workspace-input-col"
        :class="{ 'workspace-input-col--intro': !splitWorkspace }"
      >
        <div class="neon-card neon-card--workspace ui-card-lift">
          <div class="neon-card__border" aria-hidden="true" />
          <div class="neon-card__surface neon-card__surface--workspace">
            <el-card shadow="never" class="card workspace-input-card workspace-el-card">
              <template #header>
                <div class="card-header card-header--split">
                  <span>题目输入与解析</span>
                  <span class="card-header-hint">支持 Markdown / LaTeX</span>
                </div>
              </template>
              <div class="workspace-input-body">
                <el-form label-position="top" class="workspace-form workspace-form--stretch">
                  <!-- 题目描述输入框 - 最小高度 -->
                  <el-form-item class="workspace-form-item--grow workspace-form-item--no-label">
                    <el-input
                      v-model="problemText"
                      type="textarea"
                      :rows="splitWorkspace ? 12 : 1"
                      :autosize="splitWorkspace ? false : { minRows: 1, maxRows: 4 }"
                      placeholder="粘贴题目全文（可从 OJ 复制，含 #### 标题、$$ 公式等）"
                      class="workspace-textarea"
                    />
                  </el-form-item>

                  <div class="workspace-meta-grid">
                    <el-form-item label="参考解答语言（可选）" class="workspace-meta-item">
                      <el-select
                        v-model="solutionLanguage"
                        placeholder="未指定，由后续测试数据生成环节填写"
                        class="workspace-meta-select"
                        clearable
                      >
                        <el-option label="未指定" value="" />
                        <el-option label="C" value="c" />
                        <el-option label="C++" value="cpp" />
                        <el-option label="Java" value="java" />
                        <el-option label="Python" value="python" />
                      </el-select>
                    </el-form-item>

                    <el-form-item label="学科（建议选择，发布前必填）" class="workspace-meta-item">
                      <el-select
                        v-model="selectedSubjectId"
                        placeholder="选择学科（可稍后在详情页补选）"
                        class="workspace-meta-select"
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
                      <span
                        v-if="subjectOptions.length === 0 && !loadingClassify"
                        class="workspace-classify-hint"
                      >
                        当前没有可选学科，可先解析存为草稿，后续由管理员配置学科后再归类。
                      </span>
                    </el-form-item>

                    <el-form-item label="章节 / 知识点（可选）" class="workspace-meta-item">
                      <el-select
                        v-model="selectedChapterId"
                        :placeholder="selectedSubjectId ? '选择章节 / 知识点' : '请先选择学科'"
                        class="workspace-meta-select"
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
                  </div>

                  <!-- 分析按钮 -->
                  <el-form-item class="workspace-form-actions">
                    <el-button
                      plain
                      @click="router.push({ name: 'problemParse' })"
                      size="large"
                    >
                      批量解析
                    </el-button>
                    <el-button
                      type="primary"
                      class="ui-analyze-btn"
                      :loading="loadingAnalyze"
                      :icon="Search"
                      @click="analyzeProblem"
                      size="large"
                    >
                      分析问题
                    </el-button>
                  </el-form-item>
                </el-form>
              </div>
            </el-card>
          </div>
        </div>
      </el-col>

      <!-- 未分屏时的副栏：最近草稿 + 快捷入口（引导用户继续创作） -->
      <el-col
        v-if="!splitWorkspace"
        :xs="24"
        :md="8"
        class="workspace-aside-col"
      >
        <div class="neon-card neon-card--workspace ui-card-lift">
          <div class="neon-card__border" aria-hidden="true" />
          <div class="neon-card__surface neon-card__surface--workspace">
            <el-card shadow="never" class="card workspace-aside-card workspace-el-card">
              <template #header>
                <div class="card-header card-header--split">
                  <span>最近草稿</span>
                  <el-link
                    type="primary"
                    :underline="false"
                    class="card-header-hint"
                    @click="router.push('/problems/drafts')"
                  >
                    查看全部
                  </el-link>
                </div>
              </template>
              <div class="workspace-aside-body">
                <el-skeleton v-if="recentDraftsLoading" :rows="4" animated />
                <el-empty
                  v-else-if="recentDrafts.length === 0"
                  :image-size="72"
                  description="暂无草稿，解析并保存后会出现在这里"
                />
                <ul v-else class="workspace-draft-list">
                  <li
                    v-for="draft in recentDrafts"
                    :key="draft.id"
                    class="workspace-draft-item"
                    tabindex="0"
                    role="button"
                    @click="openDraft(draft)"
                    @keydown.enter.prevent="openDraft(draft)"
                  >
                    <div class="workspace-draft-item__title">
                      {{ draftPreview(draft) }}
                    </div>
                    <div class="workspace-draft-item__meta">
                      <span>#{{ draft.id }}</span>
                      <span>{{ formatDraftTime(draft.updated_at || draft.created_at) }}</span>
                    </div>
                  </li>
                </ul>

                <el-divider class="workspace-aside-divider" />

                <div class="workspace-aside-shortcuts">
                  <el-button
                    link
                    type="primary"
                    :icon="Document"
                    @click="router.push('/problems/drafts')"
                  >
                    我的草稿
                  </el-button>
                  <el-button
                    link
                    type="primary"
                    :icon="Tickets"
                    @click="router.push('/dashboard/board')"
                  >
                    数据看板
                  </el-button>
                </div>
              </div>
            </el-card>
          </div>
        </div>
      </el-col>

      <!-- 右侧：解析结果（首次分析前隐藏；分析后出现并带动画） -->
      <el-col
        :xs="24"
        :md="12"
        v-if="splitWorkspace && (loadingByProblemId || loadingAnalyze)"
        class="workspace-result-col result-col workspace-result-col--animated"
      >
        <div class="neon-card neon-card--workspace ui-card-lift">
          <div class="neon-card__border" aria-hidden="true" />
          <div class="neon-card__surface neon-card__surface--workspace">
            <el-card shadow="never" class="card workspace-result-card workspace-el-card">
              <template #header><div class="card-header"><span>解析结果与规则</span></div></template>
              <el-skeleton :rows="6" animated />
            </el-card>
          </div>
        </div>
      </el-col>
      <el-col
        :xs="24"
        :md="12"
        v-else-if="splitWorkspace && analysis"
        class="workspace-result-col result-col workspace-result-col--animated"
      >
        <div class="neon-card neon-card--workspace ui-card-lift">
          <div class="neon-card__border" aria-hidden="true" />
          <div class="neon-card__surface neon-card__surface--workspace">
            <el-card shadow="never" class="card workspace-result-card workspace-el-card">
          <template #header>
            <div class="result-card-header">
              <div class="result-card-header__row">
                <div class="result-card-header__title">
                  <span class="card-header">解析结果与规则</span>
                  <el-tag v-if="analysis.problem_id" size="small" type="info" effect="plain">
                    ID {{ analysis.problem_id }}
                  </el-tag>
                </div>
                <div class="result-card-header__toolbar">
                  <span v-if="analysis.confidence != null" class="analysis-confidence">
                    <span class="meta-label">置信度</span>
                    <el-tag :type="confidenceTagType(analysis.confidence)" size="small">
                      {{ (analysis.confidence * 100).toFixed(1) }}%
                    </el-tag>
                  </span>
                  <span v-else class="muted meta-label">置信度 —</span>
                  <el-popover
                    v-if="analysis.parse_timings_ms"
                    placement="bottom-end"
                    :width="340"
                    trigger="click"
                  >
                    <template #reference>
                      <el-button type="info" link size="small" class="parse-timing-btn">
                        解析耗时
                        {{
                          analysis.parse_timings_ms.total_ms != null
                            ? Number(analysis.parse_timings_ms.total_ms).toFixed(0) + ' ms'
                            : ''
                        }}
                      </el-button>
                    </template>
                    <div class="parse-timings-popover">
                      <p class="parse-timings-hint">来自接口 <code>data.parse_timings_ms</code>，单位毫秒。</p>
                      <ul class="parse-timings-list">
                        <li
                          v-for="row in parseTimingsRows(analysis.parse_timings_ms)"
                          :key="row.key"
                        >
                          <span class="parse-timings-k">{{ row.label }}</span>
                          <span class="parse-timings-v">{{ row.ms }}</span>
                        </li>
                      </ul>
                    </div>
                  </el-popover>
                  <template v-if="showDraftToolbar">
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
                  </template>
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
              <div v-if="displayConstraints.length === 0" class="muted workspace-muted-block">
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
          </div>
        </div>
      </el-col>
      <el-col
        :xs="24"
        :md="12"
        v-else-if="splitWorkspace"
        class="workspace-result-col result-col workspace-result-col--animated"
      >
        <div class="neon-card neon-card--workspace ui-card-lift">
          <div class="neon-card__border" aria-hidden="true" />
          <div class="neon-card__surface neon-card__surface--workspace">
            <el-card shadow="never" class="card workspace-result-card workspace-result-card--empty workspace-el-card">
              <template #header>
                <div class="card-header"><span>解析结果与规则</span></div>
              </template>
              <el-empty
                description="在左侧粘贴题目并点击「分析问题」后，输入格式与规则将显示在此栏"
                :image-size="72"
              />
            </el-card>
          </div>
        </div>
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
import {
  listSubjects,
  listChapters,
  listMyLeadSubjects,
} from '@/api/problem-meta';

const LS_LAST_SUBJECT = 'parse_last_subject_id';
const LS_LAST_CHAPTER = 'parse_last_chapter_id';

const route = useRoute();
const router = useRouter();
const currentUser = ref(null);

// 题目与解析
const problemText = ref('');
const solutionLanguage = ref('');
const loadingAnalyze = ref(false);
const analysis = ref(null);

// 学科 / 章节（方案 C：解析时建议归类、发布前强制归类）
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

// 工作台仪表盘（intro 状态下展示的统计条 + 最近草稿）
const workspaceStatsLoading = ref(false);
const workspaceStatsRaw = ref({
  total_problems: 0,
  pending_validations: 0,
  top_tags: [],
  validations_by_status: [],
});
const recentDraftsLoading = ref(false);
const recentDrafts = ref([]);

const loadingByProblemId = ref(false);
const loadingExport = ref(false);
const loadingSaveDraft = ref(false);
const loadingPublish = ref(false);

/** 首次进入仅居中输入卡片；点击「分析问题」或加载题目后展开为左右分栏 */
const splitWorkspace = computed(
  () => loadingAnalyze.value || !!analysis.value || loadingByProblemId.value,
);

const unifiedInputLines = computed(() => {
  if (!analysis.value) return [];
  const fmt = analysis.value.inputFormat || {};
  const vars = analysis.value.variables || fmt.variables || [];
  const raw = analysis.value.input_lines || analysis.value.input_spec || [];
  const formatTextRaw = (fmt.format || analysis.value.format || '').trim();
  const formatText = formatTextRaw.replace(/\\n/g, '\n');
  const varMap = new Map((vars || []).map((v) => [v.name, v]));

  // 优先按 format 解析分行（例如 "{n}\\n{y}"），避免受后端兼容字段 input_lines 影响。
  if (formatText) {
    const formatLines = formatText.split('\n').map((line) => line.trim()).filter(Boolean);
    const parsedFromFormat = formatLines
      .map((line, idx) => {
        const names = Array.from(line.matchAll(/\{([a-zA-Z_]\w*)(?::[^}]*)?\}/g)).map((m) => m[1]);
        const lineVars = names.map((name) => varMap.get(name)).filter(Boolean);
        return { line: idx + 1, variables: lineVars };
      })
      .filter((item) => item.variables.length > 0);
    if (parsedFromFormat.length > 0) return parsedFromFormat;
  }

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

// 兼容历史模板：新架构已无 student 角色，所有登录用户均为非"学生"
const isStudent = computed(() => false);

/** 已落库草稿：在卡片标题栏展示操作，避免占用正文与规则区域 */
const showDraftToolbar = computed(
  () => !!(analysis.value && !analysis.value.preview && analysis.value.problem_id)
);

function confidenceTagType(confidence) {
  if (confidence >= 0.7) return 'success';
  if (confidence >= 0.4) return 'warning';
  return 'danger';
}

const TIMING_LABELS = {
  jieba_meta_ms: 'jieba 元数据',
  heuristic_spec_ms: '启发式槽位',
  syntax_branch_ms: '句法并行分支',
  merge_input_spec_ms: '合并 input_spec',
  constraints_ms: '约束/表达式',
  m3e_ms: 'M3E 模板匹配',
  preprocess_steps_ms: '展示用预处理',
  llm_strategy_ms: 'LLM 解析路由',
  total_ms: '合计',
};

function parseTimingsRows(t) {
  if (!t || typeof t !== 'object') return [];
  const entries = Object.entries(t).filter(([k]) => k !== 'total_ms');
  entries.sort((a, b) => (Number(b[1]) || 0) - (Number(a[1]) || 0));
  const rows = entries.map(([key, ms]) => ({
    key,
    label: TIMING_LABELS[key] || key,
    ms: ms != null && typeof ms === 'number' ? `${ms.toFixed(2)} ms` : String(ms),
  }));
  if (t.total_ms != null) {
    rows.unshift({
      key: 'total_ms',
      label: TIMING_LABELS.total_ms,
      ms: `${Number(t.total_ms).toFixed(2)} ms`,
    });
  }
  return rows;
}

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

function onSubjectChange() {
  if (!selectedChapterId.value) return;
  const cur = allChapters.value.find((c) => c.id === selectedChapterId.value);
  if (!cur || Number(cur.subject_id) !== Number(selectedSubjectId.value)) {
    selectedChapterId.value = null;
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
      tasks.push(listMyLeadSubjects().catch(() => ({ data: { success: false } })));
    }
    const [subjectsResp, chaptersResp, leadsResp] = await Promise.all(tasks);
    if (subjectsResp?.data?.success) allSubjects.value = subjectsResp.data.data || [];
    if (chaptersResp?.data?.success) allChapters.value = chaptersResp.data.data || [];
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
  let preferredSubject = null;
  let preferredChapter = null;
  try {
    const sRaw = localStorage.getItem(LS_LAST_SUBJECT);
    const cRaw = localStorage.getItem(LS_LAST_CHAPTER);
    preferredSubject = sRaw ? Number(sRaw) : null;
    preferredChapter = cRaw ? Number(cRaw) : null;
  } catch (_) { /* noop */ }

  const candidateIds = new Set(subjectOptions.value.map((s) => Number(s.id)));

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

  if (role === 'course_lead' && subjectOptions.value.length > 0) {
    selectedSubjectId.value = Number(subjectOptions.value[0].id);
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
      solution_language: solutionLanguage.value,
      subject_id: selectedSubjectId.value || null,
      chapter_id: selectedChapterId.value || null,
    });
    if (resp.data && resp.data.success) {
      analysis.value = resp.data.data;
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
        ElMessage.success('解析成功（预览模式，未保存）');
      } else if (!selectedSubjectId.value) {
        ElMessage.success('解析成功，已保存为草稿；请在详情页补选学科后再发布');
      } else {
        ElMessage.success('解析成功，已保存为草稿');
      }
      // 解析成功后异步刷新侧栏的最近草稿与统计，方便用户立即看到新草稿
      loadRecentDrafts();
      loadWorkspaceStats();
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


const workspaceStats = computed(() => {
  const d = workspaceStatsRaw.value || {};
  const byStatus = d.validations_by_status || [];
  const totalValidations = byStatus.reduce(
    (sum, item) => sum + (item.cnt ?? item.count ?? 0),
    0,
  );
  return [
    {
      key: 'problems',
      title: '题目总数',
      value: d.total_problems ?? 0,
      type: 'primary',
      icon: '题',
      to: '/problems',
    },
    {
      key: 'drafts',
      title: '我的草稿',
      value: recentDraftsLoading.value ? 0 : recentDrafts.value.length,
      type: 'info',
      icon: '稿',
      to: '/problems/drafts',
    },
    {
      key: 'pending',
      title: '待校验题目',
      value: d.pending_validations ?? 0,
      type: 'warning',
      icon: '待',
      to: '/validation',
    },
    {
      key: 'validations',
      title: '累计校验',
      value: totalValidations,
      type: 'success',
      icon: '验',
      to: '/dashboard/board',
    },
  ];
});

function draftPreview(draft) {
  const raw = (draft && draft.description) || draft?.title || '';
  const text = String(raw).replace(/\s+/g, ' ').trim();
  if (!text) return '(未填写描述)';
  return text.length > 48 ? text.slice(0, 48) + '…' : text;
}

function formatDraftTime(value) {
  if (!value) return '';
  const t = new Date(String(value).replace(' ', 'T'));
  if (Number.isNaN(t.getTime())) return String(value);
  const diff = Date.now() - t.getTime();
  const min = Math.floor(diff / 60000);
  if (min < 1) return '刚刚';
  if (min < 60) return `${min} 分钟前`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr} 小时前`;
  const day = Math.floor(hr / 24);
  if (day < 30) return `${day} 天前`;
  return t.toLocaleDateString();
}

function openDraft(draft) {
  if (!draft || !draft.id) return;
  router.push({ name: 'problemDetail', params: { id: draft.id } });
}

async function loadWorkspaceStats() {
  try {
    workspaceStatsLoading.value = true;
    const resp = await http.get('/api/dashboard/statistics');
    if (resp.data?.success) {
      workspaceStatsRaw.value = resp.data.data || workspaceStatsRaw.value;
    }
  } catch (err) {
    console.warn('[home] dashboard stats load failed', err);
  } finally {
    workspaceStatsLoading.value = false;
  }
}

async function loadRecentDrafts() {
  try {
    recentDraftsLoading.value = true;
    const resp = await http.get('/api/my-drafts');
    const list = resp.data?.success ? resp.data.data || [] : [];
    const sorted = [...list].sort((a, b) => {
      const ta = new Date(String(a.updated_at || a.created_at || '').replace(' ', 'T')).getTime();
      const tb = new Date(String(b.updated_at || b.created_at || '').replace(' ', 'T')).getTime();
      return (tb || 0) - (ta || 0);
    });
    recentDrafts.value = sorted.slice(0, 5);
  } catch (err) {
    console.warn('[home] recent drafts load failed', err);
    recentDrafts.value = [];
  } finally {
    recentDraftsLoading.value = false;
  }
}

onMounted(async () => {
  loadUser();
  loadWorkspaceStats();
  loadRecentDrafts();
  await loadClassifyOptions();
});
</script>

<style lang="scss" scoped>
.home-workspace {
  max-width: 1400px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  /* 根背景配合统计看板的马卡龙色系：蓝 + 薄荷 + 淡紫 */
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* 与登录页一致的浅色描边 + 磨砂玻璃外壳（工作台双卡片） */
.home-workspace .neon-card--workspace {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  min-height: 0;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 34px rgba(48, 65, 86, 0.1));
  transition: transform 0.24s ease, filter 0.24s ease;
}

.ui-card-lift:hover {
  transform: translateY(-2px);
  filter: drop-shadow(0 18px 34px rgba(48, 65, 86, 0.14));
}

.home-workspace .neon-card__border {
  overflow: hidden;
  pointer-events: none;
  position: absolute;
  z-index: 0;
  inset: 0;
  border-radius: inherit;
  background-image: linear-gradient(145deg, hsl(210, 46%, 91%), hsl(210, 35%, 99%) 55%, hsl(210, 35%, 88%));
}

.home-workspace .neon-card__surface--workspace {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
  margin: 1px;
  min-height: 0;
  padding: 0;
  border-radius: calc(1rem - 1px);
  background-color: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  background-image:
    radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
    radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%),
    radial-gradient(at 50% 120%, hsla(210, 100%, 50%, 0.06) 0%, transparent 42%);
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 0.95) inset,
    0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
    0 10px 28px rgba(48, 65, 86, 0.07);
}

.home-workspace .workspace-el-card {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  border: none !important;
  background: transparent !important;
  --el-card-border-color: transparent;
  box-shadow: none !important;
}

.home-workspace .workspace-el-card :deep(.el-card__header) {
  border-bottom: 1px solid rgba(48, 65, 86, 0.1);
  background: transparent;
  padding: 12px 14px;
}

.home-workspace .workspace-el-card :deep(.el-card__body) {
  background: transparent;
  padding: 12px 14px 14px;
}

/* 工作台高度：与视窗对齐，左右两列同高 */
.workspace-main-row {
  align-items: stretch;
  min-height: min(720px, calc(100vh - 88px));
}

/* 未展开：输入卡 + 最近草稿并排，两列顶端对齐、等高 */
.workspace-main-row:not(.workspace-main-row--split) {
  align-items: stretch;
  min-height: min(420px, calc(100vh - 120px));
  padding-top: min(4vh, 24px);
}

.workspace-main-row--split {
  align-items: stretch;
}

.workspace-input-col--intro {
  display: flex;
  justify-content: stretch;
  width: 100%;
  transition: max-width 0.42s ease, margin 0.42s ease;
}

.workspace-input-col--intro > .neon-card--workspace {
  width: 100%;
}

.workspace-main-row--split .workspace-input-col--intro {
  max-width: none;
  margin-left: 0;
  margin-right: 0;
}


.workspace-result-col--animated {
  animation: workspace-result-enter 0.48s cubic-bezier(0.22, 1, 0.36, 1) both;
}

@keyframes workspace-result-enter {
  from {
    opacity: 0;
    transform: translateX(20px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

.workspace-input-col,
.workspace-result-col {
  display: flex;
  flex-direction: column;
}

.workspace-input-col > .neon-card--workspace,
.workspace-result-col > .neon-card--workspace {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-height: min(640px, calc(100vh - 88px));
}

/* 未进入分屏：输入卡 & 草稿卡统一高度，始终等高 */
.workspace-main-row:not(.workspace-main-row--split)
  .workspace-input-col--intro
  > .neon-card--workspace,
.workspace-main-row:not(.workspace-main-row--split)
  .workspace-aside-col
  > .neon-card--workspace {
  height: 100%;
  min-height: min(360px, calc(100vh - 140px));
}

.workspace-main-row:not(.workspace-main-row--split) .workspace-textarea {
  min-height: 0;

  :deep(textarea) {
    min-height: 96px;
  }
}

.workspace-input-card,
.workspace-aside-card,
.workspace-result-card:not(.workspace-result-card--empty) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.workspace-input-card :deep(.el-card__body),
.workspace-aside-card :deep(.el-card__body),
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

.workspace-form-item--no-label {
  :deep(.el-form-item__label) {
    display: none;
  }
}

.workspace-textarea {
  flex: 1;
  min-height: 200px;

  :deep(.el-textarea__inner) {
    border-radius: 12px;
    border-color: #dbe4ef;
    background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
    box-shadow: inset 0 1px 2px rgba(31, 35, 40, 0.04);
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }
  :deep(.el-textarea__inner:hover) {
    border-color: #c9d8ea;
  }
  :deep(.el-textarea__inner:focus) {
    border-color: #93c5fd;
    box-shadow: 0 0 0 3px rgba(64, 158, 255, 0.14);
  }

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

/* 右侧：仅展示解析结果与规则 */
.workspace-result-layout {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  gap: 0;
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

/* ===== 未分屏工作台：顶部统计条 ===== */
.workspace-dashboard-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 2px 0 14px;
}

/* 统计 tile 采用与 neon-card 同款磨砂玻璃皮肤，整站卡片统一视觉 */
.workspace-stat-tile {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid transparent;
  border-radius: 14px;
  background-color: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  background-image:
    radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
    radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%),
    radial-gradient(at 50% 120%, hsla(210, 100%, 50%, 0.06) 0%, transparent 42%);
  box-shadow:
    0 0 0 1px hsl(210, 40%, 92%) inset,
    0 1px 0 rgba(255, 255, 255, 0.95) inset,
    0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
    0 8px 22px rgba(48, 65, 86, 0.07);
  transition: transform 0.22s ease, box-shadow 0.22s ease;
  cursor: pointer;
  min-width: 0;
  outline: none;
}

.workspace-stat-tile:hover,
.workspace-stat-tile:focus-visible {
  transform: translateY(-2px);
  box-shadow:
    0 0 0 1px hsl(210, 70%, 88%) inset,
    0 1px 0 rgba(255, 255, 255, 0.95) inset,
    0 -1px 0 hsla(210, 100%, 50%, 0.12) inset,
    0 14px 28px rgba(48, 65, 86, 0.1);
}

.workspace-stat-tile__icon {
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 600;
  color: #fff;
  letter-spacing: -0.5px;
  /* 默认：蓝 → 薄荷 的柔渐变，呼应图表柱状图 */
  background: linear-gradient(135deg, #78aaf2 0%, #7bcbc0 100%);
  box-shadow: 0 4px 10px rgba(120, 170, 242, 0.28);
}

.workspace-stat-tile--info .workspace-stat-tile__icon {
  background: linear-gradient(135deg, #a8a4e6 0%, #c3dcf8 100%);
  box-shadow: 0 4px 10px rgba(168, 164, 230, 0.28);
}
.workspace-stat-tile--success .workspace-stat-tile__icon {
  background: linear-gradient(135deg, #7bcbc0 0%, #8dd8ae 100%);
  box-shadow: 0 4px 10px rgba(123, 203, 192, 0.28);
}
.workspace-stat-tile--warning .workspace-stat-tile__icon {
  background: linear-gradient(135deg, #f5b894 0%, #f0a8c5 100%);
  box-shadow: 0 4px 10px rgba(245, 184, 148, 0.32);
}

.workspace-stat-tile__body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.workspace-stat-tile__label {
  font-size: 12px;
  color: #7a869a;
  line-height: 1.2;
  letter-spacing: 0.2px;
}

.workspace-stat-tile__value {
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  line-height: 1.15;
  display: flex;
  align-items: baseline;
  gap: 4px;
  letter-spacing: -0.3px;
}

.workspace-stat-tile__suffix {
  font-size: 12px;
  color: #97a3b7;
  font-weight: 400;
}

/* ===== 未分屏工作台：右侧最近草稿卡 ===== */
.workspace-aside-col {
  display: flex;
  flex-direction: column;
}

.workspace-aside-col > .neon-card--workspace {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.workspace-aside-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

/* 草稿列表占据主体，剩余空间让给底部快捷入口；列表本身可滚动避免撑高 */
.workspace-aside-body .workspace-draft-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 2px;
}

.workspace-aside-divider {
  margin-top: auto;
}

.workspace-draft-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.workspace-draft-item {
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(195, 220, 248, 0.5);
  background: rgba(244, 249, 255, 0.7);
  cursor: pointer;
  outline: none;
  transition: background-color 0.2s ease, border-color 0.2s ease,
    transform 0.2s ease, box-shadow 0.2s ease;
}

.workspace-draft-item:hover,
.workspace-draft-item:focus-visible {
  background: linear-gradient(135deg, rgba(120, 170, 242, 0.08) 0%, rgba(168, 164, 230, 0.08) 100%);
  border-color: rgba(120, 170, 242, 0.4);
  transform: translateX(2px);
  box-shadow: 0 4px 12px rgba(120, 170, 242, 0.12);
}

.workspace-draft-item__title {
  font-size: 13px;
  color: #344054;
  line-height: 1.5;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  word-break: break-word;
}

.workspace-draft-item__meta {
  margin-top: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
  color: var(--el-text-color-secondary, #909399);
  gap: 8px;
}

.workspace-aside-shortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
}

/* 响应式：中等屏以下让统计条变成 2 列，最近草稿换行到输入卡下方 */
@media (max-width: 991px) {
  .workspace-dashboard-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .workspace-aside-col {
    margin-top: 12px;
  }
  .workspace-main-row:not(.workspace-main-row--split)
    .workspace-input-col--intro
    > .neon-card--workspace,
  .workspace-main-row:not(.workspace-main-row--split)
    .workspace-aside-col
    > .neon-card--workspace {
    height: auto;
    min-height: auto;
  }
}
@media (max-width: 480px) {
  .workspace-dashboard-strip {
    grid-template-columns: 1fr;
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
  :deep(.el-form-item__content) {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    justify-content: flex-end;
  }
}

.workspace-meta-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(220px, 1fr));
  gap: 10px 12px;
  align-items: start;
  margin-bottom: 4px;
}

.workspace-meta-item {
  margin-bottom: 0;
}

.workspace-meta-select {
  width: 100%;
}

.workspace-classify-hint {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
  display: block;
  line-height: 1.35;
}

@media (max-width: 1320px) {
  .workspace-meta-grid {
    grid-template-columns: repeat(2, minmax(220px, 1fr));
  }
}

@media (max-width: 900px) {
  .workspace-meta-grid {
    grid-template-columns: 1fr;
  }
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

/* 工作台页面输入区域样式优化 */
.workspace-input-card {
  height: 100%;
  display: flex;
  flex-direction: column;
}

/* 分屏状态下，强制左侧 textarea 撑满输入卡剩余空间（不受 autosize 控制） */
.workspace-main-row--split .workspace-textarea,
.workspace-main-row--split .workspace-textarea :deep(.el-textarea) {
  flex: 1 1 auto !important;
  height: 100% !important;
  display: flex !important;
  flex-direction: column !important;
  min-height: 0 !important;
}

.workspace-main-row--split .workspace-textarea :deep(.el-textarea__inner) {
  flex: 1 1 auto !important;
  height: 100% !important;
  min-height: 0 !important;
  max-height: none !important;
  resize: none;
}

/* 解析结果时间线：逐项入场 */
.workspace-timeline :deep(.el-timeline-item) {
  animation: ui-fade-in-up 0.42s ease backwards;
}
@for $i from 1 through 14 {
  .workspace-timeline :deep(.el-timeline-item:nth-child(#{$i})) {
    animation-delay: #{($i - 1) * 0.055}s;
  }
}

.parse-timing-btn {
  margin-left: 6px;
  font-weight: 500;
}
.parse-timings-popover {
  font-size: 12px;
  color: #606266;
}
.parse-timings-hint {
  margin: 0 0 8px;
  line-height: 1.4;
  code {
    font-size: 11px;
    background: #f5f7fa;
    padding: 0 4px;
    border-radius: 2px;
  }
}
.parse-timings-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 280px;
  overflow-y: auto;
}
.parse-timings-list li {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 4px 0;
  border-bottom: 1px solid #ebeef5;
}
.parse-timings-k {
  flex: 1;
  min-width: 0;
}
.parse-timings-v {
  font-variant-numeric: tabular-nums;
  color: #303133;
  font-weight: 500;
}
</style>

