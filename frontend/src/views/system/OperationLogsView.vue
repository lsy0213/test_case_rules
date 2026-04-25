<template>
  <div class="app-container op-logs-page">
    <!-- 页头 -->
    <div class="op-logs-header">
      <div class="op-logs-header__title">
        <h2 class="op-logs-header__h2">
          操作日志
          <el-tag
            v-if="list.length > 0"
            size="small"
            effect="light"
            class="op-logs-header__count"
          >
            共 {{ list.length }} 条
          </el-tag>
        </h2>
        <p class="op-logs-header__sub">
          追踪平台上所有关键操作，支持按操作类型 / 目标类型筛选
        </p>
      </div>
    </div>

    <!-- 筛选条 -->
    <div class="neon-card neon-card--op">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--op op-logs-toolbar">
        <el-input
          v-model="filterAction"
          placeholder="操作类型（如 create / update）"
          clearable
          :prefix-icon="Search"
          class="op-logs-toolbar__input"
          @keyup.enter="onSearch"
        />
        <el-select
          v-model="filterTargetType"
          placeholder="目标类型"
          clearable
          class="op-logs-toolbar__select"
        >
          <el-option label="problem（题目）" value="problem" />
          <el-option label="rule（规则）" value="rule" />
          <el-option label="template（模板）" value="template" />
        </el-select>
        <div class="op-logs-toolbar__actions">
          <el-button plain @click="onReset">重置</el-button>
          <el-button
            type="primary"
            :loading="loading"
            @click="onSearch"
          >
            查询
          </el-button>
        </div>
      </div>
    </div>

    <!-- 表格 -->
    <div class="neon-card neon-card--op op-logs-table-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--op">
        <div v-if="loading" class="op-logs-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty v-else-if="list.length === 0" description="暂无操作日志" />
        <template v-else>
          <el-table
            :data="pagedList"
            size="default"
            class="op-logs-table"
          >
            <el-table-column prop="id" label="ID" width="80" align="center">
              <template #default="{ row }">
                <span class="op-logs-mono op-logs-muted">#{{ row.id }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="user_id" label="用户" width="90" align="center">
              <template #default="{ row }">
                <span v-if="row.user_id" class="op-logs-mono">U-{{ row.user_id }}</span>
                <span v-else class="op-logs-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="130">
              <template #default="{ row }">
                <el-tag
                  :type="actionTagType(row.action)"
                  size="small"
                  effect="light"
                  round
                >
                  {{ row.action || '—' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="目标" min-width="180">
              <template #default="{ row }">
                <span v-if="row.target_type" class="op-logs-target">
                  <span
                    class="op-logs-target__type"
                    :class="'op-logs-target__type--' + row.target_type"
                  >
                    {{ row.target_type }}
                  </span>
                  <span v-if="row.target_id" class="op-logs-target__id">
                    #{{ row.target_id }}
                  </span>
                </span>
                <span v-else class="op-logs-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="方法" width="90" align="center">
              <template #default="{ row }">
                <span
                  v-if="row.method"
                  class="op-logs-method"
                  :class="'op-logs-method--' + row.method.toLowerCase()"
                >
                  {{ row.method }}
                </span>
                <span v-else class="op-logs-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="IP" width="150">
              <template #default="{ row }">
                <span v-if="row.ip_address" class="op-logs-mono op-logs-muted">
                  {{ row.ip_address }}
                </span>
                <span v-else class="op-logs-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="状态码" width="100" align="center">
              <template #default="{ row }">
                <span
                  v-if="row.status_code"
                  class="op-logs-status"
                  :class="'op-logs-status--' + statusBucket(row.status_code)"
                >
                  {{ row.status_code }}
                </span>
                <span v-else class="op-logs-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" width="180">
              <template #default="{ row }">
                <span class="op-logs-mono op-logs-muted">{{ row.created_at || '—' }}</span>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            v-if="list.length > 0"
            class="op-logs-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            :total="list.length"
          />
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { ElMessage } from 'element-plus';
import { Search } from '@element-plus/icons-vue';
import { listOperationLogs } from '@/api/operation';

const loading = ref(false);
const list = ref([]);
const filterAction = ref('');
const filterTargetType = ref('');
const pagination = ref({
  page: 1,
  pageSize: 10,
});

/** 按动作名归类，给 tag 上不同颜色 */
function actionTagType(action) {
  const a = (action || '').toLowerCase();
  if (a.includes('create') || a.includes('add') || a.includes('new')) return 'success';
  if (a.includes('update') || a.includes('edit') || a.includes('modify')) return 'primary';
  if (a.includes('delete') || a.includes('remove')) return 'danger';
  if (a.includes('export') || a.includes('download')) return 'warning';
  if (a.includes('login') || a.includes('logout')) return 'info';
  return '';
}

/** 把 status_code 分成 2xx / 3xx / 4xx / 5xx 四桶用于着色 */
function statusBucket(code) {
  const c = Number(code);
  if (Number.isNaN(c)) return 'unknown';
  if (c >= 500) return '5xx';
  if (c >= 400) return '4xx';
  if (c >= 300) return '3xx';
  if (c >= 200) return '2xx';
  return 'unknown';
}

async function loadList() {
  try {
    loading.value = true;
    const resp = await listOperationLogs({
      action: filterAction.value || undefined,
      target_type: filterTargetType.value || undefined,
    });
    if (resp.data?.success) {
      list.value = resp.data.data || [];
      pagination.value.page = 1;
    } else {
      list.value = [];
    }
  } catch (err) {
    console.error(err);
    list.value = [];
    ElMessage.error(err.response?.data?.message || '加载操作日志失败');
  } finally {
    loading.value = false;
  }
}

function onSearch() {
  pagination.value.page = 1;
  loadList();
}

function onReset() {
  filterAction.value = '';
  filterTargetType.value = '';
  pagination.value.page = 1;
  loadList();
}

const pagedList = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize;
  const end = start + pagination.value.pageSize;
  return list.value.slice(start, end);
});

