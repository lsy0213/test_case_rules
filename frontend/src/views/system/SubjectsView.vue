<template>
  <div class="app-container subjects-page">
    <div class="subjects-header">
      <div class="subjects-header__title">
        <h2 class="subjects-header__h2">
          学科管理
          <el-tag v-if="subjects.length > 0" size="small" effect="light" class="subjects-header__count">
            共 {{ subjects.length }} 个学科
          </el-tag>
        </h2>
        <p class="subjects-header__sub">
          管理学科及其负责人。仅系统管理员可创建/删除学科；课程负责人可在被授权的学科下管理章节、题目。
        </p>
      </div>
      <div class="subjects-header__actions" v-if="isAdmin">
        <el-button type="primary" :icon="Plus" @click="openCreateDialog">新建学科</el-button>
      </div>
    </div>

    <div class="neon-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <el-skeleton v-if="loading" :rows="5" animated />
        <el-empty v-else-if="subjects.length === 0" description="暂无学科" />
        <el-table v-else :data="subjects" size="default">
          <el-table-column prop="id" label="ID" width="70" align="center" />
          <el-table-column prop="name" label="学科名称" min-width="180" />
          <el-table-column prop="code" label="代号" width="120" />
          <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
          <el-table-column label="负责人" min-width="200">
            <template #default="{ row }">
              <span v-if="!row.leads || row.leads.length === 0" class="muted">暂无</span>
              <el-tag
                v-for="lead in row.leads || []"
                :key="lead.user_id"
                size="small"
                effect="light"
                class="lead-tag"
                round
              >
                {{ lead.username }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="170" />
          <el-table-column label="操作" width="280" fixed="right" align="center">
            <template #default="{ row }">
              <el-button type="primary" link size="small" @click="openLeadsDialog(row)">
                负责人
              </el-button>
              <el-button v-if="isAdmin" type="primary" link size="small" @click="openEditDialog(row)">
                编辑
              </el-button>
              <el-button v-if="isAdmin" type="danger" link size="small" @click="onDelete(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <!-- 新建 / 编辑 学科 -->
    <el-dialog v-model="formVisible" :title="formMode === 'create' ? '新建学科' : '编辑学科'" width="480px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" maxlength="100" placeholder="例如：数据结构" />
        </el-form-item>
        <el-form-item label="代号" prop="code">
          <el-input v-model="form.code" maxlength="50" placeholder="可选，例如 DS / OS" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model="form.description" type="textarea" :rows="3" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="formSubmitting" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 学科负责人 -->
    <el-dialog v-model="leadsVisible" :title="`管理负责人 - ${leadsCurrent?.name || ''}`" width="560px">
      <div v-if="leadsCurrent" class="leads-dialog">
        <div class="leads-dialog__list">
          <div v-if="leadsList.length === 0" class="muted">暂无负责人</div>
          <el-tag
            v-for="lead in leadsList"
            :key="lead.user_id"
            size="default"
            class="leads-dialog__tag"
            :closable="isAdmin"
            @close="revokeLead(lead)"
          >
            {{ lead.username }}<span v-if="lead.real_name"> ({{ lead.real_name }})</span>
          </el-tag>
        </div>
        <div v-if="isAdmin" class="leads-dialog__add">
          <el-select
            v-model="newLeadUserId"
            filterable
            placeholder="搜索用户名 / 姓名"
            class="leads-dialog__select"
          >
            <el-option
              v-for="u in candidateUsers"
              :key="u.id"
              :label="`${u.username} (${u.real_name || u.role || ''})`"
              :value="u.id"
            />
          </el-select>
          <el-button type="primary" :loading="leadSubmitting" @click="grantLead">添加</el-button>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Plus } from '@element-plus/icons-vue';
import {
  listSubjects, createSubject, updateSubject, deleteSubject,
  listSubjectLeads, grantSubjectLead, revokeSubjectLead,
} from '@/api/problem-meta';
import { listUsers } from '@/api/user';

const subjects = ref([]);
const loading = ref(false);
const currentUser = ref(null);
const isAdmin = computed(() => currentUser.value?.role === 'admin');

const formVisible = ref(false);
const formMode = ref('create');
const formSubmitting = ref(false);
const formRef = ref(null);
const form = reactive({ id: null, name: '', code: '', description: '' });
const rules = {
  name: [{ required: true, message: '请输入学科名称', trigger: 'blur' }],
};

const leadsVisible = ref(false);
const leadsCurrent = ref(null);
const leadsList = ref([]);
const leadSubmitting = ref(false);
const newLeadUserId = ref(null);
const candidateUsers = ref([]);

function loadUser() {
  try {
    const u = localStorage.getItem('auth_user');
    currentUser.value = u ? JSON.parse(u) : null;
  } catch {
    currentUser.value = null;
  }
}

