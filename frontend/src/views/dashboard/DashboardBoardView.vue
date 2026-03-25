<template>
  <div class="app-container">
    <!-- 顶部概览卡片（统计看板） -->
    <el-row :gutter="40" class="panel-group">
      <el-col
        v-for="card in summaryCards"
        :key="card.key"
        :xs="12"
        :sm="12"
        :lg="6"
        class="card-panel-col"
      >
        <div class="card-panel" :class="'card-panel--' + card.type">
          <div class="card-panel-icon-wrapper">
            <span class="card-panel-icon">{{ card.icon }}</span>
          </div>
          <div class="card-panel-description">
            <div class="card-panel-text">{{ card.title }}</div>
            <div class="card-panel-num">{{ card.value }}</div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 仪表盘图表区（大屏版） -->
    <div class="dashboard-editor-container">
      <!-- 第一行：校验次数趋势（近 31 天） -->
      <el-row>
        <el-col :span="24">
          <div class="chart-wrapper">
            <h4 class="chart-title">校验次数趋势（近 31 天）</h4>
            <div
              v-if="dashboardLoading"
              style="height:360px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="4" animated />
            </div>
            <div
              v-else
              ref="timeLineChartRef"
              class="chart"
              style="width:100%;height:360px"
            ></div>
          </div>
        </el-col>
      </el-row>

      <!-- 第二行：分类 / 标签 / 校验状态 三列 -->
      <el-row :gutter="32">
        <el-col :xs="24" :sm="24" :lg="8">
          <div class="chart-wrapper">
            <h4 class="chart-title">题目与分类概览</h4>
            <div
              v-if="dashboardLoading"
              style="height:320px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="3" animated />
            </div>
            <div
              v-else
              ref="categoryChartRef"
              class="chart"
              style="width:100%;height:320px"
            ></div>
          </div>
        </el-col>
        <el-col :xs="24" :sm="24" :lg="8">
          <div class="chart-wrapper">
            <h4 class="chart-title">标签与校验统计</h4>
            <div
              v-if="dashboardLoading"
              style="height:320px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="3" animated />
            </div>
            <div
              v-else
              ref="tagChartRef"
              class="chart"
              style="width:100%;height:320px"
            ></div>
          </div>
        </el-col>
        <el-col :xs="24" :sm="24" :lg="8">
          <div class="chart-wrapper">
            <h4 class="chart-title">校验状态分布</h4>
            <div
              v-if="dashboardLoading"
              style="height:320px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="3" animated />
            </div>
            <div
              v-else
              ref="validationChartRef"
              class="chart"
              style="width:100%;height:320px"
            ></div>
          </div>
        </el-col>
      </el-row>

      <!-- 第三行：校验分布（按时间段） 预留扩展位 -->
      <el-row :gutter="32">
        <el-col :xs="24" :sm="24" :lg="12">
          <div class="chart-wrapper">
            <h4 class="chart-title">校验分布（按时间段）</h4>
            <div
              v-if="dashboardLoading"
              style="height:280px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="3" animated />
            </div>
            <div
              v-else
              ref="timePieChartRef"
              class="chart"
              style="width:100%;height:280px"
            ></div>
          </div>
        </el-col>
        <el-col :xs="24" :sm="24" :lg="12">
          <div class="chart-wrapper">
            <h4 class="chart-title">校验类型分布</h4>
            <div
              v-if="dashboardLoading"
              style="height:280px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="3" animated />
            </div>
            <div
              v-else
              ref="typePieChartRef"
              class="chart"
              style="width:100%;height:280px"
            ></div>
          </div>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue';
import http from '@/api/http';
import * as echarts from 'echarts';

// 仪表盘数据
const dashboardLoading = ref(false);
const dashboard = ref({
  total_problems: 0,
  problems_by_category: [],
  top_tags: [],
  validations_by_status: [],
  validations_by_type: [],
  validations_by_date: [],
  validations_by_period: [],
  pending_validations: 0,
});

// ECharts DOM 引用
const categoryChartRef = ref(null);
const tagChartRef = ref(null);
const validationChartRef = ref(null);
const timeLineChartRef = ref(null);
const timePieChartRef = ref(null);
const typePieChartRef = ref(null);

// ECharts 实例
let categoryChart = null;
let tagChart = null;
let validationChart = null;
let timeLineChart = null;
let timePieChart = null;
let typePieChart = null;

