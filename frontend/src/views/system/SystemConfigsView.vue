<template>
  <div class="app-container system-config-page">
    <!-- 顶部页头：标题 + 说明 + 主操作区 -->
    <div class="system-config-header">
      <div class="system-config-header__title">
        <h2 class="system-config-header__h2">系统配置</h2>
        <p class="system-config-header__sub">
          管理站点基础信息、权限审计、解析服务与数据保留策略
        </p>
      </div>
      <div class="system-config-header__actions">
        <el-button plain size="default" @click="onCancel" :disabled="loading">取消</el-button>
        <el-button plain size="default" @click="onReset" :disabled="loading">恢复默认</el-button>
        <el-button
          type="primary"
          size="default"
          :loading="saving"
          :disabled="loading"
          @click="onSave"
        >
          保存
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="warningText"
      type="warning"
      show-icon
      :closable="false"
      class="system-config-alert"
    >
      {{ warningText }}
    </el-alert>

    <!-- 配置区：磨砂玻璃卡 + 分段，整体色系与统计看板一致 -->
    <div class="neon-card neon-card--config">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--config">
        <el-skeleton v-if="loading" :rows="8" animated style="padding: 24px" />

        <div v-else class="config-sections">
          <section
            v-for="section in sections"
            :key="section.key"
            class="config-section"
          >
            <header
              class="config-section__header"
              :class="'config-section__header--' + section.color"
            >
              <span class="config-section__title">{{ section.title }}</span>
            </header>

            <div class="config-items">
              <div
                v-for="item in section.items"
                :key="item.key"
                class="config-item"
              >
                <div class="config-item__info">
                  <div class="config-item__name">
                    {{ item.label }}
                    <el-tag size="small" class="config-item__key" effect="light">
                      {{ item.key }}
                    </el-tag>
                  </div>
                  <div class="config-item__desc">{{ item.desc }}</div>
                </div>

                <div class="config-item__control">
                  <!-- 文本框 -->
                  <el-input
                    v-if="item.type === 'text'"
                    v-model="form[item.key]"
                    :placeholder="item.placeholder"
                    size="default"
                    class="config-control"
                  />

                  <!-- 数字 -->
                  <el-input-number
                    v-else-if="item.type === 'number'"
                    v-model="form[item.key]"
                    :min="item.min"
                    :max="item.max"
                    controls-position="right"
                    class="config-control"
                  />

                  <!-- 开关 -->
                  <el-switch
                    v-else-if="item.type === 'switch'"
                    v-model="form[item.key]"
                  />
                </div>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { ElMessage } from 'element-plus';
import http from '@/api/http';
import { refreshSiteInfo } from '@/composables/useSiteInfo';

const loading = ref(false);
const saving = ref(false);
const warningText = ref('');

const form = reactive({
  site_name: '',
  allow_self_registration: false,
  session_timeout_minutes: 120,
  enable_audit_logging: true,
  audit_log_retention_days: 365,
  parser_service_url: '',
  parser_timeout_seconds: 30,
  parsing_logs_ttl_days: 30,
  keep_rule_versions_max: 50,
});

let originalForm = {};
let defaultValues = {};

// 以数据驱动配置，方便后续新增项，同时让模板保持清爽
const sections = computed(() => [
  {
    key: 'platform',
    color: 'blue',
    title: '平台与安全',
    items: [
      {
        key: 'site_name',
        label: '站点名称',
        type: 'text',
        placeholder: '平台显示名称',
        desc: '平台显示名称，修改后即时生效。',
      },
      {
        key: 'allow_self_registration',
        label: '允许自助注册',
        type: 'switch',
        desc: '控制是否开放注册入口。',
      },
      {
        key: 'session_timeout_minutes',
        label: '会话超时（分钟）',
        type: 'number',
        min: 5,
        max: 1440,
        desc: '无操作自动退出时间（分钟）。',
      },
    ],
  },
  {
    key: 'audit',
    color: 'lavender',
    title: '权限与审计',
    items: [
      {
        key: 'enable_audit_logging',
        label: '开启审计日志',
        type: 'switch',
        desc: '是否记录用户操作日志。',
      },
      {
        key: 'audit_log_retention_days',
        label: '日志保留天数',
        type: 'number',
        min: 30,
        max: 3650,
        desc: '审计日志保留天数，超期将自动清理。',
      },
    ],
  },
  {
    key: 'parser',
    color: 'mint',
    title: '解析服务',
    items: [
      {
        key: 'parser_service_url',
        label: '解析服务地址',
        type: 'text',
        placeholder: '为空则使用内置解析模块',
        desc: '外部解析 / LLM 服务地址，留空则使用内置解析（可能需重启 / 重连）。',
      },
      {
        key: 'parser_timeout_seconds',
        label: '解析超时秒数',
        type: 'number',
        min: 5,
        max: 300,
        desc: '单次解析任务的超时时间（秒）。',
      },
    ],
  },
  {
    key: 'storage',
    color: 'peach',
    title: '存储与保留策略',
    items: [
      {
        key: 'parsing_logs_ttl_days',
        label: '解析日志保留天数',
        type: 'number',
        min: 1,
        max: 3650,
        desc: 'parsing_logs 表自动清理天数。',
      },
      {
        key: 'keep_rule_versions_max',
        label: '规则版本上限',
        type: 'number',
        min: 1,
        max: 1000,
        desc: '每题保留的历史规则版本上限。',
      },
    ],
  },
]);

