<template>
  <div class="app-container chapters-page">
    <div class="chapters-header">
      <div class="chapters-header__title">
        <h2 class="chapters-header__h2">
          章节 / 知识点管理
          <el-tag v-if="chapters.length > 0" size="small" effect="light" class="chapters-header__count">
            共 {{ chapters.length }} 个
          </el-tag>
        </h2>
        <p class="chapters-header__sub">
          维护学科下的章节与知识点（树结构）。系统管理员可管理任意学科；课程负责人仅可管理被授权的学科。
        </p>
      </div>
      <div class="chapters-header__actions">
        <el-button type="primary" :icon="Plus" :disabled="!canManageCurrentSubject" @click="openCreateDialog(null)">
          新建顶级章节
        </el-button>
      </div>
    </div>

    <div class="neon-card neon-card--toolbar">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface chapters-toolbar">
        <span class="chapters-toolbar__label">学科：</span>
        <el-select
          v-model="subjectId"
          placeholder="选择学科"
          class="chapters-toolbar__select"
          :loading="subjectsLoading"
          @change="loadChapters"
        >
          <el-option
            v-for="s in subjects"
            :key="s.id"
            :label="s.name + (s.code ? `（${s.code}）` : '')"
            :value="s.id"
          />
        </el-select>
        <el-button plain @click="loadChapters">刷新</el-button>
      </div>
    </div>

    <div class="neon-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface">
        <el-skeleton v-if="loading" :rows="5" animated />
        <el-empty v-else-if="chapters.length === 0" description="该学科下暂无章节" />
        <el-table v-else :data="chapterTree" row-key="id" default-expand-all size="default">
          <el-table-column prop="name" label="名称" min-width="240" />
          <el-table-column prop="code" label="代号" width="120" />
          <el-table-column prop="path" label="路径" min-width="220" show-overflow-tooltip />
          <el-table-column prop="level" label="层级" width="80" align="center" />
          <el-table-column prop="created_at" label="创建时间" width="170" />
          <el-table-column label="操作" width="280" fixed="right" align="center">
            <template #default="{ row }">
              <el-button
                type="primary"
                link
                size="small"
                :disabled="!canManageCurrentSubject"
                @click="openCreateDialog(row)"
              >
                新增子章节
              </el-button>
              <el-button
                type="primary"
                link
                size="small"
                :disabled="!canManageCurrentSubject"
                @click="openEditDialog(row)"
              >
                编辑
              </el-button>
              <el-button
                type="danger"
                link
                size="small"
                :disabled="!canManageCurrentSubject"
                @click="onDelete(row)"
              >
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <el-dialog v-model="formVisible" :title="formTitle" width="480px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="父章节">
          <span v-if="!form.parent_id" class="muted">（顶级章节）</span>
          <span v-else>{{ parentLabel(form.parent_id) }}</span>
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" maxlength="100" placeholder="例如：第一章 数组" />
        </el-form-item>
        <el-form-item label="代号" prop="code">
          <el-input v-model="form.code" maxlength="50" placeholder="可选" />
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
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Plus } from '@element-plus/icons-vue';
import {
  listSubjects, listChapters, createChapter, updateChapter, deleteChapter,
  listMyLeadSubjects,
} from '@/api/problem-meta';

const subjects = ref([]);
const subjectsLoading = ref(false);
const subjectId = ref(null);
const chapters = ref([]);
const loading = ref(false);

const currentUser = ref(null);
const isAdmin = computed(() => currentUser.value?.role === 'admin');
const isCourseLead = computed(() => currentUser.value?.role === 'course_lead');

// 我可管理的学科 id 集合（admin=全部 active；course_lead=被授权；teacher=空）
const myLeadSubjectIds = ref([]);

const canManageCurrentSubject = computed(() => {
  if (!subjectId.value) return false;
  if (isAdmin.value) return true;
  if (isCourseLead.value) {
    return myLeadSubjectIds.value.includes(Number(subjectId.value));
  }
  return false;
});

const formVisible = ref(false);
const formMode = ref('create');
const formSubmitting = ref(false);
const formRef = ref(null);
const form = reactive({ id: null, parent_id: null, name: '', code: '', description: '' });
const formTitle = computed(() => (formMode.value === 'create' ? '新建章节' : '编辑章节'));
const rules = {
  name: [{ required: true, message: '请输入章节名称', trigger: 'blur' }],
};