onMounted(() => {
  loadList();
});
</script>

<style lang="scss" scoped>
.op-logs-page {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* ========== 页头 ========== */
.op-logs-header {
  padding: 4px 6px 16px;
}

.op-logs-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.op-logs-header__h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.op-logs-header__count {
  font-weight: 500;
  border-color: rgba(120, 170, 242, 0.35);
  color: #5d90e0;
  background: rgba(195, 220, 248, 0.25);
}

.op-logs-header__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.5;
}

/* ========== 磨砂玻璃卡 ========== */
.neon-card--op {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
}

.neon-card--op + .neon-card--op {
  margin-top: 16px;
}

.neon-card--op .neon-card__border {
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

.neon-card__surface--op {
  position: relative;
  z-index: 1;
  margin: 1px;
  border-radius: calc(1rem - 1px);
  background-color: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  background-image:
    radial-gradient(at 92% 8%, hsla(210, 100%, 99%, 0.95) 0%, transparent 45%),
    radial-gradient(at 8% 92%, hsla(210, 80%, 97%, 0.75) 0%, transparent 48%);
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 0.95) inset,
    0 -1px 0 hsla(210, 100%, 50%, 0.08) inset,
    0 10px 28px rgba(48, 65, 86, 0.06);
}

/* ========== 筛选条 ========== */
.op-logs-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  padding: 14px 16px;
}

.op-logs-toolbar__input {
  width: 260px;
}
.op-logs-toolbar__select {
  width: 180px;
}
.op-logs-toolbar__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

/* ========== 表格卡 ========== */
.op-logs-table-card .neon-card__surface--op {
  padding: 4px 6px 6px;
}

.op-logs-loading {
  padding: 24px 20px;
}