// 顶部概览卡片
const summaryCards = computed(() => {
  const d = dashboard.value || {};
  const problemsByCategory = d.problems_by_category || [];
  const topTags = d.top_tags || [];
  const validationsByStatus = d.validations_by_status || [];
  const totalValidations = validationsByStatus.reduce(
    (sum, item) => sum + (item.cnt ?? item.count ?? 0),
    0,
  );

  return [
    { key: 'problems', title: '题目总数', value: d.total_problems ?? 0, type: 'primary', icon: '题' },
    {
      key: 'pending_problems',
      title: '待校验题目数',
      value: d.pending_validations ?? 0,
      type: 'info',
      icon: '待',
    },
    { key: 'tags', title: '标签总数', value: topTags.length, type: 'success', icon: '签' },
    { key: 'validations', title: '累计校验次数', value: totalValidations, type: 'warning', icon: '校' },
  ];
});

// eladmin 风格颜色
const CHART_COLORS = ['#40c9c6', '#36a3f7', '#f4516c', '#34bfa3', '#ffc107', '#909399'];

async function loadDashboard() {
  try {
    dashboardLoading.value = true;
    const resp = await http.get('/api/dashboard/statistics');
    if (resp.data?.success) {
      dashboard.value = resp.data.data || dashboard.value;
    }
  } catch (err) {
    console.error(err);
  } finally {
    dashboardLoading.value = false;
    await nextTick();
    renderCharts();
  }
}

function renderCharts() {
  // 题目与分类概览：玫瑰饼图
  if (categoryChartRef.value) {
    categoryChart = categoryChart || echarts.init(categoryChartRef.value);
    const cats = dashboard.value.problems_by_category || [];
    categoryChart.setOption({
      tooltip: { trigger: 'item', formatter: '{a}<br/>{b}: {c} ({d}%)' },
      legend: { left: 'center', bottom: '10', data: cats.map((c) => c.name) },
      color: CHART_COLORS,
      series: [
        {
          name: '题目与分类概览',
          type: 'pie',
          roseType: 'radius',
          radius: [15, 95],
          center: ['50%', '38%'],
          data: cats.map((c) => ({ value: c.cnt ?? 0, name: c.name })),
          animationEasing: 'cubicInOut',
          animationDuration: 2600,
        },
      ],
    });
  }

  // 标签与校验统计：柱状图
  if (tagChartRef.value) {
    tagChart = tagChart || echarts.init(tagChartRef.value);
    const tags = dashboard.value.top_tags || [];
    tagChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { top: 10, left: '2%', right: '2%', bottom: '15%', containLabel: true },
      xAxis: [
        {
          type: 'category',
          data: tags.map((t) => t.name),
          axisTick: { alignWithLabel: true },
          axisLabel: { interval: 0, rotate: 30 },
        },
      ],
      yAxis: [{ type: 'value', axisTick: { show: false } }],
      series: [
        {
          name: '题目数',
          type: 'bar',
          barWidth: '60%',
          data: tags.map((t) => t.cnt ?? 0),
          itemStyle: { color: '#36a3f7' },
          animationDuration: 6000,
        },
      ],
    });
  }

  // 校验状态分布：玫瑰饼图
  if (validationChartRef.value) {
    validationChart = validationChart || echarts.init(validationChartRef.value);
    const vs = dashboard.value.validations_by_status || [];
    validationChart.setOption({
      tooltip: { trigger: 'item', formatter: '{a}<br/>{b}: {c} ({d}%)' },
      legend: { left: 'center', bottom: '10', data: vs.map((v) => v.status || '未知') },
      color: CHART_COLORS,
      series: [
        {
          name: '校验状态',
          type: 'pie',
          roseType: 'radius',
          radius: [15, 85],
          center: ['50%', '40%'],
          data: vs.map((v) => ({ name: v.status || '未知', value: v.cnt ?? 0 })),
          animationEasing: 'cubicInOut',
          animationDuration: 2600,
        },
      ],
    });
  }

  // 校验次数趋势：折线图
  if (timeLineChartRef.value) {
    timeLineChart = timeLineChart || echarts.init(timeLineChartRef.value);
    const byDate = dashboard.value.validations_by_date || [];
    const dates = byDate.map((d) => (d.date && d.date.length >= 10 ? d.date.slice(5) : d.date));
    const values = byDate.map((d) => d.cnt ?? 0);
    timeLineChart.setOption({
      xAxis: {
        data: dates,
        boundaryGap: false,
        axisTick: { show: false },
      },
      grid: { left: 10, right: 10, bottom: 25, top: 30, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' }, padding: [5, 10] },
      yAxis: { axisTick: { show: false }, minInterval: 1 },
      series: [
        {
          name: '校验次数',
          type: 'line',
          smooth: true,
          data: values,
          itemStyle: { color: '#3888fa' },
          lineStyle: { color: '#3888fa', width: 2 },
          areaStyle: { color: 'rgba(56, 136, 250, 0.15)' },
          animationDuration: 2800,
          animationEasing: 'quadraticOut',
        },
      ],
    });
  }

  // 校验分布（按时间段）：玫瑰饼图
  if (timePieChartRef.value) {
    timePieChart = timePieChart || echarts.init(timePieChartRef.value);
    const byPeriod = dashboard.value.validations_by_period || [];
    timePieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{a}<br/>{b}: {c} ({d}%)' },
      legend: { left: 'center', bottom: '10', data: byPeriod.map((p) => p.period || '未知') },
      color: CHART_COLORS,
      series: [
        {
          name: '校验分布',
          type: 'pie',
          roseType: 'radius',
          radius: [15, 95],
          center: ['50%', '38%'],
          data: byPeriod.map((p) => ({ name: p.period || '未知', value: p.cnt ?? 0 })),
          animationEasing: 'cubicInOut',
          animationDuration: 2600,
        },
      ],
    });
  }

  // 校验类型分布：普通饼图
  if (typePieChartRef.value) {
    typePieChart = typePieChart || echarts.init(typePieChartRef.value);
    const vt = dashboard.value.validations_by_type || [];
    typePieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{a}<br/>{b}: {c} ({d}%)' },
      legend: { left: 'center', bottom: '10', data: vt.map((x) => x.validation_type || '未知') },
      color: CHART_COLORS,
      series: [
        {
          name: '校验类型',
          type: 'pie',
          radius: ['40%', '70%'],
          avoidLabelOverlap: false,
          itemStyle: { borderRadius: 6 },
          label: { show: true, formatter: '{b}: {c}' },
          data: vt.map((x) => ({
            name: x.validation_type || '未知',
            value: x.cnt ?? 0,
          })),
        },
      ],
    });
  }
}

