<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>用户管理</span>
          <div class="header-actions">
            <el-button size="small" :loading="loading" @click="loadUsers">刷新</el-button>
            <el-button type="primary" size="small" @click="openCreateDialog">新建用户</el-button>
          </div>
        </div>
      </template>

      <div class="toolbar">
        <el-input
          v-model="filters.username"
          placeholder="用户名"
          clearable
          style="width: 180px"
          @keyup.enter="loadUsers"
        />
        <el-input
          v-model="filters.email"
          placeholder="邮箱"
          clearable
          style="width: 220px"
          @keyup.enter="loadUsers"
        />
        <el-select
          v-model="filters.status"
          placeholder="状态"
          clearable
          style="width: 140px"
        >
          <el-option label="正常" value="active" />
          <el-option label="已停用" value="inactive" />
          <el-option label="已冻结" value="suspended" />
        </el-select>
        <el-button type="primary" @click="loadUsers">查询</el-button>
      </div>

      <div v-if="loading" class="loading-wrap">
        <el-skeleton :rows="5" animated />
      </div>
      <el-empty v-else-if="users.length === 0" description="暂无用户数据" />
      <el-table
        v-else
        :data="users"
        size="small"
        style="width: 100%; margin-top: 12px"
      >
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="username" label="用户名" width="140" />
        <el-table-column prop="real_name" label="姓名" width="140" />
        <el-table-column prop="email" label="邮箱" min-width="200" />
        <el-table-column prop="role" label="角色" width="100" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag
              :type="row.status === 'active' ? 'success' : row.status === 'inactive' ? 'info' : 'warning'"
              size="small"
            >
              {{ statusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="last_login_at" label="最后登录时间" width="180" />
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openRoleDialog(row)">
              分配角色
            </el-button>
            <el-button type="primary" link size="small" @click="openEditDialog(row)">
              编辑
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="pagination.total > 0"
        class="pagination"
        background
        layout="total, prev, pager, next, sizes"
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[10, 20, 30, 40, 50, 100]"
        :total="pagination.total"
        style="margin-top: 12px; text-align: right"
        @size-change="loadUsers"
        @current-change="loadUsers"
      />
    </el-card>

    <!-- 新建用户 -->
    <el-dialog v-model="createVisible" title="新建用户" width="480px">
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="90px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="createForm.username" placeholder="登录用户名" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="createForm.email" placeholder="邮箱（可选）" />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="createForm.real_name" placeholder="真实姓名（可选）" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input v-model="createForm.password" type="password" show-password />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="createForm.role" placeholder="选择角色">
            <el-option label="管理员" value="admin" />
            <el-option label="教师" value="teacher" />
            <el-option label="学生" value="student" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="createSubmitting" @click="submitCreate">
          确认创建
        </el-button>
      </template>
    </el-dialog>

    <!-- 编辑用户 -->
    <el-dialog v-model="editVisible" title="编辑用户" width="480px">
      <el-form ref="editFormRef" :model="editForm" label-width="90px">
        <el-form-item label="用户名">
          <el-input v-model="editForm.username" disabled />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="editForm.email" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="editForm.real_name" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="editForm.status">
            <el-option label="正常" value="active" />
            <el-option label="已停用" value="inactive" />
            <el-option label="已冻结" value="suspended" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="editSubmitting" @click="submitEdit">
          保存
        </el-button>
      </template>
    </el-dialog>

    <!-- 角色分配 -->
    <el-dialog v-model="roleVisible" title="分配角色" width="360px">
      <div v-if="currentUserRow">
        <p class="muted">
          当前用户：{{ currentUserRow.username }}（当前角色：{{ currentUserRow.role || '—' }}）
        </p>
        <el-select v-model="roleForm.role" placeholder="选择角色" style="width: 220px">
          <el-option label="管理员" value="admin" />
          <el-option label="教师" value="teacher" />
          <el-option label="学生" value="student" />
        </el-select>
        <p class="muted" style="margin-top: 8px">
          提示：不能将自己修改为非管理员角色。
        </p>
      </div>
      <template #footer>
        <el-button @click="roleVisible = false">取消</el-button>
        <el-button type="primary" :loading="roleSubmitting" @click="submitRole">
          保存角色
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue';
import { ElMessage } from 'element-plus';
import { listUsers, createUser, updateUser, updateUserRole } from '@/api/user';

const loading = ref(false);
const users = ref([]);
const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
});

