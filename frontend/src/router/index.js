import { createRouter, createWebHistory } from 'vue-router';
import Layout from '@/layout/index.vue';
import HomeView from '@/views/HomeView.vue';
import DashboardBoardView from '@/views/dashboard/DashboardBoardView.vue';
import ProblemsView from '@/views/ProblemsView.vue';
import LoginView from '@/views/LoginView.vue';

// 题目与规则
import ProblemParseView from '@/views/problem/ProblemParseView.vue';
import MyDraftsView from '@/views/problem/MyDraftsView.vue';
import ProblemBatchImportView from '@/views/problem/ProblemBatchImportView.vue';
// 规则模板
import TemplatesView from '@/views/template/TemplatesView.vue';
import TemplateCreateView from '@/views/template/TemplateCreateView.vue';
import TemplateDetailView from '@/views/template/TemplateDetailView.vue';
// 规则校验
import ValidationListView from '@/views/validation/ValidationListView.vue';
import ValidationReportView from '@/views/validation/ValidationReportView.vue';
// 版本与导出
import VersionsView from '@/views/version/VersionsView.vue';
import ExportHistoryView from '@/views/export/ExportHistoryView.vue';
// 系统
import OperationLogsView from '@/views/system/OperationLogsView.vue';
import ProfileView from '@/views/system/ProfileView.vue';
import HelpView from '@/views/system/HelpView.vue';
import SystemConfigsView from '@/views/system/SystemConfigsView.vue';
import AdminUsersView from '@/views/system/AdminUsersView.vue';
import SubjectsView from '@/views/system/SubjectsView.vue';
import ChaptersView from '@/views/system/ChaptersView.vue';

const routes = [
  {
    path: '/login',
    name: 'login',
    component: LoginView,
    meta: { title: '登录', noAuth: true },
  },
  {
    path: '/',
    component: Layout,
    redirect: '/',
    children: [
      {
        path: '',
        name: 'home',
        component: HomeView,
        meta: { title: '首页', icon: 'HomeFilled' },
      },
      {
        path: 'dashboard/board',
        name: 'dashboardBoard',
        component: DashboardBoardView,
        meta: { title: '统计看板' },
      },
      // ---------- 题目与规则 ----------
      {
        path: 'problems',
        name: 'problems',
        component: ProblemsView,
        meta: { title: '题目列表' },
      },
      {
        path: 'problems/drafts',
        name: 'myDrafts',
        component: MyDraftsView,
        meta: { title: '我的草稿' },
      },
      {
        path: 'problems/parse',
        name: 'problemParse',
        component: ProblemBatchImportView,
        meta: { title: '批量解析新题' },
      },
      {
        path: 'problems/:id',
        name: 'problemDetail',
        component: () => import('@/views/problem/ProblemDetailView.vue'),
        meta: { title: '规则详情' },
      },
      // ---------- 规则模板 ----------
      {
        path: 'templates',
        name: 'templates',
        component: TemplatesView,
        meta: { title: '模板库' },
      },
      {
        path: 'templates/create',
        name: 'templateCreate',
        component: TemplateCreateView,
        meta: { title: '新建模板' },
      },
      {
        path: 'templates/:id',
        name: 'templateDetail',
        component: TemplateDetailView,
        meta: { title: '模板详情' },
      },
      {
        path: 'templates/:id/edit',
        name: 'templateEdit',
        component: TemplateCreateView,
        meta: { title: '编辑模板' },
      },
      // ---------- 规则校验 ----------
      {
        path: 'validation',
        name: 'validation',
        component: ValidationListView,
        meta: { title: '校验记录' },
      },
      {
        path: 'validation/:id',
        name: 'validationReport',
        component: ValidationReportView,
        meta: { title: '校验报告' },
      },
      // ---------- 版本与导出 ----------
      {
        path: 'versions',
        name: 'versions',
        component: VersionsView,
        meta: { title: '版本历史' },
      },
      {
        path: 'exports',
        name: 'exports',
        component: ExportHistoryView,
        meta: { title: '导出记录' },
      },
      // ---------- 系统 ----------
      {
        path: 'system/logs',
        name: 'operationLogs',
        component: OperationLogsView,
        meta: { title: '操作日志' },
      },
      {
        path: 'system/users',
        name: 'adminUsers',
        component: AdminUsersView,
        meta: { title: '用户管理' },
      },
      {
        path: 'system/subjects',
        name: 'subjects',
        component: SubjectsView,
        meta: { title: '学科管理' },
      },
      {
        path: 'system/chapters',
        name: 'chapters',
        component: ChaptersView,
        meta: { title: '章节 / 知识点' },
      },
      {
        path: 'system/configs',
        name: 'systemConfigs',
        component: SystemConfigsView,
        meta: { title: '系统配置' },
      },
      {
        path: 'system/profile',
        name: 'profile',
        component: ProfileView,
        meta: { title: '个人中心' },
      },
      {
        path: 'system/help',
        name: 'help',
        component: HelpView,
        meta: { title: '使用说明' },
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to, from, next) => {
  const noAuth = to.meta?.noAuth;
  const token = localStorage.getItem('auth_token');
  if (!token && !noAuth) {
    return next({ name: 'login', query: { redirect: to.fullPath } });
  }
  next();
});

export default router;