function handleResize() {
  categoryChart && categoryChart.resize();
  tagChart && tagChart.resize();
  validationChart && validationChart.resize();
  timeLineChart && timeLineChart.resize();
  timePieChart && timePieChart.resize();
  typePieChart && typePieChart.resize();
}

onMounted(() => {
  loadDashboard();
  window.addEventListener('resize', handleResize);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize);
  categoryChart && categoryChart.dispose();
  tagChart && tagChart.dispose();
  validationChart && validationChart.dispose();
  timeLineChart && timeLineChart.dispose();
  timePieChart && timePieChart.dispose();
  typePieChart && typePieChart.dispose();
});
</script>

<style lang="scss" scoped>
.card-panel-col {
  margin-bottom: 32px;
}
.panel-group {
  margin-top: 18px;
  margin-bottom: 24px;
}
.card-panel {
  height: 108px;
  cursor: default;
  font-size: 12px;
  position: relative;
  overflow: hidden;
  color: #666;
  background: #fff;
  box-shadow: 4px 4px 40px rgba(0, 0, 0, 0.05);
  border: 1px solid rgba(0, 0, 0, 0.05);
  border-radius: 4px;
}
.card-panel-icon-wrapper {
  float: left;
  margin: 14px 0 0 14px;
  padding: 16px;
  border-radius: 6px;
  transition: all 0.38s ease-out;
}
.card-panel-icon {
  display: block;
  font-size: 28px;
  font-weight: 700;
  line-height: 1;
  color: #fff;
}
.card-panel--primary .card-panel-icon-wrapper {
  background: #40c9c6;
}
.card-panel--info .card-panel-icon-wrapper {
  background: #36a3f7;
}
.card-panel--success .card-panel-icon-wrapper {
  background: #34bfa3;
}
.card-panel--warning .card-panel-icon-wrapper {
  background: #f4516c;
}
.card-panel-description {
  float: right;
  font-weight: bold;
  margin: 26px 16px 26px 0;
}
.card-panel-text {
  line-height: 18px;
  color: rgba(0, 0, 0, 0.45);
  font-size: 14px;
  margin-bottom: 12px;
}
.card-panel-num {
  font-size: 22px;
  color: #303133;
}

.dashboard-editor-container {
  padding: 32px 0;
  margin-top: 8px;
  background-color: rgb(240, 242, 245);
  border-radius: 4px;
}
.dashboard-editor-container .chart-wrapper {
  background: #fff;
  padding: 16px 16px 0;
  margin-bottom: 32px;
  border-radius: 4px;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
}
.dashboard-editor-container .chart-title {
  margin: 0 0 12px 0;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

@media (max-width: 1024px) {
  .dashboard-editor-container .chart-wrapper {
    padding: 8px;
  }
}
</style>