const filters = reactive({
  username: '',
  email: '',
  status: '',
});

function statusText(status) {
  if (status === 'active') return '正常';
  if (status === 'inactive') return '已停用';
  if (status === 'suspended') return '已冻结';
  return status || '—';
}

async function loadUsers() {
  try {
    loading.value = true;
    const resp = await listUsers({
      username: filters.username || undefined,
      email: filters.email || undefined,
      status: filters.status || undefined,
      page: pagination.page,
      page_size: pagination.pageSize,
    });
    if (resp.data?.success) {
      const d = resp.data.data || {};
      users.value = d.items || [];
      pagination.total = d.total || 0;
    } else {
      users.value = [];
      pagination.total = 0;
      ElMessage.error(resp.data?.message || '获取用户列表失败');
    }
  } catch (err) {
    console.error(err);
    users.value = [];
    pagination.total = 0;
    ElMessage.error('加载失败，接口可能未就绪');
  } finally {
    loading.value = false;
  }
}

// 新建用户
const createVisible = ref(false);
const createSubmitting = ref(false);
const createFormRef = ref(null);
const createForm = reactive({
  username: '',
  email: '',
  real_name: '',
  password: '',
  role: 'teacher',
});
const createRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入初始密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
  ],
};

function openCreateDialog() {
  createForm.username = '';
  createForm.email = '';
  createForm.real_name = '';
  createForm.password = '';
  createForm.role = 'teacher';
  createVisible.value = true;
}

async function submitCreate() {
  if (!createFormRef.value) return;
  await createFormRef.value.validate(async (valid) => {
    if (!valid) return;
    try {
      createSubmitting.value = true;
      const resp = await createUser({
        username: createForm.username,
        email: createForm.email || null,
        real_name: createForm.real_name || null,
        password: createForm.password,
        role: createForm.role,
      });
      if (resp.data?.success) {
        ElMessage.success('创建成功');
        createVisible.value = false;
        await loadUsers();
      } else {
        ElMessage.error(resp.data?.message || '创建失败');
      }
    } catch (err) {
      console.error(err);
      ElMessage.error('创建失败，接口可能未就绪');
    } finally {
      createSubmitting.value = false;
    }
  });
}

// 编辑用户
const editVisible = ref(false);
const editSubmitting = ref(false);
const editFormRef = ref(null);
const editForm = reactive({
  id: null,
  username: '',
  email: '',
  real_name: '',
  status: 'active',
});

function openEditDialog(row) {
  editForm.id = row.id;
  editForm.username = row.username;
  editForm.email = row.email;
  editForm.real_name = row.real_name;
  editForm.status = row.status || 'active';
  editVisible.value = true;
}

async function submitEdit() {
  if (!editForm.id) return;
  try {
    editSubmitting.value = true;
    const resp = await updateUser(editForm.id, {
      email: editForm.email || null,
      real_name: editForm.real_name || null,
      status: editForm.status,
    });
    if (resp.data?.success) {
      ElMessage.success('已保存');
      editVisible.value = false;
      await loadUsers();
    } else {
      ElMessage.error(resp.data?.message || '保存失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('保存失败，接口可能未就绪');
  } finally {
    editSubmitting.value = false;
  }
}

// 角色分配
const roleVisible = ref(false);
const roleSubmitting = ref(false);
const currentUserRow = ref(null);
const roleForm = reactive({
  role: '',
});

function openRoleDialog(row) {
  currentUserRow.value = row;
  roleForm.role = row.role || 'teacher';
  roleVisible.value = true;
}

async function submitRole() {
  if (!currentUserRow.value?.id) return;
  try {
    roleSubmitting.value = true;
    const resp = await updateUserRole(currentUserRow.value.id, {
      role: roleForm.role,
    });
    if (resp.data?.success) {
      ElMessage.success('角色已更新');
      roleVisible.value = false;
      await loadUsers();
    } else {
      ElMessage.error(resp.data?.message || '更新失败');
    }
  } catch (err) {
    console.error(err);
    ElMessage.error('更新失败，接口可能未就绪');
  } finally {
    roleSubmitting.value = false;
  }
}

onMounted(() => {
  loadUsers();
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

.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
}

.loading-wrap {
  padding: 16px 0;
}

.muted {
  font-size: 13px;
  color: #909399;
}
</style>

