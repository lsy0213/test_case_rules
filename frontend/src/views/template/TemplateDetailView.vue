<template>
  <div class="app-container tpl-detail-page">
    <!-- ============ Hero 头部 ============ -->
    <div class="neon-card tpl-hero">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface tpl-hero__surface">
        <div class="tpl-hero__topbar">
          <div class="tpl-hero__breadcrumb">
            <el-icon class="tpl-hero__crumb-icon"><Collection /></el-icon>
            <span>规则模板库</span>
            <el-icon class="tpl-hero__sep"><ArrowRight /></el-icon>
            <span class="tpl-hero__crumb-current">模板 #{{ templateId }}</span>
          </div>
          <el-button plain :icon="ArrowLeft" size="small" @click="goBack">
            返回列表
          </el-button>
        </div>

        <el-skeleton
          v-if="loading"
          :rows="4"
          animated
          style="padding: 12px 0"
        />
        <div v-else-if="!detail" class="tpl-detail-empty">
          <el-empty description="未找到该模板，可能已被删除" />
        </div>
        <template v-else>
          <h1 class="tpl-hero__title">
            <el-icon class="tpl-hero__title-icon"><DocumentCopy /></el-icon>
            <span class="tpl-hero__title-name">{{ detail.name }}</span>
            <el-tag
              v-if="detail.category"
              class="tpl-hero__cat-tag"
              size="small"
              effect="plain"
            >
              {{ detail.category }}
            </el-tag>
          </h1>

          <div class="tpl-hero__meta">
            <span class="tpl-meta-chip tpl-meta-chip--creator">
              <el-icon><User /></el-icon>
              <span v-if="detail.creator_name">创建者 {{ detail.creator_name }}</span>
              <span v-else class="muted">未知创建者</span>
            </span>
            <span class="tpl-meta-chip">
              <el-icon><Star /></el-icon>
              使用 {{ detail.use_count ?? 0 }} 次
            </span>
            <span class="tpl-meta-chip">
              <el-icon><Calendar /></el-icon>
              {{ formatDate(detail.created_at) }}
            </span>
            <span
              class="tpl-meta-chip tpl-meta-chip--status"
              :class="{ 'is-inactive': !detail.is_active }"
              role="button"
              tabindex="0"
              :title="detail.is_active ? '当前启用中，点击停用' : '当前已停用，点击启用'"
              @click="toggleActive"
              @keyup.enter="toggleActive"
            >
              <span class="tpl-status-dot" />
              {{ detail.is_active ? '已启用' : '已停用' }}
              <el-icon class="tpl-status-switch-icon"><Switch /></el-icon>
            </span>
          </div>

          <p v-if="detail.description" class="tpl-hero__desc">
            {{ detail.description }}
          </p>
          <p v-else class="tpl-hero__desc tpl-hero__desc--muted">
            该模板暂无描述。
          </p>

          <div class="tpl-hero__actions">
            <el-button
              type="primary"
              :icon="Promotion"
              :disabled="!detail.is_active"
              @click="openApplyDialog"
            >
              应用模板…
            </el-button>
            <el-button
              :icon="EditPen"
              @click="goEdit"
            >
              编辑
            </el-button>
            <el-button
              plain
              :icon="detail.is_active ? VideoPause : VideoPlay"
              @click="toggleActive"
            >
              {{ detail.is_active ? '停用模板' : '启用模板' }}
            </el-button>
            <el-button
              type="danger"
              plain
              :icon="Delete"
              @click="confirmDelete"
            >
              删除
            </el-button>
          </div>
        </template>
      </div>
    </div>

    <!-- ============ 详情内容 ============ -->
    <template v-if="!loading && detail">
      <div class="neon-card tpl-info-card">
        <div class="neon-card__border" aria-hidden="true" />
        <div class="neon-card__surface">
          <!-- ====== 评分 ====== -->
          <div class="tpl-section">
            <h4 class="tpl-section__title">
              <span class="tpl-section__bar" />
              <el-icon><StarFilled /></el-icon>
              评分
              <el-tag size="small" type="info" effect="plain" class="tpl-hint-tag">
                当前 {{ Number(detail.rating ?? 0).toFixed(1) }} / 5
              </el-tag>
            </h4>
            <div class="tpl-rating-row">
              <el-rate
                v-model="userRating"
                :max="5"
                allow-half
                show-score
                text-color="#ff9900"
                @change="submitRating"
              />
              <span class="tpl-rating-tip">
                评分会影响同使用次数下的排序，点击星星即可提交
              </span>
            </div>
          </div>

          <!-- ====== 参数 / 使用示例 ====== -->
          <div class="tpl-section">
            <h4 class="tpl-section__title">
              <span class="tpl-section__bar" />
              <el-icon><InfoFilled /></el-icon>
              参数与使用说明
            </h4>

            <div class="tpl-grid tpl-grid--2col">
              <div class="tpl-subblock">
                <div class="tpl-subblock__label">
                  参数定义
                  <el-tag size="small" type="info" effect="plain" class="tpl-optional-inline">
                    可选
                  </el-tag>
                </div>
                <pre v-if="parametersDisplay" class="tpl-pre tpl-pre--params">{{ parametersDisplay }}</pre>
                <div v-else class="tpl-subblock__empty">— 未填写 —</div>
              </div>

              <div class="tpl-subblock">
                <div class="tpl-subblock__label">使用示例</div>
                <pre v-if="detail.usage_example" class="tpl-pre tpl-pre--usage">{{ detail.usage_example }}</pre>
                <div v-else class="tpl-subblock__empty">— 未填写 —</div>
              </div>
            </div>
          </div>

          <!-- ====== 规则 JSON ====== -->
          <div class="tpl-section">
            <h4 class="tpl-section__title">
              <span class="tpl-section__bar" />
              <el-icon><DocumentCopy /></el-icon>
              规则 JSON
              <el-tag size="small" type="success" effect="plain" class="tpl-hint-tag">
                只读
              </el-tag>
              <div class="tpl-section__actions">
                <el-button size="small" :icon="CopyDocument" @click="copyJson">
                  复制
                </el-button>
                <el-button size="small" :icon="MagicStick" @click="formatJson">
                  格式化
                </el-button>
              </div>
            </h4>

            <div class="tpl-json-tip">
              <el-icon><InfoFilled /></el-icon>
              <span>
                格式以
                <a href="/api/docs/JSON格式说明.md" target="_blank" rel="noopener">
                  《JSON 格式说明》
                </a>
                与
                <a href="/api/docs/测试数据生成补充规则-表达式约束.md" target="_blank" rel="noopener">
                  《表达式约束》
                </a>
                为准。表达式示例：
                <code>SUM(arr) &gt;= 100</code>
                <code>x + y == 50</code>
                <code>MAX(arr) - MIN(arr) &lt;= 500</code>
              </span>
            </div>

            <div class="tpl-json-wrap">
              <el-input
                v-model="ruleJsonDisplay"
                type="textarea"
                :rows="18"
                readonly
                spellcheck="false"
                class="tpl-json-input"
              />
            </div>
          </div>
        </div>
      </div>
    </template>

    <TemplateApplyDialog
      v-model="applyDialogOpen"
      :template="detail"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import {
  ArrowLeft,
  ArrowRight,
  Promotion,
  User,
  Collection,
  DocumentCopy,
  EditPen,
  Delete,
  Star,
  StarFilled,
  Calendar,
  Switch,
  VideoPause,
  VideoPlay,
  InfoFilled,
  CopyDocument,
  MagicStick,
} from '@element-plus/icons-vue';
import {
  getTemplate,
  deleteTemplate,
  updateTemplate,
  rateTemplate,
} from '@/api/template';
import TemplateApplyDialog from '@/components/template/TemplateApplyDialog.vue';

