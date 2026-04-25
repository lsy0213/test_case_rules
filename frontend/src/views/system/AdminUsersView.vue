<template>
  <div class="app-container admin-users-page">
    <!-- 页头 -->
    <div class="admin-users-header">
      <div class="admin-users-header__title">
        <h2 class="admin-users-header__h2">
          用户管理
          <el-tag
            v-if="pagination.total > 0"
            size="small"
            effect="light"
            class="admin-users-header__count"
          >
            共 {{ pagination.total }} 人
          </el-tag>
        </h2>
        <p class="admin-users-header__sub">
          管理平台账号、分配角色与状态，支持按用户名 / 邮箱 / 状态筛选
        </p>
      </div>
    </div>

    <!-- 筛选条 -->
    <div class="neon-card neon-card--admin">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--admin admin-users-toolbar">
        <el-input
          v-model="filters.username"
          placeholder="用户名"
          clearable
          :prefix-icon="User"
          class="admin-users-toolbar__input"
          @keyup.enter="onSearch"
        />
        <el-input
          v-model="filters.email"
          placeholder="邮箱"
          clearable
          :prefix-icon="Message"
          class="admin-users-toolbar__input admin-users-toolbar__input--wide"
          @keyup.enter="onSearch"
        />
        <el-select
          v-model="filters.status"
          placeholder="状态"
          clearable
          class="admin-users-toolbar__select"
        >
          <el-option label="正常" value="active" />
          <el-option label="已停用" value="inactive" />
          <el-option label="已冻结" value="suspended" />
        </el-select>
        <div class="admin-users-toolbar__actions">
          <el-button plain @click="onReset">重置</el-button>
          <el-button type="primary" :loading="loading" @click="onSearch">查询</el-button>
          <el-button type="primary" plain @click="openCreateDialog">新建用户</el-button>
        </div>
      </div>
    </div>

    <!-- 表格 -->
    <div class="neon-card neon-card--admin admin-users-table-card">
      <div class="neon-card__border" aria-hidden="true" />
      <div class="neon-card__surface neon-card__surface--admin">
        <div v-if="loading" class="admin-users-loading">
          <el-skeleton :rows="6" animated />
        </div>
        <el-empty v-else-if="users.length === 0" description="暂无用户数据" />
        <template v-else>
          <el-table
            :data="users"
            size="default"
            class="admin-users-table"
            row-class-name="admin-users-row"
          >
            <el-table-column prop="id" label="ID" width="70" align="center" />
            <el-table-column label="用户" min-width="160">
              <template #default="{ row }">
                <div class="admin-users-identity">
                  <span class="admin-users-identity__name">
                    {{ row.username || '—' }}
                  </span>
                  <span
                    v-if="row.real_name"
                    class="admin-users-identity__real"
                  >
                    {{ row.real_name }}
                  </span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="email" label="邮箱" min-width="200">
              <template #default="{ row }">
                <span v-if="row.email" class="admin-users-email">{{ row.email }}</span>
                <span v-else class="admin-users-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="角色" width="110">
              <template #default="{ row }">
                <el-tag
                  :type="roleTagType(row.role)"
                  size="small"
                  effect="light"
                  round
                >
                  {{ roleText(row.role) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <span class="admin-users-status">
                  <span
                    class="admin-users-status__dot"
                    :class="'admin-users-status__dot--' + (row.status || 'active')"
                  />
                  {{ statusText(row.status) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="last_login_at" label="最后登录" width="170">
              <template #default="{ row }">
                <span class="admin-users-time">{{ row.last_login_at || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="创建时间" width="170">
              <template #default="{ row }">
                <span class="admin-users-time">{{ row.created_at || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="170" fixed="right" align="center">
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
            class="admin-users-pagination"
            background
            layout="total, prev, pager, next, sizes"
            v-model:current-page="pagination.page"
            v-model:page-size="pagination.pageSize"
            :page-sizes="[10, 20, 30, 40, 50, 100]"
            :total="pagination.total"
            @size-change="loadUsers"
            @current-change="loadUsers"
          />
        </template>
      </div>
    </div>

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
            <el-option label="课程负责人" value="course_lead" />
            <el-option label="普通老师" value="teacher" />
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
    <el-dialog v-model="roleVisible" title="分配角色" width="400px">
      <div v-if="currentUserRow" class="admin-users-role-dialog">
        <div class="admin-users-role-dialog__user">
          <div class="admin-users-role-dialog__name">
            {{ currentUserRow.username }}
          </div>
          <div class="admin-users-role-dialog__hint">
            当前角色：
            <el-tag :type="roleTagType(currentUserRow.role)" size="small" effect="light" round>
              {{ roleText(currentUserRow.role) }}
            </el-tag>
          </div>
        </div>
        <el-select v-model="roleForm.role" placeholder="选择角色" class="admin-users-role-dialog__select">
          <el-option label="管理员" value="admin" />
          <el-option label="课程负责人" value="course_lead" />
          <el-option label="普通老师" value="teacher" />
        </el-select>
        <p class="admin-users-role-dialog__warn">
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
import { User, Message } from '@element-plus/icons-vue';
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

function roleText(role) {
  if (role === 'admin') return '管理员';
  if (role === 'course_lead') return '课程负责人';
  if (role === 'teacher') return '普通老师';
  return role || '—';
}

function roleTagType(role) {
  if (role === 'admin') return 'danger';
  if (role === 'course_lead') return 'warning';
  if (role === 'teacher') return 'primary';
  return 'info';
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
    ElMessage.error(err.response?.data?.message || '加载用户列表失败');
  } finally {
    loading.value = false;
  }
}

function onSearch() {
  pagination.page = 1;
  loadUsers();
}

function onReset() {
  filters.username = '';
  filters.email = '';
  filters.status = '';
  pagination.page = 1;
  loadUsers();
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
      ElMessage.error(err.response?.data?.message || '创建用户失败');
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
    ElMessage.error(err.response?.data?.message || '保存用户信息失败');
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
    ElMessage.error(err.response?.data?.message || '更新用户角色失败');
  } finally {
    roleSubmitting.value = false;
  }
}

onMounted(() => {
  loadUsers();
});
</script>

<style lang="scss" scoped>
.admin-users-page {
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
.admin-users-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 4px 6px 16px;
  flex-wrap: wrap;
}

.admin-users-header__title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.admin-users-header__h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 20px;
  font-weight: 700;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.admin-users-header__count {
  font-weight: 500;
  border-color: rgba(120, 170, 242, 0.35);
  color: #5d90e0;
  background: rgba(195, 220, 248, 0.25);
}

.admin-users-header__sub {
  margin: 0;
  font-size: 13px;
  color: #7a869a;
  line-height: 1.5;
}

/* ========== 磨砂玻璃卡 ========== */
.neon-card--admin {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.08));
}

.neon-card--admin + .neon-card--admin {
  margin-top: 16px;
}

.neon-card--admin .neon-card__border {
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

.neon-card__surface--admin {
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
.admin-users-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  padding: 14px 16px;
}

.admin-users-toolbar__input {
  width: 180px;
}
.admin-users-toolbar__input--wide {
  width: 220px;
}
.admin-users-toolbar__select {
  width: 140px;
}
.admin-users-toolbar__actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

/* ========== 表格卡 ========== */
.admin-users-table-card .neon-card__surface--admin {
  padding: 4px 6px 6px;
}

.admin-users-loading {
  padding: 24px 20px;
}

/* ========== 表格 ========== */
.admin-users-table {
  background: transparent;
}

.admin-users-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.admin-users-table :deep(th.el-table__cell) {
  background: transparent !important;
  color: #5f6b7a;
  font-weight: 600;
  font-size: 12px;
  letter-spacing: 0.4px;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(120, 170, 242, 0.18);
}

.admin-users-table :deep(td.el-table__cell) {
  background: transparent !important;
  border-bottom: 1px dashed rgba(120, 170, 242, 0.12);
}

.admin-users-table :deep(.el-table__row:hover > td.el-table__cell),
.admin-users-table :deep(.el-table__row.hover-row > td.el-table__cell) {
  background: rgba(195, 220, 248, 0.18) !important;
}

.admin-users-table :deep(.el-table__body-wrapper) {
  background: transparent;
}

/* ========== 用户单元（用户名 + 姓名） ========== */
.admin-users-identity {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.admin-users-identity__name {
  font-size: 14px;
  font-weight: 600;
  color: #1f2937;
  line-height: 1.3;
}

.admin-users-identity__real {
  font-size: 11px;
  color: #97a3b7;
}

/* ========== 其他字段 ========== */
.admin-users-email {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 13px;
  color: #5f6b7a;
}

.admin-users-time {
  font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;
  color: #7a869a;
}

.admin-users-muted {
  color: #c3cdd9;
}

/* ========== 状态圆点 ========== */
.admin-users-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #5f6b7a;
}

.admin-users-status__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.7);
}

.admin-users-status__dot--active {
  background: #52c4a0;
  box-shadow: 0 0 0 3px rgba(82, 196, 160, 0.18);
}
.admin-users-status__dot--inactive {
  background: #b1bbca;
  box-shadow: 0 0 0 3px rgba(177, 187, 202, 0.2);
}
.admin-users-status__dot--suspended {
  background: #f5b894;
  box-shadow: 0 0 0 3px rgba(245, 184, 148, 0.24);
}

/* ========== 分页 ========== */
.admin-users-pagination {
  display: flex;
  justify-content: flex-end;
  padding: 14px 16px 10px;
}

/* ========== 角色分配对话框 ========== */
.admin-users-role-dialog__user {
  padding: 10px 14px;
  background: rgba(195, 220, 248, 0.2);
  border-radius: 10px;
  margin-bottom: 14px;
}

.admin-users-role-dialog__name {
  font-size: 15px;
  font-weight: 700;
  color: #1f2937;
  line-height: 1.3;
}

.admin-users-role-dialog__hint {
  margin-top: 4px;
  font-size: 12px;
  color: #7a869a;
  display: flex;
  align-items: center;
  gap: 6px;
}

.admin-users-role-dialog__select {
  width: 100%;
}

.admin-users-role-dialog__warn {
  margin: 10px 0 0;
  font-size: 12px;
  color: #97a3b7;
  line-height: 1.6;
}

/* ========== 响应式 ========== */
@media (max-width: 768px) {
  .admin-users-toolbar__input,
  .admin-users-toolbar__input--wide,
  .admin-users-toolbar__select {
    width: 100%;
  }
  .admin-users-toolbar__actions {
    margin-left: 0;
    width: 100%;
    justify-content: flex-end;
    flex-wrap: wrap;
  }
}
</style>
