<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>系统配置</span>
          <div class="header-actions">
            <el-button size="small" @click="onCancel">取消</el-button>
            <el-button size="small" @click="onReset">恢复默认</el-button>
            <el-button type="primary" size="small" :loading="saving" @click="onSave">
              保存
            </el-button>
          </div>
        </div>
      </template>

      <el-alert
        v-if="warningText"
        type="warning"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
      >
        {{ warningText }}
      </el-alert>

      <el-skeleton v-if="loading" :rows="6" animated />

      <el-collapse v-else v-model="activePanels">
        <!-- 平台与安全 -->
        <el-collapse-item name="platform" title="平台与安全 Platform & Security">
          <el-form label-width="180px">
            <el-form-item label="站点名称">
              <div class="field-row">
                <el-input v-model="form.site_name" placeholder="平台显示名称" />
                <span class="help-text">
                  键：<code>site_name</code>。平台显示名称，修改后即时生效。
                </span>
              </div>
            </el-form-item>

            <el-form-item label="允许自助注册">
              <div class="field-row">
                <el-switch v-model="form.allow_self_registration" />
                <span class="help-text">
                  键：<code>allow_self_registration</code>。控制是否开放注册入口。
                </span>
              </div>
            </el-form-item>

            <el-form-item label="会话超时（分钟）">
              <div class="field-row">
                <el-input-number
                  v-model="form.session_timeout_minutes"
                  :min="5"
                  :max="1440"
                />
                <span class="help-text">
                  键：<code>session_timeout_minutes</code>。无操作自动退出时间（分钟）。
                </span>
              </div>
            </el-form-item>
          </el-form>
        </el-collapse-item>

        <!-- 权限与审计 -->
        <el-collapse-item name="audit" title="权限与审计 Permissions & Audit">
          <el-form label-width="180px">
            <el-form-item label="开启审计日志">
              <div class="field-row">
                <el-switch v-model="form.enable_audit_logging" />
                <span class="help-text">
                  键：<code>enable_audit_logging</code>。是否记录操作日志。
                </span>
              </div>
            </el-form-item>

            <el-form-item label="日志保留天数">
              <div class="field-row">
                <el-input-number
                  v-model="form.audit_log_retention_days"
                  :min="30"
                  :max="3650"
                />
                <span class="help-text">
                  键：<code>audit_log_retention_days</code>。操作日志保留天数。
                </span>
              </div>
            </el-form-item>
          </el-form>
        </el-collapse-item>

        <!-- 解析服务 -->
        <el-collapse-item name="parser" title="解析服务 Parser Service">
          <el-form label-width="180px">
            <el-form-item label="解析服务地址">
              <div class="field-row">
                <el-input
                  v-model="form.parser_service_url"
                  placeholder="为空则使用内置解析模块"
                />
                <span class="help-text">
                  键：<code>parser_service_url</code>。外部解析/LLM 服务地址，留空使用内置解析（可能需重启/重连）。
                </span>
              </div>
            </el-form-item>

            <el-form-item label="解析超时秒数">
              <div class="field-row">
                <el-input-number
                  v-model="form.parser_timeout_seconds"
                  :min="5"
                  :max="300"
                />
                <span class="help-text">
                  键：<code>parser_timeout_seconds</code>。单次解析超时时间（秒）。
                </span>
              </div>
            </el-form-item>
          </el-form>
        </el-collapse-item>

        <!-- 存储与保留 -->
        <el-collapse-item name="storage" title="存储与保留策略 Storage & Retention">
          <el-form label-width="220px">
            <el-form-item label="解析日志保留天数">
              <div class="field-row">
                <el-input-number
                  v-model="form.parsing_logs_ttl_days"
                  :min="1"
                  :max="3650"
                />
                <span class="help-text">
                  键：<code>parsing_logs_ttl_days</code>。parsing_logs 自动清理天数。
                </span>
              </div>
            </el-form-item>

            <el-form-item label="规则版本上限">
              <div class="field-row">
                <el-input-number
                  v-model="form.keep_rule_versions_max"
                  :min="1"
                  :max="1000"
                />
                <span class="help-text">
                  键：<code>keep_rule_versions_max</code>。每题保留的历史规则版本上限。
                </span>
              </div>
            </el-form-item>
          </el-form>
        </el-collapse-item>

        <!-- UI / 体验（当前版本未启用自动保存相关配置） -->
      </el-collapse>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import { ElMessage } from 'element-plus';
import http from '@/api/http';

const loading = ref(false);
const saving = ref(false);
const warningText = ref('');
const activePanels = ref(['platform', 'audit', 'parser', 'storage']);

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
  gap: 8px;
}

.field-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
}

.help-text {
  font-size: 12px;
  color: #909399;
}
</style>