const route = useRoute();
const router = useRouter();

const templateId = computed(() => route.params.id);
const loading = ref(false);
const detail = ref(null);
const ruleJsonDisplay = ref('');
const userRating = ref(0);
const ratingSubmitting = ref(false);
const toggling = ref(false);
const applyDialogOpen = ref(false);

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

function formatDate(s) {
  if (!s) return '—';
  return String(s).replace('T', ' ').slice(0, 16);
}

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
      ElMessage.warning(resp.data?.message || '模板不存在或无权访问');
    }
  } catch (err) {
    console.error(err);
    detail.value = null;
    const st = err.response?.status;
    if (st === 401) {
      ElMessage.warning('请先登录');
    } else {
      ElMessage.error(err.response?.data?.message || '加载失败');
    }
  } finally {
    loading.value = false;
  }
}

function openApplyDialog() {
  if (!detail.value?.template_json) {
    ElMessage.warning('该模板没有规则内容');
    return;
  }
  if (!detail.value?.is_active) {
    ElMessage.warning('该模板已停用，无法应用');
    return;
  }
  applyDialogOpen.value = true;
}

async function submitRating(value) {
  if (ratingSubmitting.value || value == null) return;
  try {
    ratingSubmitting.value = true;
    const resp = await rateTemplate(templateId.value, value);
    if (resp.data?.success && resp.data.data) {
      detail.value = { ...detail.value, ...resp.data.data };
      ElMessage.success('评分已更新');
    }
  } catch (e) {
    console.error(e);
    ElMessage.error('评分提交失败');
  } finally {
    ratingSubmitting.value = false;
  }
}