const chapterMap = computed(() => {
  const map = new Map();
  for (const c of chapters.value) map.set(c.id, c);
  return map;
});

const chapterTree = computed(() => {
  const byParent = new Map();
  for (const c of chapters.value) {
    const key = c.parent_id || 0;
    if (!byParent.has(key)) byParent.set(key, []);
    byParent.get(key).push({ ...c });
  }
  const build = (pid) => {
    const list = byParent.get(pid) || [];
    return list.map((c) => {
      const children = build(c.id);
      if (children.length > 0) c.children = children;
      return c;
    });
  };
  return build(0);
});

function parentLabel(pid) {
  const c = chapterMap.value.get(pid);
  return c ? c.name : `#${pid}`;
}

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
    subjectsLoading.value = true;
    const resp = await listSubjects();
    if (resp.data?.success) {
      subjects.value = resp.data.data || [];
      if (!subjectId.value && subjects.value.length > 0) {
        subjectId.value = subjects.value[0].id;
        await loadChapters();
      }
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '加载学科失败');
  } finally {
    subjectsLoading.value = false;
  }
}

async function loadChapters() {
  if (!subjectId.value) {
    chapters.value = [];
    return;
  }
  try {
    loading.value = true;
    const resp = await listChapters({ subject_id: subjectId.value });
    if (resp.data?.success) {
      chapters.value = resp.data.data || [];
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '加载章节失败');
  } finally {
    loading.value = false;
  }
}

function openCreateDialog(parent) {
  if (!subjectId.value) {
    ElMessage.warning('请先选择学科');
    return;
  }
  formMode.value = 'create';
  Object.assign(form, {
    id: null,
    parent_id: parent ? parent.id : null,
    name: '',
    code: '',
    description: '',
  });
  formVisible.value = true;
}

function openEditDialog(row) {
  formMode.value = 'edit';
  Object.assign(form, {
    id: row.id,
    parent_id: row.parent_id || null,
    name: row.name,
    code: row.code || '',
    description: row.description || '',
  });
  formVisible.value = true;
}

async function submitForm() {
  if (!formRef.value) return;
  await formRef.value.validate(async (valid) => {
    if (!valid) return;
    try {
      formSubmitting.value = true;
      if (formMode.value === 'create') {
        const payload = {
          subject_id: subjectId.value,
          parent_id: form.parent_id,
          name: form.name.trim(),
          code: form.code?.trim() || null,
          description: form.description?.trim() || null,
        };
        const resp = await createChapter(payload);
        if (!resp.data?.success) throw new Error(resp.data?.message || '创建失败');
        ElMessage.success('章节已创建');
      } else {
        const payload = {
          name: form.name.trim(),
          code: form.code?.trim() || null,
          description: form.description?.trim() || null,
        };
        const resp = await updateChapter(form.id, payload);
        if (!resp.data?.success) throw new Error(resp.data?.message || '更新失败');
        ElMessage.success('章节已更新');
      }
      formVisible.value = false;
      await loadChapters();
    } catch (e) {
      ElMessage.error(e?.response?.data?.message || e.message || '操作失败');
    } finally {
      formSubmitting.value = false;
    }
  });
}

async function onDelete(row) {
  try {
    await ElMessageBox.confirm(`确定要删除章节「${row.name}」吗？`, '删除章节', { type: 'warning' });
  } catch {
    return;
  }
  try {
    const resp = await deleteChapter(row.id);
    if (!resp.data?.success) throw new Error(resp.data?.message || '删除失败');
    ElMessage.success('章节已删除');
    await loadChapters();
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || e.message || '删除失败');
  }
}

async function loadMyLeadSubjects() {
  try {
    const resp = await listMyLeadSubjects();
    if (resp.data?.success) {
      myLeadSubjectIds.value = (resp.data.data?.subject_ids || []).map((x) => Number(x));
    }
  } catch {
    myLeadSubjectIds.value = [];
  }
}

onMounted(async () => {
  loadUser();
  await loadMyLeadSubjects();
  await loadSubjects();
});
</script>

<style lang="scss" scoped>
.chapters-page {
  padding: 16px 24px;
}

.chapters-header {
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

.chapters-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;

  &__label {
    color: #606266;
    font-size: 13px;
  }

  &__select {
    width: 240px;
  }
}

.muted {
  color: #909399;
}
</style>