async function loadSubjects() {
  try {
    loading.value = true;
    const resp = await listSubjects();
    if (resp.data?.success) {
      subjects.value = resp.data.data || [];
    } else {
      ElMessage.error(resp.data?.message || '加载学科失败');
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '加载失败');
  } finally {
    loading.value = false;
  }
}

function openCreateDialog() {
  formMode.value = 'create';
  Object.assign(form, { id: null, name: '', code: '', description: '' });
  formVisible.value = true;
}

function openEditDialog(row) {
  formMode.value = 'edit';
  Object.assign(form, {
    id: row.id, name: row.name, code: row.code || '', description: row.description || '',
  });
  formVisible.value = true;
}

async function submitForm() {
  if (!formRef.value) return;
  await formRef.value.validate(async (valid) => {
    if (!valid) return;
    try {
      formSubmitting.value = true;
      const payload = {
        name: form.name.trim(),
        code: form.code?.trim() || null,
        description: form.description?.trim() || null,
      };
      if (formMode.value === 'create') {
        const resp = await createSubject(payload);
        if (!resp.data?.success) throw new Error(resp.data?.message || '创建失败');
        ElMessage.success('学科已创建');
      } else {
        const resp = await updateSubject(form.id, payload);
        if (!resp.data?.success) throw new Error(resp.data?.message || '更新失败');
        ElMessage.success('学科已更新');
      }
      formVisible.value = false;
      await loadSubjects();
    } catch (e) {
      ElMessage.error(e?.response?.data?.message || e.message || '操作失败');
    } finally {
      formSubmitting.value = false;
    }
  });
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(`确定要删除学科「${row.name}」吗？删除后该学科下章节将无所属。`, '删除学科', {
      type: 'warning',
    });
  } catch {
    return;
  }
  try {
    const resp = await deleteSubject(row.id);
    if (!resp.data?.success) throw new Error(resp.data?.message || '删除失败');
    ElMessage.success('学科已删除');
    await loadSubjects();
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '删除失败');
  }
}

async function openLeadsDialog(row) {
  leadsCurrent.value = row;
  leadsVisible.value = true;
  newLeadUserId.value = null;
  await Promise.all([loadLeads(row.id), loadCandidateUsers()]);
}

async function loadLeads(subjectId) {
  try {
    const resp = await listSubjectLeads(subjectId);
    if (resp.data?.success) {
      leadsList.value = resp.data.data || [];
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '加载负责人失败');
  }
}

async function loadCandidateUsers() {
  try {
    const resp = await listUsers({ page: 1, page_size: 200 });
    if (resp.data?.success) {
      const all = resp.data.data?.items || resp.data.data || [];
      // 课程负责人候选：仅展示 role 为 course_lead 或 admin 的用户
      candidateUsers.value = (all || []).filter((u) => ['course_lead', 'admin'].includes(u.role));
    }
  } catch (e) {
    candidateUsers.value = [];
  }
}

async function grantLead() {
  if (!leadsCurrent.value || !newLeadUserId.value) {
    ElMessage.warning('请选择用户');
    return;
  }
  try {
    leadSubmitting.value = true;
    const resp = await grantSubjectLead(leadsCurrent.value.id, newLeadUserId.value);
    if (!resp.data?.success) throw new Error(resp.data?.message || '授予失败');
    ElMessage.success('已添加负责人');
    newLeadUserId.value = null;
    await loadLeads(leadsCurrent.value.id);
    await loadSubjects();
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '操作失败');
  } finally {
    leadSubmitting.value = false;
  }
}

async function revokeLead(lead) {
  if (!leadsCurrent.value) return;
  try {
    await ElMessageBox.confirm(`确定移除负责人「${lead.username}」？`, '移除负责人', { type: 'warning' });
  } catch {
    return;
  }
  try {
    const resp = await revokeSubjectLead(leadsCurrent.value.id, lead.user_id);
    if (!resp.data?.success) throw new Error(resp.data?.message || '移除失败');
    ElMessage.success('已移除');
    await loadLeads(leadsCurrent.value.id);
    await loadSubjects();
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '操作失败');
  }
}

onMounted(() => {
  loadUser();
  loadSubjects();
});
</script>

<style lang="scss" scoped>
.subjects-page {
  padding: 16px 24px;
}

.subjects-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;

  &__h2 {
    margin: 0 0 4px 0;
    font-size: 20px;
    display: flex;
    align-items: center;
    gap: 8px;
  }

  &__sub {
    color: #909399;
    margin: 0;
    font-size: 13px;
  }
}

.muted {
  color: #909399;
}

.lead-tag {
  margin-right: 6px;
}

.leads-dialog {
  display: flex;
  flex-direction: column;
  gap: 16px;

  &__list {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    min-height: 32px;
  }

  &__tag {
    margin-right: 4px;
  }

  &__add {
    display: flex;
    gap: 8px;
  }

  &__select {
    flex: 1;
  }
}
</style>