async function toggleActive() {
  if (!detail.value || toggling.value) return;
  const next = !detail.value.is_active;
  try {
    toggling.value = true;
    const resp = await updateTemplate(templateId.value, { is_active: next });
    if (resp.data?.success) {
      detail.value.is_active = next;
      ElMessage.success(next ? '已启用该模板' : '已停用该模板');
    } else {
      ElMessage.error(resp.data?.message || '操作失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '操作失败');
  } finally {
    toggling.value = false;
  }
}

function goEdit() {
  router.push({ name: 'templateEdit', params: { id: templateId.value } });
}

async function confirmDelete() {
  if (!templateId.value) return;
  try {
    await ElMessageBox.confirm(
      '确认要删除该模板吗？此操作仅会将其标记为停用，数据可通过管理员恢复。',
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      },
    );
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
    ElMessage.error(err.response?.data?.message || '删除失败');
  }
}

async function copyJson() {
  try {
    await navigator.clipboard.writeText(ruleJsonDisplay.value || '');
    ElMessage.success('规则 JSON 已复制到剪贴板');
  } catch {
    ElMessage.warning('当前环境不支持剪贴板，请手动复制');
  }
}

function formatJson() {
  try {
    const obj = JSON.parse(ruleJsonDisplay.value || '{}');
    ruleJsonDisplay.value = JSON.stringify(obj, null, 2);
    ElMessage.success('已重新格式化');
  } catch (e) {
    ElMessage.warning('当前 JSON 无法解析，无法格式化');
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
/* ================================================================
 * 模板详情 — Neon Glass 统一风格
 * ================================================================ */
.tpl-detail-page {
  max-width: 1080px;
  margin: 0 auto;
  padding: 10px 6px 32px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%);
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
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 2px 0 10px;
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

  .tpl-hero__title-name {
    word-break: break-word;
  }

  .tpl-hero__cat-tag {
    margin-left: 4px;
    font-weight: 500;
  }
}

.tpl-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 10px;
  margin-bottom: 10px;
}

.tpl-meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 999px;
  background: rgba(236, 243, 253, 0.7);
  border: 1px solid rgba(195, 220, 248, 0.55);
  color: #3b5a80;
  font-size: 12.5px;
  line-height: 1.5;

  .el-icon {
    font-size: 13px;
    color: #7b8fae;
  }

  .muted {
    color: #a0aec0;
  }

  &--creator {
    background: rgba(234, 241, 254, 0.75);
  }

  &--status {
    cursor: pointer;
    user-select: none;
    border-color: rgba(123, 203, 192, 0.55);
    background: rgba(224, 246, 236, 0.7);
    color: #1f6b5a;
    transition: transform 0.15s ease, box-shadow 0.15s ease;

    .tpl-status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #2ab890;
      box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2);
    }

    .tpl-status-switch-icon {
      font-size: 12px;
      opacity: 0.6;
      margin-left: 2px;
    }

    &:hover {
      transform: translateY(-1px);
      box-shadow: 0 4px 12px rgba(42, 184, 144, 0.2);
    }

    &.is-inactive {
      background: rgba(248, 238, 236, 0.75);
      border-color: rgba(240, 192, 180, 0.55);
      color: #a0522d;

      .tpl-status-dot {
        background: #d87867;
        box-shadow: 0 0 0 3px rgba(216, 120, 103, 0.2);
      }

      &:hover {
        box-shadow: 0 4px 12px rgba(216, 120, 103, 0.2);
      }
    }
  }
}

