<template>
  <div class="app-container ver-page">
    <!-- ============ Hero 头部 ============ -->
    <div class="neon-card ver-hero">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface ver-hero__surface">
        <div class="ver-hero__topbar">
          <div class="ver-hero__breadcrumb">
            <el-icon class="ver-hero__crumb-icon"><Clock /></el-icon>
            <span>规则版本历史</span>
          </div>
          <div class="ver-hero__actions">
            <el-button
              plain
              :icon="Refresh"
              :loading="loading"
              size="small"
              @click="loadVersions"
            >
              刷新
            </el-button>
          </div>
        </div>

        <h1 class="ver-hero__title">
          <el-icon class="ver-hero__title-icon"><Tickets /></el-icon>
          规则版本历史
        </h1>
        <p class="ver-hero__sub">
          记录每次规则变更的快照，可
          <strong>查看、对比、回滚</strong>
          到任一历史版本；按题目 ID 过滤查看单道题的版本线。
        </p>

        <!-- ========= 过滤工具栏 ========= -->
        <div class="ver-toolbar">
          <div class="ver-toolbar__group">
            <el-input
              v-model.number="problemIdFilter"
              placeholder="按题目 ID 过滤"
              clearable
              class="ver-toolbar__input"
              :prefix-icon="Search"
              @keyup.enter="loadVersions"
              @clear="loadVersions"
            />
            <el-button
              type="primary"
              :icon="Search"
              @click="loadVersions"
            >
              查询
            </el-button>
            <el-button
              v-if="problemIdFilter"
              plain
              :icon="RefreshLeft"
              @click="resetFilter"
            >
              重置
            </el-button>
          </div>
          <div class="ver-toolbar__stat">
            <el-tag size="small" effect="plain">
              共 {{ versions.length }} 条记录
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ 列表卡 ============ -->
    <div class="neon-card ver-list-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <div v-if="loading" class="ver-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty
          v-else-if="versions.length === 0"
          description="暂无版本记录"
          :image-size="90"
          class="ver-empty"
        >
          <div class="ver-empty__hint">
            版本会在你每次保存规则时自动创建。
          </div>
        </el-empty>
        <template v-else>
          <el-table
            :data="pagedVersions"
            size="default"
            class="ver-table"
            :header-cell-style="{ background: 'rgba(236, 243, 253, 0.6)', color: '#3b4e66', fontWeight: 600 }"
            stripe
            row-key="id"
          >
            <el-table-column
              label="版本"
              min-width="180"
              header-align="left"
              align="left"
            >
              <template #default="{ row }">
                <div class="ver-cell-version">
                  <div class="ver-cell-version__main">
                    <span class="ver-cell-version__pid">#{{ row.problem_id }}</span>
                    <el-tag
                      size="small"
                      effect="dark"
                      class="ver-cell-version__vtag"
                    >
                      v{{ row.version_number }}
                    </el-tag>
                  </div>
                  <div
                    v-if="hasCustomVersionName(row)"
                    class="ver-cell-version__name"
                  >
                    {{ row.version_name }}
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column
              label="变更类型"
              min-width="140"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <el-tag
                  :type="changeTypeTagType(row.change_type)"
                  size="small"
                  effect="light"
                  class="ver-change-tag"
                >
                  {{ changeTypeMap[row.change_type] || row.change_type || '—' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              label="校验状态"
              min-width="140"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span class="ver-validation" :class="validationClass(row.validation_status)">
                  <span class="ver-validation__dot" />
                  {{ validationMap[row.validation_status] || row.validation_status || '未校验' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column
              label="变更说明"
              min-width="280"
              header-align="left"
              align="left"
            >
              <template #default="{ row }">
                <div v-if="row.change_summary" class="ver-summary">
                  {{ row.change_summary }}
                </div>
                <span v-else class="ver-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column
              label="创建时间"
              min-width="170"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <span class="ver-time">{{ formatTime(row.created_at) }}</span>
              </template>
            </el-table-column>
            <el-table-column
              label="操作"
              width="260"
              fixed="right"
              header-align="center"
              align="center"
            >
              <template #default="{ row }">
                <div class="ver-ops">
                  <el-button
                    size="small"
                    :icon="View"
                    plain
                    @click="openView(row)"
                  >
                    查看
                  </el-button>
                  <el-button
                    size="small"
                    :icon="DocumentCopy"
                    plain
                    @click="openDiff(row)"
                  >
                    对比
                  </el-button>
                  <el-button
                    type="warning"
                    size="small"
                    :icon="RefreshRight"
                    @click="doRollback(row)"
                  >
                    回滚
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            v-if="versions.length > 0"
            class="ver-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            :total="versions.length"
          />
        </template>
      </div>
    </div>

    <!-- ============ 查看详情 Dialog ============ -->
    <el-dialog
      v-model="viewDialogVisible"
      title="版本详情"
      width="760px"
      align-center
      class="ver-dialog"
    >
      <template v-if="viewVersionInfo">
        <div class="ver-dialog-meta">
          <el-tag size="small" effect="plain">
            ID · {{ viewVersionInfo.id }}
          </el-tag>
          <el-tag size="small" effect="plain">
            题目 #{{ viewVersionInfo.problem_id }}
          </el-tag>
          <el-tag size="small" type="success" effect="plain">
            v{{ viewVersionInfo.version_number }}
          </el-tag>
          <el-tag
            v-if="viewVersionInfo.change_type"
            :type="changeTypeTagType(viewVersionInfo.change_type)"
            size="small"
            effect="light"
          >
            {{ changeTypeMap[viewVersionInfo.change_type] || viewVersionInfo.change_type }}
          </el-tag>
          <span v-if="viewVersionInfo.created_at" class="ver-dialog-meta__time">
            <el-icon><Clock /></el-icon>
            {{ formatTime(viewVersionInfo.created_at) }}
          </span>
        </div>

        <div
          v-if="viewVersionInfo.change_summary"
          class="ver-dialog-summary"
        >
          <el-icon><InfoFilled /></el-icon>
          <span>{{ viewVersionInfo.change_summary }}</span>
        </div>

        <div class="ver-dialog-sectionbar">
          <span class="ver-dialog-sectionbar__title">
            <el-icon><DocumentCopy /></el-icon>
            规则 JSON 快照
          </span>
          <div class="ver-dialog-sectionbar__actions">
            <el-button size="small" :icon="CopyDocument" @click="copyViewJson">
              复制
            </el-button>
          </div>
        </div>
        <el-input
          type="textarea"
          :rows="18"
          :model-value="viewJson"
          readonly
          spellcheck="false"
          class="ver-json-input"
        />
      </template>
    </el-dialog>

    <!-- ============ 对比 Dialog ============ -->
    <el-dialog
      v-model="diffDialogVisible"
      title="版本对比"
      width="88%"
      align-center
      class="ver-dialog ver-dialog--wide"
    >
      <div class="ver-diff">
        <div class="ver-diff__pane ver-diff__pane--old">
          <div class="ver-diff__head">
            <el-tag type="info" size="small" effect="light">历史版本</el-tag>
            <span>
              版本 ID：
              <strong>{{ diffInfo?.versionId || '—' }}</strong>
            </span>
          </div>
          <el-input
            type="textarea"
            :rows="22"
            :model-value="diffOldJson"
            readonly
            spellcheck="false"
            class="ver-json-input ver-json-input--diff"
          />
        </div>
        <div class="ver-diff__divider" />
        <div class="ver-diff__pane ver-diff__pane--current">
          <div class="ver-diff__head">
            <el-tag type="success" size="small" effect="light">当前规则</el-tag>
            <span>
              题目 ID：
              <strong>#{{ diffInfo?.problemId || '—' }}</strong>
            </span>
          </div>
          <el-input
            type="textarea"
            :rows="22"
            :model-value="diffCurrentJson"
            readonly
            spellcheck="false"
            class="ver-json-input ver-json-input--diff"
          />
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import {
  Clock,
  Tickets,
  Refresh,
  RefreshLeft,
  RefreshRight,
  Search,
  View,
  DocumentCopy,
  CopyDocument,
  InfoFilled,
} from '@element-plus/icons-vue';
import { listVersions, getVersion, rollbackVersion } from '@/api/version';
import http from '@/api/http';

const route = useRoute();
const loading = ref(false);
const versions = ref([]);
const pagination = ref({
  page: 1,
  pageSize: 10,
});
const problemIdFilter = ref('');

const changeTypeMap = { major: '主版本', minor: '小版本', patch: '补丁' };
const validationMap = { pending: '待校验', passed: '通过', failed: '失败' };

const viewDialogVisible = ref(false);
const viewJson = ref('');
const viewVersionInfo = ref(null);

const diffDialogVisible = ref(false);
const diffOldJson = ref('');
const diffCurrentJson = ref('');
const diffInfo = ref(null);

function changeTypeTagType(t) {
  if (t === 'major') return 'danger';
  if (t === 'minor') return 'warning';
  if (t === 'patch') return 'info';
  return 'info';
}

function hasCustomVersionName(row) {
  const name = (row?.version_name || '').trim();
  if (!name) return false;
  // 过滤形如 "v3" / "V3" 这种和 version_number 完全同义的"自动名"
  const auto = `v${row.version_number}`.toLowerCase();
  return name.toLowerCase() !== auto;
}

function validationClass(s) {
  if (s === 'passed') return 'is-passed';
  if (s === 'failed') return 'is-failed';
  if (s === 'pending') return 'is-pending';
  return 'is-unknown';
}

function formatTime(s) {
  if (!s) return '—';
  return String(s).replace('T', ' ').slice(0, 16);
}

async function loadVersions() {
  try {
    loading.value = true;
    const resp = await listVersions({
      problem_id: problemIdFilter.value || undefined,
    });
    if (resp.data?.success) {
      versions.value = resp.data.data || [];
      pagination.value.page = 1;
    } else {
      versions.value = [];
      ElMessage.warning(resp.data?.message || '加载失败');
    }
  } catch (err) {
    console.error(err);
    versions.value = [];
    ElMessage.error(err.response?.data?.message || '加载版本记录失败');
  } finally {
    loading.value = false;
  }
}

function resetFilter() {
  problemIdFilter.value = '';
  loadVersions();
}

const pagedVersions = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return versions.value.slice(start, end);
});

async function openView(row) {
  if (!row?.id) return;
  try {
    const resp = await getVersion(row.id);
    if (resp.data?.success && resp.data.data) {
      const data = resp.data.data;
      viewVersionInfo.value = data;
      const snapshot = data.rule_json || data.rule || null;
      viewJson.value = snapshot ? JSON.stringify(snapshot, null, 2) : '（该版本没有规则快照）';
      viewDialogVisible.value = true;
    } else {
      ElMessage.error(resp.data?.message || '获取版本详情失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('获取版本详情失败或网络错误');
  }
}

async function openDiff(row) {
  if (!row?.id || !row.problem_id) return;
  try {
    const [verResp, curResp] = await Promise.all([
      getVersion(row.id),
      http.get(`/api/problems/${row.problem_id}`),
    ]);
    if (!verResp.data?.success || !verResp.data.data) {
      ElMessage.error(verResp.data?.message || '获取历史版本失败');
      return;
    }
    if (!curResp.data?.success || !curResp.data.data) {
      ElMessage.error(curResp.data?.message || '获取当前规则失败');
      return;
    }
    const verData = verResp.data.data;
    const snapshot = verData.rule_json || verData.rule || null;
    if (!snapshot) {
      ElMessage.warning('该版本没有规则快照');
      return;
    }
    diffInfo.value = {
      versionId: verData.id,
      problemId: row.problem_id,
    };
    diffOldJson.value = JSON.stringify(snapshot, null, 2);
    const currentRule = curResp.data.data.rule || null;
    diffCurrentJson.value = currentRule
      ? JSON.stringify(currentRule, null, 2)
      : '（当前规则为空）';
    diffDialogVisible.value = true;
  } catch (err) {
    console.error(err);
    ElMessage.error('对比失败或网络错误');
  }
}

async function doRollback(row) {
  if (!row?.id) return;
  try {
    await ElMessageBox.confirm(
      `确认回滚到题目 #${row.problem_id} 的 v${row.version_number} 吗？\n当前规则会被覆盖，该动作会生成一个新的版本记录。`,
      '回滚确认',
      {
        type: 'warning',
        confirmButtonText: '确认回滚',
        cancelButtonText: '取消',
      },
    );
  } catch {
    return;
  }
  try {
    const resp = await rollbackVersion(row.id);
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '已回滚到该版本');
      await loadVersions();
    } else {
      ElMessage.error(resp.data?.message || '回滚失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '回滚失败或网络错误');
  }
}

async function copyViewJson() {
  try {
    await navigator.clipboard.writeText(viewJson.value || '');
    ElMessage.success('规则 JSON 已复制到剪贴板');
  } catch {
    ElMessage.warning('当前环境不支持剪贴板，请手动复制');
  }
}

onMounted(() => {
  // 支持 /versions?problem_id=123 预填过滤项
  const q = route.query?.problem_id;
  if (q) {
    problemIdFilter.value = String(q);
  }
  loadVersions();
});
</script>

<style lang="scss" scoped>
/* ================================================================
 * 规则版本历史 — Neon Glass 统一风格
 * ================================================================ */
.ver-page {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 6px 28px;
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
.ver-hero__surface {
  padding: 20px 26px 22px;
}

.ver-hero__topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.ver-hero__breadcrumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: #7a869a;

  .ver-hero__crumb-icon {
    color: #8fa1c2;
  }
}

.ver-hero__actions {
  display: inline-flex;
  gap: 8px;
}

.ver-hero__title {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 6px;
  font-size: 22px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;

  .ver-hero__title-icon {
    font-size: 22px;
    color: var(--el-color-primary);
    background: linear-gradient(135deg, rgba(120, 170, 242, 0.2), rgba(168, 164, 230, 0.2));
    padding: 6px;
    border-radius: 10px;
  }
}

.ver-hero__sub {
  margin: 0 0 14px;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.7;

  strong {
    color: #3b5a80;
    font-weight: 600;
  }
}

/* ========== 工具栏 ========== */
.ver-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 10px 12px;
  background: rgba(236, 243, 253, 0.45);
  border: 1px solid rgba(195, 220, 248, 0.45);
  border-radius: 12px;
}

.ver-toolbar__group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ver-toolbar__input {
  width: 200px;

  :deep(.el-input__wrapper) {
    background: #fff;
  }
}

.ver-toolbar__stat {
  color: #7a869a;
  font-size: 12.5px;
}

/* ========== 列表卡 ========== */
.ver-loading {
  padding: 4px 0 8px;
}

.ver-empty {
  padding: 20px 0;
}

.ver-empty__hint {
  margin-top: 4px;
  font-size: 12.5px;
  color: #a0aec0;
}

.ver-table {
  border-radius: 12px;
  overflow: hidden;

  :deep(.el-table__inner-wrapper)::before {
    display: none;
  }
  :deep(.el-table__row) {
    transition: background 0.15s ease;
  }
  :deep(.el-table__row:hover > td) {
    background: rgba(235, 244, 255, 0.7) !important;
  }
  :deep(.el-table__cell) {
    padding: 11px 0;
  }
}

/* 版本列 */
.ver-cell-version {
  display: flex;
  flex-direction: column;
  gap: 3px;

  &__main {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }

  &__pid {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    color: #3b5a80;
    font-weight: 600;
    font-size: 13px;
  }

  &__vtag {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    font-weight: 600;
    letter-spacing: 0.3px;
    background: linear-gradient(135deg, #78aaf2, #a8a4e6) !important;
    border-color: transparent !important;
    color: #fff !important;
  }

  &__name {
    font-size: 12px;
    color: #7a869a;
  }
}

/* 变更类型 tag */
.ver-change-tag {
  font-weight: 500;
}

/* 校验状态 */
.ver-validation {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;

  .ver-validation__dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
  }

  &.is-passed {
    color: #1f6b5a;
    background: rgba(224, 246, 236, 0.7);
    border: 1px solid rgba(123, 203, 192, 0.55);

    .ver-validation__dot {
      background: #2ab890;
      box-shadow: 0 0 0 3px rgba(42, 184, 144, 0.2);
    }
  }

  &.is-failed {
    color: #a0522d;
    background: rgba(248, 238, 236, 0.75);
    border: 1px solid rgba(240, 192, 180, 0.55);

    .ver-validation__dot {
      background: #d87867;
      box-shadow: 0 0 0 3px rgba(216, 120, 103, 0.2);
    }
  }

  &.is-pending {
    color: #8a6d3b;
    background: rgba(255, 249, 230, 0.6);
    border: 1px solid rgba(250, 220, 146, 0.55);

    .ver-validation__dot {
      background: #e6a23c;
      box-shadow: 0 0 0 3px rgba(230, 162, 60, 0.2);
    }
  }

  &.is-unknown {
    color: #7a869a;
    background: rgba(236, 243, 253, 0.7);
    border: 1px solid rgba(195, 220, 248, 0.55);

    .ver-validation__dot {
      background: #b6c2d4;
    }
  }
}

/* 说明 / 时间 */
.ver-summary {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  color: #3b4e66;
  font-size: 13px;
  line-height: 1.55;
}

.ver-muted {
  color: #a0aec0;
  font-size: 13px;
}

.ver-time {
  color: #7a869a;
  font-size: 12.5px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
}

/* 操作列 */
.ver-ops {
  display: inline-flex;
  gap: 6px;
  flex-wrap: nowrap;
  justify-content: center;
  align-items: center;

  :deep(.el-button) {
    margin: 0;
  }
}

/* 分页 */
.ver-pagination {
  justify-content: flex-end;
  margin-top: 14px;
}

/* ========== Dialog 基础样式 ========== */
.ver-dialog :deep(.el-dialog) {
  border-radius: 14px;
  overflow: hidden;
}
.ver-dialog :deep(.el-dialog__header) {
  padding: 16px 20px 10px;
  border-bottom: 1px solid rgba(195, 220, 248, 0.4);
}
.ver-dialog :deep(.el-dialog__body) {
  padding: 14px 20px;
}

.ver-dialog-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 8px;
  margin-bottom: 10px;

  &__time {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: #7a869a;
    font-size: 12.5px;
    margin-left: 4px;

    .el-icon {
      font-size: 12px;
    }
  }
}

.ver-dialog-summary {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
  background: rgba(255, 249, 230, 0.55);
  border: 1px solid rgba(250, 220, 146, 0.55);
  border-radius: 10px;
  color: #8a6d3b;
  font-size: 13px;
  line-height: 1.7;

  .el-icon {
    color: #e6a23c;
    margin-top: 2px;
    flex-shrink: 0;
  }
}

.ver-dialog-sectionbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;

  &__title {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    font-weight: 600;
    color: #3b4e66;

    .el-icon {
      color: var(--el-color-primary);
    }
  }
}

.ver-json-input :deep(.el-textarea__inner) {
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

/* ========== 对比 Dialog ========== */
.ver-diff {
  display: grid;
  grid-template-columns: 1fr 8px 1fr;
  gap: 12px;

  @media (max-width: 900px) {
    grid-template-columns: 1fr;

    .ver-diff__divider {
      display: none;
    }
  }

  &__pane {
    padding: 10px 12px;
    background: rgba(250, 252, 255, 0.75);
    border: 1px solid rgba(195, 220, 248, 0.5);
    border-radius: 12px;
  }

  &__pane--old {
    border-color: rgba(195, 220, 248, 0.6);
  }
  &__pane--current {
    border-color: rgba(123, 203, 192, 0.55);
    background: rgba(248, 253, 251, 0.85);
  }

  &__head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
    font-size: 12.5px;
    color: #3b4e66;

    strong {
      font-weight: 600;
      color: #1f2937;
    }
  }

  &__divider {
    background: linear-gradient(180deg, transparent, rgba(120, 170, 242, 0.3), transparent);
    border-radius: 2px;
  }
}

.ver-json-input--diff :deep(.el-textarea__inner) {
  background: transparent;
  border-color: transparent;

  &:focus {
    box-shadow: none;
    border-color: rgba(120, 170, 242, 0.3);
  }
}

/* ========== 响应式 ========== */
@media (max-width: 640px) {
  .ver-hero__surface {
    padding: 16px 18px 18px;
  }
  .neon-card .neon-card__surface {
    padding: 18px 16px;
  }
  .ver-hero__title {
    font-size: 18px;
  }
  .ver-toolbar {
    padding: 10px;
  }
  .ver-toolbar__input {
    width: 100%;
  }
}
</style>