/* ========== 表格 ========== */
.op-logs-table {
  background: transparent;
}

.op-logs-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.op-logs-table :deep(th.el-table__cell) {
  background: transparent !important;
  color: #5f6b7a;
  font-weight: 600;
  font-size: 12px;
  letter-spacing: 0.4px;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(120, 170, 242, 0.18);
}

.op-logs-table :deep(td.el-table__cell) {
  background: transparent !important;
  border-bottom: 1px dashed rgba(120, 170, 242, 0.12);
}

.op-logs-table :deep(.el-table__row:hover > td.el-table__cell),
.op-logs-table :deep(.el-table__row.hover-row > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.18) !important;
}

.op-logs-table :deep(.el-table__body-wrapper) {
  background: transparent;
}

/* ========== 字体风格 ========== */
.op-logs-mono {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;
}

.op-logs-muted {
  color: #97a3b7;
}

/* ========== 目标类型 chip ========== */
.op-logs-target {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.op-logs-target__type {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.3px;
  text-transform: uppercase;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  border: 1px solid transparent;
}

.op-logs-target__type--problem {
  color: #5d90e0;
  background: rgba(120, 170, 242, 0.14);
  border-color: rgba(120, 170, 242, 0.28);
}
.op-logs-target__type--rule {
  color: #3ea594;
  background: rgba(123, 203, 192, 0.16);
  border-color: rgba(123, 203, 192, 0.3);
}
.op-logs-target__type--template {
  color: #8a83d9;
  background: rgba(168, 164, 230, 0.18);
  border-color: rgba(168, 164, 230, 0.32);
}

.op-logs-target__id {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;
  color: #5f6b7a;
}

/* ========== 方法 chip ========== */
.op-logs-method {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 52px;
  padding: 2px 6px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.4px;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  border: 1px solid transparent;
}

.op-logs-method--get {
  color: #3b7ad0;
  background: rgba(120, 170, 242, 0.14);
  border-color: rgba(120, 170, 242, 0.28);
}
.op-logs-method--post {
  color: #2f9482;
  background: rgba(123, 203, 192, 0.16);
  border-color: rgba(123, 203, 192, 0.3);
}
.op-logs-method--put,
.op-logs-method--patch {
  color: #b97a3a;
  background: rgba(245, 184, 148, 0.18);
  border-color: rgba(245, 184, 148, 0.35);
}
.op-logs-method--delete {
  color: #c85a7b;
  background: rgba(240, 168, 197, 0.18);
  border-color: rgba(240, 168, 197, 0.35);
}

/* ========== 状态码 pill ========== */
.op-logs-status {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 44px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  border: 1px solid transparent;
}

.op-logs-status--2xx {
  color: #2f9482;
  background: rgba(123, 203, 192, 0.16);
  border-color: rgba(123, 203, 192, 0.32);
}
.op-logs-status--3xx {
  color: #8a83d9;
  background: rgba(168, 164, 230, 0.18);
  border-color: rgba(168, 164, 230, 0.32);
}
.op-logs-status--4xx {
  color: #b97a3a;
  background: rgba(245, 184, 148, 0.2);
  border-color: rgba(245, 184, 148, 0.38);
}
.op-logs-status--5xx {
  color: #c85a7b;
  background: rgba(240, 168, 197, 0.2);
  border-color: rgba(240, 168, 197, 0.38);
}
.op-logs-status--unknown {
  color: #97a3b7;
  background: rgba(195, 220, 248, 0.18);
  border-color: rgba(195, 220, 248, 0.35);
}

/* ========== 分页 ========== */
.op-logs-pagination {
  display: flex;
  justify-content: flex-end;
  padding: 14px 16px 10px;
}

/* ========== 响应式 ========== */
@media (max-width: 768px) {
  .op-logs-toolbar__input,
  .op-logs-toolbar__select {
    width: 100%;
  }
  .op-logs-toolbar__actions {
    margin-left: 0;
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