function applyValues(list) {
  const map = {};
  const defs = {};
  (list || []).forEach((item) => {
    map[item.key] = item.value;
    defs[item.key] = item.default;
  });
  Object.assign(defaultValues, defs);
  Object.keys(form).forEach((k) => {
    if (k in map) {
      form[k] = map[k];
    }
  });
  originalForm = { ...form };
}

async function loadConfigs() {
  try {
    loading.value = true;
    const resp = await http.get('/api/system-configs');
    if (resp.data?.success) {
      applyValues(resp.data.data || []);
      warningText.value = '';
    } else {
      ElMessage.error(resp.data?.message || '加载系统配置失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '加载系统配置失败或无权限');
  } finally {
    loading.value = false;
  }
}

async function onSave() {
  try {
    saving.value = true;
    const payload = { ...form };
    const resp = await http.post('/api/system-configs', payload);
    if (resp.data?.success) {
      ElMessage.success(resp.data.message || '保存成功');
      originalForm = { ...form };
      // 同步刷新全局站点名（侧栏 Logo / 登录页 / 浏览器标签都会变）
      refreshSiteInfo();
    } else {
      ElMessage.error(resp.data?.message || '保存失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error(err.response?.data?.message || '保存失败或无权限');
  } finally {
    saving.value = false;
  }
}

function onCancel() {
  Object.assign(form, originalForm);
  ElMessage.info('已还原到上次保存的配置');
}

function onReset() {
  Object.keys(form).forEach((k) => {
    if (k in defaultValues) {
      form[k] = defaultValues[k];
    }
  });
  ElMessage.info('已恢复为默认值（未保存）');
}

onMounted(() => {
  loadConfigs();
});
</script>

<style lang="scss" scoped>
.system-config-page {
  max-width: 960px;
  margin: 0 auto;
  padding: 10px 6px 28px;
  background:
    radial-gradient(ellipse 80% 40% at 10% 0%, rgba(120, 170, 242, 0.1), transparent 60%),
    radial-gradient(ellipse 70% 35% at 95% 100%, rgba(168, 164, 230, 0.08), transparent 60%),
    radial-gradient(ellipse 55% 30% at 50% 130%, rgba(123, 203, 192, 0.06), transparent 60%);
  border-radius: 18px;
}

/* ========== 页头 ========== */
.system-config-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 4px 6px 18px;
  flex-wrap: wrap;
}

.system-config-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.system-config-header__h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.system-config-header__sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.5;
}

.system-config-header__actions {
  display: flex;
  gap: 10px;
  align-items: center;
}

/* ========== 警告条 ========== */
.system-config-alert {
  margin-bottom: 14px;
  border-radius: 10px;
}

/* ========== 配置主卡（磨砂玻璃，与统计看板 / 工作台统一） ========== */
.neon-card--config {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.1));
}

.neon-card--config .neon-card__border {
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

.neon-card__surface--config {
  position: relative;
  z-index: 1;
  margin: 1px;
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
  padding: 4px 4px 8px;
}

/* ========== 每个分段 ========== */
.config-sections {
  display: flex;
  flex-direction: column;
}

.config-section + .config-section {
  border-top: 1px solid rgba(120, 170, 242, 0.18);
}

.config-section__header {
  position: relative;
  display: flex;
  align-items: center;
  padding: 18px 22px 10px;
}

/* 段标题左侧的彩色 accent bar，承担分段识别作用 */
.config-section__header::before {
  content: '';
  position: absolute;
  left: 10px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 16px;
  border-radius: 2px;
}

.config-section__header--blue::before {
  background: linear-gradient(180deg, #78aaf2 0%, #7bcbc0 100%);
}
.config-section__header--lavender::before {
  background: linear-gradient(180deg, #a8a4e6 0%, #c3dcf8 100%);
}
.config-section__header--mint::before {
  background: linear-gradient(180deg, #7bcbc0 0%, #8dd8ae 100%);
}
.config-section__header--peach::before {
  background: linear-gradient(180deg, #f5b894 0%, #f0a8c5 100%);
}

.config-section__title {
  font-size: 15px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

/* ========== 每个条目：左侧信息 + 右侧控件 ========== */
.config-items {
  display: flex;
  flex-direction: column;
  padding: 4px 12px 18px;
}

.config-item {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(220px, 1fr);
  align-items: center;
  gap: 20px;
  padding: 12px 10px;
  border-radius: 10px;
  transition: background-color 0.18s ease;
}

.config-item:hover {
  background: rgba(195, 220, 248, 0.14);
}

.config-item__info {
  min-width: 0;
}

.config-item__name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: #344054;
  line-height: 1.4;
}

.config-item__key {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono',
    monospace;
  font-size: 11px;
  padding: 0 8px;
  height: 20px;
  line-height: 18px;
  border-color: rgba(120, 170, 242, 0.35);
  color: #5d90e0;
  background: rgba(195, 220, 248, 0.25);
}

.config-item__desc {
  margin-top: 4px;
  font-size: 12px;
  color: #7a869a;
  line-height: 1.6;
}

.config-item__control {
  display: flex;
  justify-content: flex-end;
}

.config-control {
  width: 100%;
  max-width: 280px;
}

/* ========== 响应式：小屏转成上下堆叠 ========== */
@media (max-width: 768px) {
  .config-item {
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
  }
  .config-item__control {
    justify-content: flex-start;
  }
  .system-config-header {
    padding-bottom: 12px;
  }
  .system-config-header__actions {
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