.tpl-hero__desc {
  margin: 4px 0 14px;
  padding: 10px 14px;
  border-left: 3px solid rgba(120, 170, 242, 0.6);
  background: rgba(247, 250, 254, 0.6);
  border-radius: 0 8px 8px 0;
  color: #3b4e66;
  font-size: 13.5px;
  line-height: 1.75;
  white-space: pre-wrap;

  &--muted {
    color: #a0aec0;
    font-style: italic;
  }
}

.tpl-hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 2px;
}

/* ========== 小节 ========== */
.tpl-section {
  position: relative;
  padding: 8px 0 20px;

  & + & {
    border-top: 1px dashed rgba(195, 220, 248, 0.5);
    padding-top: 20px;
  }
}

.tpl-section__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 14px;
  font-size: 15px;
  font-weight: 600;
  color: #1f2937;

  .el-icon {
    color: var(--el-color-primary);
  }
}

.tpl-section__bar {
  display: inline-block;
  width: 4px;
  height: 16px;
  border-radius: 2px;
  background: linear-gradient(180deg, #78aaf2, #a8a4e6);
}

.tpl-section__actions {
  margin-left: auto;
  display: inline-flex;
  gap: 6px;
}

.tpl-hint-tag {
  margin-left: 2px;
  font-weight: 500;
  transform: scale(0.92);
  transform-origin: left center;
}

/* ========== 评分 ========== */
.tpl-rating-row {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.tpl-rating-tip {
  font-size: 12.5px;
  color: #7a869a;
}

/* ========== 参数 / 示例 ========== */
.tpl-grid {
  display: grid;
  gap: 16px;

  &--2col {
    grid-template-columns: 1fr 1fr;

    @media (max-width: 860px) {
      grid-template-columns: 1fr;
    }
  }
}

.tpl-subblock {
  border: 1px solid rgba(195, 220, 248, 0.5);
  border-radius: 10px;
  padding: 10px 12px;
  background: rgba(250, 252, 255, 0.7);
}

.tpl-subblock__label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #3b4e66;
  margin-bottom: 6px;
}

.tpl-optional-inline {
  font-weight: 400;
  transform: scale(0.88);
  transform-origin: left center;
}

.tpl-subblock__empty {
  padding: 14px 0;
  text-align: center;
  color: #a0aec0;
  font-size: 12.5px;
  font-style: italic;
}

.tpl-pre {
  margin: 0;
  padding: 10px 12px;
  background: rgba(240, 246, 253, 0.55);
  border: 1px dashed rgba(195, 220, 248, 0.55);
  border-radius: 8px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12.5px;
  line-height: 1.65;
  color: #2c3e50;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 180px;
  overflow: auto;

  &--usage {
    font-family: inherit;
  }
}

/* ========== 规则 JSON ========== */
.tpl-json-tip {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 14px;
  margin-bottom: 10px;
  background: rgba(255, 249, 230, 0.6);
  border: 1px solid rgba(250, 220, 146, 0.55);
  border-radius: 10px;
  font-size: 12.5px;
  color: #8a6d3b;
  line-height: 1.75;

  .el-icon {
    color: #e6a23c;
    margin-top: 2px;
    flex-shrink: 0;
  }

  a {
    color: var(--el-color-primary);
    text-decoration: none;
    margin: 0 2px;

    &:hover {
      text-decoration: underline;
    }
  }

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

.tpl-json-wrap :deep(.el-textarea__inner) {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12.5px;
  line-height: 1.7;
  border-radius: 10px;
  border: 1px solid rgba(195, 220, 248, 0.5);
  background: #fcfdff;
  color: #2c3e50;
  padding: 12px 14px;

  &:focus {
    border-color: var(--el-color-primary);
    box-shadow: 0 0 0 2px rgba(120, 170, 242, 0.18);
  }
}

/* ========== 空态 ========== */
.tpl-detail-empty {
  padding: 12px 0;
}

.muted {
  color: #a0aec0;
  font-size: 13px;
}

/* ========== 响应式 ========== */
@media (max-width: 640px) {
  .tpl-hero__surface {
    padding: 16px 18px 18px;
  }
  .neon-card .neon-card__surface {
    padding: 18px 16px;
  }
  .tpl-hero__title {
    font-size: 18px;
  }
  .tpl-hero__actions .el-button {
    flex: 1 1 calc(50% - 4px);
    min-width: 0;
  }
}
</style>
