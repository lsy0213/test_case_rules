<template>
  <div class="app-container detail-page">
    <!-- 加载中 -->
    <div v-if="loading" class="neon-card detail-skeleton-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <el-skeleton :rows="8" animated />
      </div>
    </div>

    <!-- 不存在 -->
    <div v-else-if="!detail" class="neon-card detail-empty-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <el-empty description="未找到该题目的规则信息" />
        <div style="text-align: center; margin-top: 8px">
          <el-button plain :icon="ArrowLeft" @click="goBack">返回列表</el-button>
        </div>
      </div>
    </div>

    <template v-else>
      <!-- ============ Hero 头部卡 ============ -->
      <div class="neon-card detail-hero">
        <div class="neon-card__border" aria-hidden="true" />
        <div class="neon-card__surface detail-hero__surface">
          <!-- 面包屑 + 返回 -->
          <div class="detail-hero__topbar">
            <div class="detail-hero__breadcrumb">
              <el-icon class="detail-hero__crumb-icon"><Document /></el-icon>
              <span>题目详情</span>
              <el-icon class="detail-hero__sep"><ArrowRight /></el-icon>
              <span class="detail-hero__id">#{{ problemId }}</span>
            </div>
            <el-button plain :icon="ArrowLeft" size="small" @click="goBack">
              返回列表
            </el-button>
          </div>

          <!-- 标题行 -->
          <div class="detail-hero__titlebar">
            <!-- 显示态 -->
            <template v-if="!titleEditMode">
              <h1
                class="detail-hero__title"
                :class="{ 'is-editable': !isStudent }"
                :title="isStudent ? '' : '双击可修改标题'"
                @dblclick="enterTitleEdit"
              >
                {{ detail.title || `题目 #${problemId}` }}
              </h1>
              <el-tooltip
                v-if="!isStudent"
                content="修改标题"
                placement="top"
                :show-after="200"
              >
                <el-button
                  class="detail-hero__title-edit-btn"
                  size="small"
                  text
                  :icon="EditPen"
                  @click="enterTitleEdit"
                />
              </el-tooltip>
              <span
                v-if="detail.status"
                class="detail-hero__status-chip"
                :class="`detail-hero__status-chip--${detail.status}`"
              >
                <span class="detail-hero__status-dot" />
                {{ detail.status === 'published' ? '已发布' : '草稿' }}
              </span>
            </template>

            <!-- 编辑态 -->
            <template v-else>
              <el-input
                ref="titleInputRef"
                v-model="titleDraft"
                class="detail-hero__title-input"
                placeholder="请输入题目标题"
                maxlength="200"
                show-word-limit
                :disabled="titleSaving"
                @keyup.enter="saveTitle"
                @keyup.esc="cancelTitleEdit"
              />
              <el-button
                type="primary"
                size="small"
                :icon="Check"
                :loading="titleSaving"
                @click="saveTitle"
              >
                保存
              </el-button>
              <el-button
                size="small"
                :icon="Close"
                :disabled="titleSaving"
                @click="cancelTitleEdit"
              >
                取消
              </el-button>
            </template>
          </div>

          <!-- Meta 信息横条 -->
          <div class="detail-hero__meta">
            <div class="detail-meta-chip">
              <span class="detail-meta-chip__label">
                <el-icon><Connection /></el-icon>
                语言
              </span>
              <span class="detail-meta-chip__value">
                {{ detail.solutionLanguage || '—' }}
              </span>
            </div>
            <div class="detail-meta-chip">
              <span class="detail-meta-chip__label">
                <el-icon><Files /></el-icon>
                学科 / 章节
              </span>
              <template v-if="!classifyEditMode">
                <el-tag
                  v-if="detail.subject"
                  size="small"
                  effect="light"
                  type="warning"
                  class="detail-meta-chip__tag"
                >
                  {{ detail.subject.name }}
                </el-tag>
                <span v-else class="detail-meta-chip__value detail-meta-chip__value--muted">
                  未关联学科
                </span>
                <el-tag
                  v-if="detail.chapter || detail.category"
                  size="small"
                  effect="light"
                  class="detail-meta-chip__tag"
                >
                  {{ (detail.chapter || detail.category).name }}
                </el-tag>
                <el-button
                  v-if="canEditClassify"
                  type="primary"
                  link
                  size="small"
                  :icon="EditPen"
                  class="detail-meta-chip__edit"
                  @click="startClassifyEdit"
                >
                  修改
                </el-button>
              </template>
              <template v-else>
                <el-select
                  v-model="editingSubjectId"
                  placeholder="选择学科"
                  size="small"
                  class="detail-meta-chip__select"
                  clearable
                  @change="onClassifySubjectChange"
                >
                  <el-option
                    v-for="s in allSubjects"
                    :key="s.id"
                    :label="s.name + (s.code ? `（${s.code}）` : '')"
                    :value="s.id"
                  />
                </el-select>
                <el-select
                  v-model="editingChapterId"
                  placeholder="选择章节 / 知识点"
                  size="small"
                  class="detail-meta-chip__select"
                  clearable
                  filterable
                >
                  <el-option
                    v-for="c in chaptersForClassify"
                    :key="c.id"
                    :label="c.path || c.name"
                    :value="c.id"
                  />
                </el-select>
                <el-button
                  type="primary"
                  size="small"
                  :loading="savingClassify"
                  @click="saveClassify"
                >
                  保存
                </el-button>
                <el-button size="small" @click="cancelClassifyEdit">取消</el-button>
              </template>
            </div>
            <div class="detail-meta-chip detail-meta-chip--tags">
              <span class="detail-meta-chip__label">
                <el-icon><CollectionTag /></el-icon>
                标签
              </span>
              <template v-if="!tagEditMode">
                <span
                  v-if="!detail.tags || detail.tags.length === 0"
                  class="detail-meta-chip__value detail-meta-chip__value--muted"
                >
                  无
                </span>
                <el-tag
                  v-else
                  v-for="t in detail.tags"
                  :key="t.id"
                  size="small"
                  effect="light"
                  class="detail-meta-chip__tag"
                >
                  {{ t.name }}
                </el-tag>
                <el-button
                  v-if="!isStudent"
                  type="primary"
                  link
                  size="small"
                  :icon="EditPen"
                  class="detail-meta-chip__edit"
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
                  class="detail-meta-chip__select"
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
                <el-button
                  type="primary"
                  size="small"
                  :loading="savingTags"
                  @click="saveTags"
                >
                  保存
                </el-button>
                <el-button size="small" @click="cancelTagEdit">取消</el-button>
              </template>
            </div>
          </div>

          <!-- 题目描述 -->
          <div class="detail-hero__desc-section">
            <div class="detail-hero__section-label">
              <el-icon><Memo /></el-icon>
              <span>题目描述</span>
            </div>
            <div v-if="detail.description" class="detail-hero__desc">
              <MarkdownContent :source="detail.description" />
            </div>
            <div v-else class="detail-hero__desc-empty">
              暂无题目描述
            </div>
          </div>

          <!-- 工具栏：校验 & 发布 -->
          <div class="detail-toolbar">
            <div v-if="!isStudent" class="detail-toolbar__group">
              <span class="detail-toolbar__label">
                <el-icon><CircleCheck /></el-icon>
                校验
              </span>
              <el-button
                type="primary"
                size="small"
                :loading="validating"
                :icon="CircleCheck"
                @click="runValidation"
              >
                规则校验
              </el-button>
              <el-button
                type="warning"
                size="small"
                :loading="conflictValidating"
                :icon="Warning"
                @click="runConflictValidation"
              >
                冲突检测
              </el-button>
              <el-button
                type="success"
                size="small"
                :loading="consistencyValidating"
                :icon="Link"
                @click="runConsistencyValidation"
              >
                一致性校验
              </el-button>
              <el-button
                type="success"
                size="small"
                plain
                :loading="similarityValidating"
                :icon="Collection"
                @click="runSimilarityValidation"
              >
                相似度校验
              </el-button>
              <el-button
                type="primary"
                size="small"
                plain
                :loading="llmValidating"
                :icon="MagicStick"
                @click="runLlmValidation"
              >
                大模型辅助校验
              </el-button>
            </div>
            <div v-else class="detail-toolbar__group">
              <span class="detail-toolbar__label">
                <el-icon><CircleCheck /></el-icon>
                校验
              </span>
              <el-button
                type="primary"
                size="small"
                :loading="llmValidating"
                :icon="MagicStick"
                @click="runLlmValidation"
              >
                大模型辅助校验
              </el-button>
            </div>
            <div
              v-if="!isStudent && (detail.status === 'draft' || detail.status === 'published')"
              class="detail-toolbar__group detail-toolbar__group--publish"
            >
              <span class="detail-toolbar__label">
                <el-icon><Promotion /></el-icon>
                发布
              </span>
              <el-button
                v-if="detail.status === 'draft'"
                type="success"
                size="small"
                :loading="publishing"
                :icon="Promotion"
                @click="publishProblem"
              >
                发布
              </el-button>
              <el-button
                v-if="detail.status === 'published'"
                type="warning"
                size="small"
                :loading="publishing"
                :icon="Finished"
                @click="unpublishProblem"
              >
                撤销发布为草稿
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- ============ Tabs 内容卡 ============ -->
      <div class="neon-card detail-content">
        <div class="neon-card__border" aria-hidden="true" />
        <div class="neon-card__surface detail-content__surface">
          <el-tabs v-model="activeTab" class="detail-tabs">
            <!-- ====== 规则概览 ====== -->
            <el-tab-pane name="overview">
              <template #label>
                <span class="detail-tab-label">
                  <el-icon><Tickets /></el-icon>
                  规则概览
                </span>
              </template>

              <div class="detail-section">
                <h4 class="detail-section__title">
                  <span class="detail-section__bar" />
                  输入格式
                </h4>
                <div v-if="!inputVariables.length" class="detail-section__empty">
                  暂无输入变量信息
                </div>
                <el-table
                  v-else
                  :data="inputVariables"
                  size="small"
                  class="detail-table"
                >
                  <el-table-column prop="name" label="变量名" width="160" />
                  <el-table-column prop="type" label="类型" width="140">
                    <template #default="{ row }">
                      <el-tag size="small" effect="plain" type="info">
                        {{ row.type }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column prop="description" label="说明" />
                </el-table>
              </div>

              <div class="detail-section">
                <h4 class="detail-section__title">
                  <span class="detail-section__bar" />
                  约束条件
                </h4>
                <div
                  v-if="!expressionConstraints.length"
                  class="detail-section__empty"
                >
                  未配置表达式约束
                </div>
                <div v-else class="detail-constraint-list">
                  <el-tag
                    v-for="(c, idx) in expressionConstraints"
                    :key="idx"
                    size="small"
                    effect="plain"
                    type="info"
                    class="detail-constraint-tag"
                  >
                    <el-icon><Link /></el-icon>
                    {{ c.expression || c }}
                  </el-tag>
                </div>
              </div>

              <div class="detail-section">
                <h4 class="detail-section__title">
                  <span class="detail-section__bar" />
                  测试用例规则
                </h4>
                <div v-if="!testCaseRules" class="detail-section__empty">
                  尚未配置测试用例规则
                </div>
                <template v-else>
                  <div class="detail-stat-strip">
                    <span class="detail-stat-strip__label">总用例数</span>
                    <span class="detail-stat-strip__value">
                      {{ testCaseRules.totalCount ?? '未指定' }}
                    </span>
                  </div>
                  <el-table
                    v-if="(testCaseRules.strategies || []).length"
                    :data="testCaseRules.strategies"
                    size="small"
                    class="detail-table"
                    style="margin-top: 10px"
                  >
                    <el-table-column prop="strategy" label="策略" width="180" />
                    <el-table-column prop="count" label="数量" width="120">
                      <template #default="{ row }">
                        <span class="detail-mono">{{ row.count }}</span>
                      </template>
                    </el-table-column>
                    <el-table-column prop="description" label="说明" />
                  </el-table>
                </template>
              </div>
            </el-tab-pane>

            <!-- ====== 规则 JSON ====== -->
            <el-tab-pane name="json">
              <template #label>
                <span class="detail-tab-label">
                  <el-icon><DocumentCopy /></el-icon>
                  规则 JSON
                </span>
              </template>

              <div class="detail-json-tip">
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

              <div class="detail-json-toolbar">
                <div class="detail-json-toolbar__left">
                  <el-button
                    type="primary"
                    size="small"
                    :icon="MagicStick"
                    @click="formatJson"
                  >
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
                    plain
                    :icon="Collection"
                    @click="saveAsTemplate"
                  >
                    保存为模板
                  </el-button>
                </div>
                <div
                  v-if="!isStudent"
                  class="detail-json-toolbar__right"
                >
                  <span
                    v-if="recommendedTemplates.length"
                    class="detail-recommend-label"
                  >
                    <el-icon><Star /></el-icon>
                    推荐模板
                  </span>
                  <el-tooltip
                    v-for="tpl in recommendedTemplates"
                    :key="tpl.id"
                    placement="top"
                    :show-after="200"
                  >
                    <template #content>
                      <div class="detail-recommend-tip">
                        <div class="detail-recommend-tip__name">{{ tpl.name }}</div>
                        <div v-if="tpl.creator_name" class="detail-recommend-tip__meta">
                          创建者：{{ tpl.creator_name }}
                        </div>
                        <div v-if="tpl.use_count != null" class="detail-recommend-tip__meta">
                          使用次数：{{ tpl.use_count }}
                        </div>
                        <div class="detail-recommend-tip__hint">点击应用到当前题目</div>
                      </div>
                    </template>
                    <el-tag
                      size="small"
                      effect="plain"
                      class="detail-recommend-tag"
                      @click="applyTemplate(tpl)"
                    >
                      {{ tpl.name }}
                      <span v-if="tpl.creator_name" class="detail-recommend-tag__by">
                        · {{ tpl.creator_name }}
                      </span>
                    </el-tag>
                  </el-tooltip>
                  <el-button
                    size="small"
                    plain
                    :icon="Collection"
                    class="detail-recommend-more"
                    @click="templatePickerOpen = true"
                  >
                    {{ recommendedTemplates.length ? '更多模板…' : '从模板库选择…' }}
                  </el-button>
                </div>
              </div>

              <div class="detail-json-editor">
                <el-input
                  v-model="ruleJson"
                  type="textarea"
                  :rows="20"
                  spellcheck="false"
                  placeholder='{"problemId":"","solutionLanguage":"","inputFormat":{"type":"structured","variables":[],"format":""},"testCaseRules":{"totalCount":6,"strategies":[]}}'
                />
              </div>
            </el-tab-pane>

            <!-- ====== 版本历史 ====== -->
            <el-tab-pane name="versions">
              <template #label>
                <span class="detail-tab-label">
                  <el-icon><Clock /></el-icon>
                  版本历史
                </span>
              </template>

              <div class="detail-sub-toolbar">
                <el-button
                  type="primary"
                  size="small"
                  plain
                  :loading="loadingVersions"
                  :icon="RefreshRight"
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
                class="detail-table"
              >
                <el-table-column prop="id" label="ID" width="80" align="center">
                  <template #default="{ row }">
                    <span class="detail-mono">#{{ row.id }}</span>
                  </template>
                </el-table-column>
                <el-table-column
                  prop="version_number"
                  label="版本号"
                  width="100"
                  align="center"
                >
                  <template #default="{ row }">
                    <span class="detail-mono">v{{ row.version_number }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="version_name" label="版本名" width="140" />
                <el-table-column prop="change_type" label="变更类型" width="110" />
                <el-table-column
                  prop="validation_status"
                  label="校验状态"
                  width="110"
                  align="center"
                >
                  <template #default="{ row }">
                    <el-tag
                      :type="
                        row.validation_status === 'passed'
                          ? 'success'
                          : row.validation_status === 'failed'
                            ? 'danger'
                            : 'info'
                      "
                      size="small"
                      effect="light"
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
                  min-width="220"
                  show-overflow-tooltip
                />
                <el-table-column prop="created_at" label="创建时间" width="180">
                  <template #default="{ row }">
                    <span class="detail-muted">{{ row.created_at }}</span>
                  </template>
                </el-table-column>
                <el-table-column
                  v-if="!isStudent"
                  label="操作"
                  min-width="320"
                  fixed="right"
                  align="center"
                >
                  <template #default="{ row }">
                    <div class="detail-version-actions">
                      <el-button
                        type="primary"
                        size="small"
                        link
                        @click="applyVersion(row)"
                      >
                        载入编辑区
                      </el-button>
                      <el-button
                        type="info"
                        size="small"
                        link
                        @click="compareWithCurrent(row)"
                      >
                        对比当前
                      </el-button>
                      <el-button
                        type="warning"
                        size="small"
                        link
                        @click="rollbackVersionRow(row)"
                      >
                        回滚此版本
                      </el-button>
                    </div>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>

            <!-- ====== 校验结果 ====== -->
            <el-tab-pane name="validation">
              <template #label>
                <span class="detail-tab-label">
                  <el-icon><CircleCheck /></el-icon>
                  校验结果
                </span>
              </template>

              <div class="detail-sub-toolbar">
                <el-button
                  type="primary"
                  size="small"
                  plain
                  :loading="loadingValidations"
                  :icon="RefreshRight"
                  @click="loadValidations"
                >
                  刷新校验记录
                </el-button>
                <el-button
                  size="small"
                  plain
                  :loading="loadingSimilarities"
                  :icon="Collection"
                  @click="loadSimilarities"
                >
                  刷新相似题目
                </el-button>
              </div>

              <div class="detail-section">
                <h4 class="detail-section__title">
                  <span class="detail-section__bar" />
                  相似题目
                </h4>
                <el-skeleton v-if="loadingSimilarities" :rows="2" animated />
                <el-empty
                  v-else-if="similarities.length === 0"
                  description="暂无相似题目记录，请先点击上方「相似度校验」"
                />
                <el-table
                  v-else
                  :data="similarities"
                  size="small"
                  class="detail-table"
                >
                  <el-table-column
                    prop="other_problem_id"
                    label="题目 ID"
                    width="100"
                    align="center"
                  >
                    <template #default="{ row }">
                      <span class="detail-mono">#{{ row.other_problem_id }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="other_title"
                    label="题目名称"
                    min-width="200"
                    show-overflow-tooltip
                  />
                  <el-table-column
                    prop="similarity_type"
                    label="类型"
                    width="100"
                    align="center"
                  >
                    <template #default="{ row }">
                      {{ row.similarity_type === 'structure' ? '结构' : row.similarity_type }}
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="similarity_score"
                    label="相似度"
                    width="110"
                    align="center"
                  >
                    <template #default="{ row }">
                      <el-tag
                        :type="
                          row.similarity_score >= 0.8
                            ? 'warning'
                            : row.similarity_score >= 0.5
                              ? 'info'
                              : 'success'
                        "
                        size="small"
                        effect="light"
                      >
                        {{ (Number(row.similarity_score) * 100).toFixed(0) }}%
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column prop="computed_at" label="计算时间" width="170">
                    <template #default="{ row }">
                      <span class="detail-muted">{{ row.computed_at }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="110" fixed="right" align="center">
                    <template #default="{ row }">
                      <el-button
                        type="primary"
                        size="small"
                        link
                        @click="goProblem(row.other_problem_id)"
                      >
                        查看题目
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </div>

              <div class="detail-section">
                <h4 class="detail-section__title">
                  <span class="detail-section__bar" />
                  校验记录
                </h4>
                <el-skeleton v-if="loadingValidations" :rows="4" animated />
                <el-empty
                  v-else-if="validations.length === 0"
                  description="暂无校验记录，请先在上方触发「规则校验」或「冲突检测」"
                />
                <el-table
                  v-else
                  :data="validations"
                  size="small"
                  class="detail-table"
                >
                  <el-table-column prop="id" label="ID" width="80" align="center">
                    <template #default="{ row }">
                      <span class="detail-mono">#{{ row.id }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="validation_type"
                    label="类型"
                    width="130"
                  >
                    <template #default="{ row }">
                      {{ validationTypeMap[row.validation_type] || row.validation_type }}
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="status"
                    label="状态"
                    width="100"
                    align="center"
                  >
                    <template #default="{ row }">
                      <el-tag
                        :type="
                          row.status === 'passed'
                            ? 'success'
                            : row.status === 'failed'
                              ? 'danger'
                              : 'warning'
                        "
                        size="small"
                        effect="light"
                      >
                        {{ validationStatusMap[row.status] || row.status }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="score"
                    label="得分"
                    width="90"
                    align="center"
                  >
                    <template #default="{ row }">
                      <span class="detail-mono">{{ row.score ?? '—' }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="result_summary"
                    label="摘要"
                    min-width="240"
                    show-overflow-tooltip
                  />
                  <el-table-column
                    prop="validated_at"
                    label="时间"
                    width="180"
                  >
                    <template #default="{ row }">
                      <span class="detail-muted">{{ row.validated_at }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column
                    label="操作"
                    width="100"
                    fixed="right"
                    align="center"
                  >
                    <template #default="{ row }">
                      <el-button
                        type="primary"
                        size="small"
                        link
                        @click="goValidationReport(row.id)"
                      >
                        报告
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
      </div>
    </template>

    <el-dialog
      v-model="compareDialogVisible"
      title="版本对比"
      width="80%"
      class="detail-compare-dialog"
      @opened="onCompareDialogOpened"
      @closed="onCompareDialogClosed"
    >
      <div v-if="compareDiffStatusText" class="detail-compare__status">
        {{ compareDiffStatusText }}
      </div>
      <div class="detail-compare">
        <div class="detail-compare__pane">
          <h4 class="detail-compare__title">
            <el-icon><Clock /></el-icon>
            历史版本（ID: {{ compareTargetVersion?.id || '-' }}）
          </h4>
        </div>
        <div class="detail-compare__pane">
          <h4 class="detail-compare__title">
            <el-icon><EditPen /></el-icon>
            当前规则（题目 ID: #{{ problemId || '-' }}）
          </h4>
        </div>
      </div>
      <div ref="compareDiffHostRef" class="detail-compare__editor" />
    </el-dialog>

    <TemplatePickerDialog
      v-model="templatePickerOpen"
      @select="handlePickTemplate"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import {
  CircleCheck,
  Warning,
  Promotion,
  Finished,
  ArrowLeft,
  ArrowRight,
  MagicStick,
  Collection,
  Document,
  DocumentCopy,
  Memo,
  Tickets,
  Clock,
  EditPen,
  Connection,
  Files,
  CollectionTag,
  Link,
  RefreshRight,
  Star,
  InfoFilled,
  Check,
  Close,
} from '@element-plus/icons-vue';
import http from '@/api/http';
import * as monaco from 'monaco-editor';
import {
  listTags, createTag, updateProblemTags, updateProblemBasic,
  listSubjects, listChapters, listMyLeadSubjects, updateProblemClassification,
} from '@/api/problem-meta';
import { createTemplate, recommendTemplatesByProblem, applyTemplateRecord } from '@/api/template';
import { rollbackVersion as apiRollbackVersion } from '@/api/version';
import MarkdownContent from '@/components/MarkdownContent.vue';
import TemplatePickerDialog from '@/components/template/TemplatePickerDialog.vue';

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
const similarityValidating = ref(false);
const consistencyValidating = ref(false);
const llmValidating = ref(false);
const similarities = ref([]);
const loadingSimilarities = ref(false);
const recommendedTemplates = ref([]);
const templatePickerOpen = ref(false);

const compareDialogVisible = ref(false);
const compareTargetVersion = ref(null);
const compareCurrentJson = ref('');
const compareOldJson = ref('');
const compareDiffStatusText = ref('');
const compareDiffHostRef = ref(null);
let compareDiffEditor = null;
let compareOriginalModel = null;
let compareModifiedModel = null;

const tagEditMode = ref(false);
const allTags = ref([]);
const loadingAllTags = ref(false);
const editingTagIds = ref([]);
const savingTags = ref(false);

// 学科 / 章节 编辑
const classifyEditMode = ref(false);
const allSubjects = ref([]);
const allChapters = ref([]);
const editingSubjectId = ref(null);
const editingChapterId = ref(null);
const savingClassify = ref(false);
const myLeadSubjectIds = ref([]);

const chaptersForClassify = computed(() => {
  if (!editingSubjectId.value) return allChapters.value;
  const sid = Number(editingSubjectId.value);
  return allChapters.value.filter((c) => Number(c.subject_id) === sid);
});

const canEditClassify = computed(() => {
  if (!currentUser.value) return false;
  const role = currentUser.value.role;
  if (role === 'admin') return true;
  // 题目作者 → 可改
  const ownerId = detail.value?.created_by_user_id ?? detail.value?.user_id ?? null;
  if (ownerId != null && Number(ownerId) === Number(currentUser.value.id)) return true;
  // course_lead 且当前学科在自己授权范围内
  const sid = detail.value?.subject?.id;
  if (role === 'course_lead' && sid != null) {
    return myLeadSubjectIds.value.includes(Number(sid));
  }
  return false;
});

// 标题编辑
const titleEditMode = ref(false);
const titleDraft = ref('');
const titleSaving = ref(false);
const titleInputRef = ref(null);

const validationTypeMap = {
  completeness: '完整性',
  conflict: '冲突',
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

// 新架构已删除 student 角色，所有登录用户均可享有原"老师"权限
const isStudent = computed(() => false);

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
        chapter: data.chapter || data.category || null,
        subject: data.subject || null,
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

function applyCompareDiffThemeColors() {
  // 先切到内置 vs，再叠加 diff 色；避免自定义主题在 Worker 未就绪时看起来像「整块黑字」
  monaco.editor.setTheme('vs');
  monaco.editor.defineTheme('tcr-compare-diff', {
    base: 'vs',
    inherit: true,
    rules: [],
    colors: {
      'diffEditor.insertedTextBackground': '#2b8a3e55',
      'diffEditor.removedTextBackground': '#c92a2a55',
      'diffEditor.insertedLineBackground': '#b2f2bb66',
      'diffEditor.removedLineBackground': '#ffc9c966',
      'diffEditorGutter.insertedLineBackground': '#2f9e4433',
      'diffEditorGutter.removedLineBackground': '#e0313133',
      'diffEditor.border': '#c5dbf8',
      'diffEditor.diagonalFill': '#adb5bd44',
      'diffEditor.insertedTextBorder': '#00000000',
      'diffEditor.removedTextBorder': '#00000000',
    },
  });
  monaco.editor.setTheme('tcr-compare-diff');
}

function disposeCompareMonacoDiff() {
  compareDiffStatusText.value = '';
  if (compareDiffEditor) {
    compareDiffEditor.dispose();
    compareDiffEditor = null;
  }
  if (compareOriginalModel) {
    compareOriginalModel.dispose();
    compareOriginalModel = null;
  }
  if (compareModifiedModel) {
    compareModifiedModel.dispose();
    compareModifiedModel = null;
  }
  if (compareDiffHostRef.value) {
    compareDiffHostRef.value.innerHTML = '';
  }
}

async function mountCompareMonacoDiff() {
  await nextTick();
  await new Promise((resolve) => {
    requestAnimationFrame(() => resolve());
  });
  if (!compareDialogVisible.value || !compareDiffHostRef.value) return;

  applyCompareDiffThemeColors();
  disposeCompareMonacoDiff();

  compareOriginalModel = monaco.editor.createModel(compareOldJson.value || '', 'json');
  compareModifiedModel = monaco.editor.createModel(compareCurrentJson.value || '', 'json');
  compareDiffEditor = monaco.editor.createDiffEditor(compareDiffHostRef.value, {
    automaticLayout: true,
    readOnly: true,
    renderSideBySide: true,
    originalEditable: false,
    diffWordWrap: 'on',
    minimap: { enabled: false },
    scrollBeyondLastLine: false,
    renderOverviewRuler: true,
    scrollbar: {
      alwaysConsumeMouseWheel: true,
    },
    ignoreTrimWhitespace: false,
    useInlineViewWhenSpaceIsLimited: false,
    renderIndicators: true,
    enableSplitViewResizing: true,
  });
  compareDiffEditor.setModel({
    original: compareOriginalModel,
    modified: compareModifiedModel,
  });

  const updateDiffStatus = () => {
    const lineChanges = compareDiffEditor?.getLineChanges?.();
    if (lineChanges == null) {
      compareDiffStatusText.value = '';
      return;
    }
    compareDiffStatusText.value =
      lineChanges.length === 0 ? '当前版本与历史版本内容一致（无差异）。' : '';
  };
  compareDiffEditor.onDidUpdateDiff(updateDiffStatus);
  updateDiffStatus();
  requestAnimationFrame(() => {
    compareDiffEditor?.layout?.();
  });
}

async function onCompareDialogOpened() {
  await mountCompareMonacoDiff();
  requestAnimationFrame(() => {
    compareDiffEditor?.layout?.();
  });
}

function onCompareDialogClosed() {
  disposeCompareMonacoDiff();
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

/* ---------- 学科 / 章节 编辑 ---------- */
async function startClassifyEdit() {
  classifyEditMode.value = true;
  editingSubjectId.value = detail.value?.subject?.id ?? null;
  editingChapterId.value = (detail.value?.chapter || detail.value?.category)?.id ?? null;
  try {
    if (allSubjects.value.length === 0) {
      const r = await listSubjects();
      if (r.data?.success) allSubjects.value = r.data.data || [];
    }
    if (allChapters.value.length === 0) {
      const r = await listChapters();
      if (r.data?.success) allChapters.value = r.data.data || [];
    }
    if (myLeadSubjectIds.value.length === 0 && currentUser.value?.role !== 'teacher') {
      const r = await listMyLeadSubjects();
      if (r.data?.success) {
        myLeadSubjectIds.value = (r.data.data?.subject_ids || []).map((x) => Number(x));
      }
    }
  } catch (e) {
    console.error(e);
  }
}

function onClassifySubjectChange() {
  if (!editingChapterId.value) return;
  const cur = allChapters.value.find((c) => c.id === editingChapterId.value);
  if (!cur || (editingSubjectId.value && Number(cur.subject_id) !== Number(editingSubjectId.value))) {
    editingChapterId.value = null;
  }
}

function cancelClassifyEdit() {
  classifyEditMode.value = false;
}

async function saveClassify() {
  if (!problemId.value) return;
  try {
    savingClassify.value = true;
    const resp = await updateProblemClassification(problemId.value, {
      subject_id: editingSubjectId.value || null,
      chapter_id: editingChapterId.value || null,
    });
    if (resp.data?.success) {
      ElMessage.success('学科 / 章节已更新');
      // 同步本地展示
      const sub = allSubjects.value.find((s) => s.id === editingSubjectId.value);
      const chap = allChapters.value.find((c) => c.id === editingChapterId.value);
      if (detail.value) {
        detail.value.subject = sub ? { id: sub.id, name: sub.name } : null;
        detail.value.chapter = chap ? { id: chap.id, name: chap.name } : null;
        detail.value.category = detail.value.chapter; // 兼容老字段
      }
      classifyEditMode.value = false;
    } else {
      ElMessage.error(resp.data?.message || '保存失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '保存失败');
  } finally {
    savingClassify.value = false;
  }
}

/* ---------- 标题编辑 ---------- */
async function enterTitleEdit() {
  if (isStudent.value) return;
  titleDraft.value = detail.value?.title || '';
  titleEditMode.value = true;
  await nextTick();
  try {
    titleInputRef.value?.focus?.();
    // 选中所有文本，便于直接覆盖输入
    const inner = titleInputRef.value?.input;
    if (inner?.select) inner.select();
  } catch (_) { /* noop */ }
}

function cancelTitleEdit() {
  if (titleSaving.value) return;
  titleEditMode.value = false;
  titleDraft.value = '';
}

async function saveTitle() {
  if (titleSaving.value) return;
  const next = (titleDraft.value || '').trim();
  if (!next) {
    ElMessage.warning('标题不能为空');
    return;
  }
  if (next.length > 200) {
    ElMessage.warning('标题不能超过 200 字');
    return;
  }
  if (next === (detail.value?.title || '').trim()) {
    // 无实际变化，直接退出编辑
    titleEditMode.value = false;
    return;
  }
  try {
    titleSaving.value = true;
    const resp = await updateProblemBasic(problemId.value, { title: next });
    if (resp.data?.success) {
      if (detail.value) detail.value.title = next;
      titleEditMode.value = false;
      ElMessage.success('标题已更新');
    } else {
      ElMessage.error(resp.data?.message || '保存失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '保存失败');
  } finally {
    titleSaving.value = false;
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

  // 若当前题目已存在规则 JSON，先弹二次确认
  const hasExisting = (ruleJson.value || '').trim().length > 2;
  if (hasExisting) {
    try {
      await ElMessageBox.confirm(
        `当前题目已有规则 JSON，应用模板「${tpl.name}」会覆盖编辑器中的内容（你还需要手动点「保存」才会真正写入数据库）。是否继续？`,
        '确认覆盖当前规则',
        {
          type: 'warning',
          confirmButtonText: '继续覆盖',
          cancelButtonText: '取消',
        },
      );
    } catch {
      return;
    }
  }

  try {
    if (tpl.id) {
      try {
        await applyTemplateRecord(tpl.id);
      } catch (_) { /* 忽略统计失败 */ }
    }
    const tplJson = tpl.template_json;
    const merged =
      typeof tplJson === 'string' ? tplJson : JSON.stringify(tplJson, null, 2);
    ruleJson.value = merged;
    activeTab.value = 'json';
    ElMessage.success(`已应用模板「${tpl.name}」，请检查后点「保存」。`);
  } catch (e) {
    console.error(e);
    ElMessage.error('应用模板失败');
  }
}

function handlePickTemplate(tpl) {
  applyTemplate(tpl);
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
  // 方案 C：发布前强制要求学科归类
  if (!detail.value.subject || !detail.value.subject.id) {
    try {
      await ElMessageBox.confirm(
        '发布前需先将题目归类到学科，是否立即选择？',
        '请先归类到学科',
        {
          confirmButtonText: '去归类',
          cancelButtonText: '取消',
          type: 'warning',
        },
      );
      await startClassifyEdit();
      // 滚动到分类编辑区域，提示用户补选
      await nextTick();
      const el = document.querySelector('.detail-classify, [data-classify-panel]');
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    } catch (_) { /* 用户取消 */ }
    return;
  }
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
    const payload = err?.response?.data;
    if (payload?.code === 'SUBJECT_REQUIRED') {
      ElMessage.warning(payload.message || '请先将题目归类到学科后再发布');
      await startClassifyEdit();
    } else {
      ElMessage.error(payload?.message || '发布失败或接口错误');
    }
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

async function applyPendingTemplateIfAny() {
  let pending = null;
  try {
    const raw = sessionStorage.getItem('pending_apply_template');
    if (!raw) return;
    pending = JSON.parse(raw);
  } catch {
    sessionStorage.removeItem('pending_apply_template');
    return;
  }
  if (!pending || String(pending.problemId) !== String(problemId.value)) return;
  // 一次性消费
  sessionStorage.removeItem('pending_apply_template');

  const tplJson = pending.templateJson;
  if (!tplJson) return;

  // 构造一个类 template 对象交给 applyTemplate 处理二次确认/使用次数
  let parsedJson;
  try {
    parsedJson = typeof tplJson === 'string' ? JSON.parse(tplJson) : tplJson;
  } catch {
    parsedJson = tplJson;
  }
  await applyTemplate({
    id: pending.templateId,
    name: pending.templateName || '未知模板',
    template_json: parsedJson,
  });
}

onMounted(async () => {
  loadUser();
  await loadDetail();
  await applyPendingTemplateIfAny();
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

watch([compareOldJson, compareCurrentJson], () => {
  if (!compareDialogVisible.value || !compareOriginalModel || !compareModifiedModel) return;
  compareOriginalModel.setValue(compareOldJson.value || '');
  compareModifiedModel.setValue(compareCurrentJson.value || '');
});
</script>

<style lang="scss" scoped>
/* ================================================================
 * 题目详情页 — Neon Glass 统一风格
 * ================================================================ */
.detail-page {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 6px 28px;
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

.detail-skeleton-card .neon-card__surface,
.detail-empty-card .neon-card__surface {
  padding: 32px 28px;
}

/* ========== Hero 头部卡 ========== */
.detail-hero__surface {
  padding: 22px 26px 20px;
}

.detail-hero__topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.detail-hero__breadcrumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;

  .detail-hero__crumb-icon {
    color: #8fa1c2;
  }

  .detail-hero__sep {
    font-size: 11px;
    color: #b6c2d4;
  }

  .detail-hero__id {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    color: #3b5a80;
    background: rgba(195, 220, 248, 0.35);
    padding: 1px 8px;
    border-radius: 6px;
    font-size: 12px;
  }
}

.detail-hero__titlebar {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.detail-hero__title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
  line-height: 1.35;
  flex: 1 1 auto;
  min-width: 0;
  word-break: break-word;
  padding: 2px 6px;
  margin-left: -6px;
  border-radius: 6px;
  transition: background-color 0.15s ease, box-shadow 0.15s ease;

  &.is-editable {
    cursor: text;

    &:hover {
      background: rgba(195, 220, 248, 0.25);
      box-shadow: inset 0 0 0 1px rgba(195, 220, 248, 0.55);
    }
  }
}

.detail-hero__title-edit-btn {
  padding: 4px 8px !important;
  color: #8fa1c2;
  transition: color 0.15s ease, transform 0.15s ease;

  &:hover {
    color: var(--el-color-primary);
    transform: scale(1.08);
  }
}

.detail-hero__title-input {
  flex: 1 1 auto;
  min-width: 260px;
  max-width: 640px;

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--el-color-primary) inset !important;
    border-radius: 10px;
    padding: 6px 12px;
  }
  :deep(.el-input__inner) {
    font-size: 18px;
    font-weight: 600;
    color: #1f2937;
  }
}

.detail-hero__status-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  line-height: 1;
  border: 1px solid transparent;
  white-space: nowrap;
}

.detail-hero__status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.6);
}

.detail-hero__status-chip--published {
  color: #2f8f6b;
  background: rgba(99, 196, 156, 0.16);
  border-color: rgba(99, 196, 156, 0.4);
}

.detail-hero__status-chip--draft {
  color: #7a869a;
  background: rgba(195, 220, 248, 0.3);
  border-color: rgba(176, 196, 222, 0.5);
}

/* Meta 横条 */
.detail-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
  padding: 10px 14px;
  border-radius: 12px;
  background: linear-gradient(
    135deg,
    rgba(195, 220, 248, 0.18),
    rgba(224, 229, 248, 0.14)
  );
  border: 1px solid rgba(195, 220, 248, 0.4);
  margin-bottom: 16px;
}

.detail-meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  min-width: 0;
  flex-wrap: wrap;

  &__label {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: #7a869a;
    font-size: 12.5px;
    font-weight: 500;
    white-space: nowrap;

    .el-icon {
      font-size: 14px;
      color: #8fa1c2;
    }
  }

  &__value {
    color: #3b4e66;
    font-weight: 500;

    &--muted {
      color: #a0aec0;
      font-weight: 400;
    }
  }

  &__tag {
    margin: 0;
  }

  &__edit {
    margin-left: 4px;
  }

  &__select {
    min-width: 280px;
    margin-right: 6px;
  }
}

.detail-meta-chip--tags {
  flex: 1 1 auto;
  min-width: 260px;

  .detail-meta-chip__tag {
    margin-right: 2px;
  }
}

/* 描述区 */
.detail-hero__desc-section {
  margin-bottom: 18px;
}

.detail-hero__section-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #3b4e66;
  margin-bottom: 8px;

  .el-icon {
    color: #5d90e0;
  }
}

.detail-hero__desc {
  padding: 14px 18px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid rgba(195, 220, 248, 0.5);
  box-shadow: inset 0 1px 2px rgba(48, 65, 86, 0.03);
  line-height: 1.75;
  color: #2c3e50;
  max-height: 360px;
  overflow: auto;

  :deep(p) {
    margin: 6px 0;
  }
  :deep(pre) {
    background: #f6f8fc;
    border: 1px solid #e6ecf5;
    border-radius: 8px;
    padding: 10px 12px;
  }
  :deep(code) {
    background: #f6f8fc;
    border-radius: 4px;
    padding: 0 4px;
  }
}

.detail-hero__desc-empty {
  padding: 20px;
  text-align: center;
  color: #a0aec0;
  font-size: 13px;
  border-radius: 12px;
  background: rgba(245, 247, 250, 0.5);
  border: 1px dashed rgba(195, 220, 248, 0.6);
}

/* 工具栏（校验 / 发布 动作分组） */
.detail-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 14px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(250, 252, 255, 0.6);
  border: 1px solid rgba(230, 236, 245, 0.9);
}

.detail-toolbar__group {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 2px 4px;
  border-left: 2px solid rgba(120, 170, 242, 0.35);
  padding-left: 10px;

  &--publish {
    border-left-color: rgba(99, 196, 156, 0.5);
  }
}

.detail-toolbar__label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: #7a869a;
  font-weight: 500;
  margin-right: 4px;

  .el-icon {
    color: #8fa1c2;
    font-size: 14px;
  }
}

/* ========== Tabs 内容卡 ========== */
.detail-content__surface {
  padding: 12px 20px 22px;
}

.detail-tabs {
  :deep(.el-tabs__header) {
    margin-bottom: 16px;
  }

  :deep(.el-tabs__nav-wrap::after) {
    background: linear-gradient(
      90deg,
      transparent,
      rgba(195, 220, 248, 0.7) 20%,
      rgba(195, 220, 248, 0.7) 80%,
      transparent
    );
    height: 1px;
  }

  :deep(.el-tabs__item) {
    font-size: 14px;
    padding: 0 20px;
    height: 42px;
    transition: color 0.2s ease;

    &:hover {
      color: var(--el-color-primary);
    }
  }

  :deep(.el-tabs__item.is-active) {
    font-weight: 600;
  }

  :deep(.el-tabs__active-bar) {
    height: 3px;
    border-radius: 2px;
    background: linear-gradient(
      90deg,
      #7aaef2 0%,
      var(--el-color-primary) 50%,
      #a8a4e6 100%
    );
  }
}

.detail-tab-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;

  .el-icon {
    font-size: 15px;
  }
}

/* ========== Section（tab 内部分块） ========== */
.detail-section {
  margin-bottom: 22px;

  &:last-child {
    margin-bottom: 0;
  }

  &__title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 10px;
    font-size: 14px;
    font-weight: 600;
    color: #1f2937;
  }

  &__bar {
    display: inline-block;
    width: 3px;
    height: 14px;
    border-radius: 2px;
    background: linear-gradient(180deg, #7aaef2, #a8a4e6);
  }

  &__empty {
    padding: 14px 16px;
    font-size: 13px;
    color: #a0aec0;
    text-align: center;
    background: rgba(245, 247, 250, 0.5);
    border: 1px dashed rgba(195, 220, 248, 0.6);
    border-radius: 10px;
  }
}

/* 表格统一样式 */
.detail-table {
  margin-top: 4px;
  border-radius: 10px;
  overflow: hidden;

  :deep(.el-table__header-wrapper) {
    th {
      background: rgba(195, 220, 248, 0.14);
      font-weight: 600;
      color: #3b4e66;
    }
  }

  :deep(.el-table__row:hover td) {
    background: rgba(195, 220, 248, 0.08) !important;
  }
}

/* 统计条（总用例数） */
.detail-stat-strip {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  padding: 8px 14px;
  border-radius: 10px;
  background: rgba(195, 220, 248, 0.15);
  border: 1px solid rgba(195, 220, 248, 0.4);

  &__label {
    font-size: 12.5px;
    color: #7a869a;
  }
  &__value {
    font-size: 16px;
    font-weight: 700;
    color: #3b5a80;
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  }
}

/* 约束条件列表 */
.detail-constraint-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 8px;
}

.detail-constraint-tag {
  display: inline-flex !important;
  align-items: center;
  gap: 4px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;

  .el-icon {
    font-size: 12px;
    color: #8fa1c2;
  }
}

/* ========== JSON 编辑 Tab ========== */
.detail-json-tip {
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
  margin-bottom: 12px;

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

.detail-json-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;

  &__left,
  &__right {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }
}

.detail-recommend-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: #7a869a;
  margin-right: 4px;

  .el-icon {
    font-size: 14px;
    color: #e0a83b;
  }
}

.detail-recommend-tag {
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease;

  &:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 10px rgba(120, 170, 242, 0.25);
  }

  &__by {
    margin-left: 2px;
    opacity: 0.7;
    font-size: 11.5px;
    font-weight: 400;
  }
}

.detail-recommend-more {
  margin-left: 4px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.8);
}

.detail-recommend-tip {
  min-width: 150px;
  font-size: 12px;
  line-height: 1.6;

  &__name {
    font-weight: 600;
    font-size: 13px;
    margin-bottom: 2px;
  }

  &__meta {
    opacity: 0.85;
  }

  &__hint {
    margin-top: 4px;
    padding-top: 4px;
    border-top: 1px dashed rgba(255, 255, 255, 0.25);
    opacity: 0.75;
    font-size: 11px;
  }
}

.detail-json-editor {
  :deep(.el-textarea__inner) {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    font-size: 12.5px;
    line-height: 1.7;
    border-radius: 10px;
    border: 1px solid rgba(195, 220, 248, 0.5);
    background: #fcfdff;
    color: #2c3e50;

    &:focus {
      border-color: var(--el-color-primary);
      box-shadow: 0 0 0 2px rgba(120, 170, 242, 0.18);
    }
  }
}

/* ========== 子工具栏 ========== */
.detail-sub-toolbar {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-bottom: 12px;
}

/* 版本操作 */
.detail-version-actions {
  display: inline-flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 10px;
}

/* ========== 小工具 ========== */
.detail-mono {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  color: #3b5a80;
  font-size: 12.5px;
}

.detail-muted {
  color: #a0aec0;
  font-size: 12.5px;
}

/* ========== 对比对话框 ========== */
.detail-compare {
  display: flex;
  gap: 16px;

  &__pane {
    flex: 1;
    min-width: 0;
  }

  &__title {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin: 0 0 8px;
    font-size: 13px;
    font-weight: 600;
    color: #3b4e66;

    .el-icon {
      color: #5d90e0;
    }
  }
}

/* 与 .detail-compare 并列挂载，勿嵌套在 .detail-compare 选择器下，否则 scoped 样式无法命中 */
.detail-compare__editor {
  margin-top: 10px;
  min-height: 400px;
  height: 580px;
  border: 1px solid rgba(195, 220, 248, 0.35);
  border-radius: 10px;
  overflow: hidden;
  background: #fff;

  /*
   * Monaco 差异行依赖 CSS 变量 --vscode-diffEditor-*；主题在 onCompareDiffEditorWillMount 注册，
   * 此处再声明变量兜底（与 monaco-editor-vue3 + vite worker 方案并存）。
   */
  :deep(.monaco-diff-editor) {
    --vscode-diffEditor-insertedTextBackground: rgba(43, 138, 62, 0.35);
    --vscode-diffEditor-removedTextBackground: rgba(201, 42, 42, 0.35);
    --vscode-diffEditor-insertedLineBackground: rgba(178, 242, 187, 0.45);
    --vscode-diffEditor-removedLineBackground: rgba(255, 201, 201, 0.45);
    --vscode-diffEditorGutter-insertedLineBackground: rgba(47, 158, 68, 0.28);
    --vscode-diffEditorGutter-removedLineBackground: rgba(224, 49, 49, 0.28);
    --vscode-diffEditor-border: rgba(195, 220, 248, 0.8);
    --vscode-diffEditor-diagonalFill: rgba(173, 181, 189, 0.35);
    --vscode-diffEditor-insertedTextBorder: transparent;
    --vscode-diffEditor-removedTextBorder: transparent;
  }
}

.detail-compare__status {
  margin: 0 0 10px;
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 12px;
  color: #5f6b7a;
  background: rgba(195, 220, 248, 0.2);
  border: 1px solid rgba(195, 220, 248, 0.4);
}

:deep(.detail-compare-dialog) {
  .el-dialog__header {
    border-bottom: 1px solid rgba(195, 220, 248, 0.4);
    padding-bottom: 14px;
  }
  .el-dialog__title {
    font-weight: 600;
    color: #1f2937;
  }
}

/* ========== 响应式 ========== */
@media (max-width: 900px) {
  .detail-page {
    padding: 8px 4px 20px;
  }

  .neon-card .neon-card__surface {
    padding: 18px 16px;
  }

  .detail-hero__title {
    font-size: 19px;
  }

  .detail-hero__meta {
    flex-direction: column;
    align-items: stretch;
  }

  .detail-meta-chip {
    width: 100%;
  }

  .detail-meta-chip--tags .detail-meta-chip__select {
    width: 100%;
    min-width: 0;
  }

  .detail-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .detail-toolbar__group {
    width: 100%;
    border-left: none;
    padding-left: 0;
    border-top: 1px solid rgba(230, 236, 245, 0.9);
    padding-top: 10px;

    &:first-child {
      border-top: none;
      padding-top: 0;
    }
  }

  .detail-tabs :deep(.el-tabs__item) {
    padding: 0 12px;
    font-size: 13px;
  }

  .detail-compare {
    flex-direction: column;
  }
}

@media (max-width: 600px) {
  .detail-hero__topbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .detail-hero__breadcrumb {
    flex-wrap: wrap;
  }

  .detail-json-toolbar {
    flex-direction: column;
    align-items: stretch;

    &__left,
    &__right {
      width: 100%;
      justify-content: flex-start;
    }
  }
}
</style>

<style lang="scss">
/* 弹窗 teleport 到 body：非 scoped，保证 diff 行背景 CSS 变量命中 Monaco 根节点 */
.detail-compare-dialog .detail-compare__editor .monaco-diff-editor {
  --vscode-diffEditor-insertedTextBackground: rgba(43, 138, 62, 0.38);
  --vscode-diffEditor-removedTextBackground: rgba(201, 42, 42, 0.38);
  --vscode-diffEditor-insertedLineBackground: rgba(178, 242, 187, 0.5);
  --vscode-diffEditor-removedLineBackground: rgba(255, 201, 201, 0.5);
  --vscode-diffEditorGutter-insertedLineBackground: rgba(47, 158, 68, 0.32);
  --vscode-diffEditorGutter-removedLineBackground: rgba(224, 49, 49, 0.32);
  --vscode-diffEditor-border: rgba(195, 220, 248, 0.85);
  --vscode-diffEditor-diagonalFill: rgba(173, 181, 189, 0.4);
  --vscode-diffEditor-insertedTextBorder: transparent;
  --vscode-diffEditor-removedTextBorder: transparent;
}
</style>
