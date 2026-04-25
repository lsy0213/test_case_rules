<template>
  <div class="app-container dashboard-board">
    <!-- 仪表盘图表区（大屏版） -->
    <div class="dashboard-editor-container">
      <!-- 第一行：分类 / 标签 / 校验状态 三列 -->
      <el-row :gutter="32">
        <el-col :xs="24" :sm="24" :lg="8">
          <div class="neon-card neon-card--dash ui-card-lift">
            <div class="neon-card__border" aria-hidden="true" />
            <div class="neon-card__surface neon-card__surface--dash neon-card__surface--dash-chart">
              <div class="chart-wrapper ui-chart-surface">
            <h4 class="chart-title">题目与学科分布</h4>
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
            </div>
          </div>
        </el-col>
        <el-col :xs="24" :sm="24" :lg="8">
          <div class="neon-card neon-card--dash ui-card-lift">
            <div class="neon-card__border" aria-hidden="true" />
            <div class="neon-card__surface neon-card__surface--dash neon-card__surface--dash-chart">
              <div class="chart-wrapper ui-chart-surface">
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
            </div>
          </div>
        </el-col>
        <el-col :xs="24" :sm="24" :lg="8">
          <div class="neon-card neon-card--dash ui-card-lift">
            <div class="neon-card__border" aria-hidden="true" />
            <div class="neon-card__surface neon-card__surface--dash neon-card__surface--dash-chart">
              <div class="chart-wrapper ui-chart-surface">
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
            </div>
          </div>
        </el-col>
      </el-row>

      <!-- 第二行：趋势 / 类型 并排展示 -->
      <el-row :gutter="32">
        <el-col :xs="24" :sm="24" :lg="12">
          <div class="neon-card neon-card--dash ui-card-lift">
            <div class="neon-card__border" aria-hidden="true" />
            <div class="neon-card__surface neon-card__surface--dash neon-card__surface--dash-chart">
              <div class="chart-wrapper ui-chart-surface">
            <h4 class="chart-title">解析次数趋势（近 31 天）</h4>
            <div
              v-if="dashboardLoading"
              style="height:280px;display:flex;align-items:center;justify-content:center"
            >
              <el-skeleton :rows="3" animated />
            </div>
            <div
              v-else
              ref="timeLineChartRef"
              class="chart"
              style="width:100%;height:280px"
            ></div>
              </div>
            </div>
          </div>
        </el-col>
        <el-col :xs="24" :sm="24" :lg="12">
          <div class="neon-card neon-card--dash ui-card-lift">
            <div class="neon-card__border" aria-hidden="true" />
            <div class="neon-card__surface neon-card__surface--dash neon-card__surface--dash-chart">
              <div class="chart-wrapper ui-chart-surface">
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
            </div>
          </div>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick } from 'vue';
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
  parses_by_date: [],
  validations_by_period: [],
  pending_validations: 0,
});

// ECharts DOM 引用
const categoryChartRef = ref(null);
const tagChartRef = ref(null);
const validationChartRef = ref(null);
const timeLineChartRef = ref(null);
const typePieChartRef = ref(null);

// ECharts 实例
let categoryChart = null;
let tagChart = null;
let validationChart = null;
let timeLineChart = null;
let typePieChart = null;

// 马卡龙 / 莫兰迪柔彩：以蓝为主，沿着色相环向青、绿、紫、粉、桃延展，
// 保持同等饱和度 & 明度，整体清新但不单调
const CHART_COLORS = [
  '#78aaf2', // 蓝
  '#7bcbc0', // 薄荷青
  '#a8a4e6', // 淡紫
  '#f5b894', // 蜜桃
  '#f0a8c5', // 粉
  '#8dd8ae', // 鼠尾草绿
  '#78c7e8', // 天青
  '#c3dcf8', // 雾蓝
];

// 主色 / 深色 / 浅色，用于柱状图渐变和折线图主线
const BRAND_BLUE = '#78aaf2';
const BRAND_BLUE_DARK = '#5d90e0';
const BRAND_BLUE_LIGHT = '#c3dcf8';
const ACCENT_TEAL = '#7bcbc0';
const ACCENT_LAVENDER = '#a8a4e6';

const baseTextStyle = {
  fontFamily: 'inherit',
  color: '#7a869a',
};

const baseTooltip = {
  backgroundColor: 'rgba(255, 255, 255, 0.96)',
  borderColor: 'rgba(120, 170, 242, 0.3)',
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: '#344054', fontFamily: 'inherit', fontSize: 12 },
  extraCssText: 'box-shadow: 0 10px 28px rgba(93,144,224,0.18); border-radius: 10px;',
};

const baseLegend = {
  icon: 'roundRect',
  itemWidth: 10,
  itemHeight: 10,
  itemGap: 14,
  top: '4%',
  textStyle: { color: '#7a869a', fontFamily: 'inherit', fontSize: 12 },
};

const axisCommon = {
  axisLine: { lineStyle: { color: '#E4EBF4' } },
  axisTick: { show: false },
  axisLabel: { color: '#97a3b7', fontFamily: 'inherit', fontSize: 11 },
  splitLine: { lineStyle: { color: 'rgba(120,170,242,0.14)', type: 'dashed' } },
};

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

function makeDonutSeries(name, data) {
  return [
    {
      name,
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['50%', '55%'],
      avoidLabelOverlap: false,
      itemStyle: {
        borderRadius: 10,
        borderColor: '#ffffff',
        borderWidth: 2,
      },
      label: {
        show: false,
        position: 'center',
      },
      labelLine: { show: false },
      emphasis: {
        scale: true,
        scaleSize: 6,
        label: {
          show: true,
          position: 'center',
          formatter: '{b|{b}}\n{c|{c}}{p| ({d}%)}',
          rich: {
            b: {
              fontSize: 13,
              color: '#7a869a',
              lineHeight: 22,
              fontFamily: 'inherit',
            },
            c: {
              fontSize: 22,
              fontWeight: 700,
              color: '#344054',
              fontFamily: 'inherit',
            },
            p: {
              fontSize: 12,
              color: '#97a3b7',
              fontFamily: 'inherit',
            },
          },
        },
        itemStyle: { shadowBlur: 14, shadowColor: 'rgba(93,144,224,0.25)' },
      },
      data,
      animationEasing: 'cubicOut',
      animationDuration: 900,
      animationDelay: (idx) => idx * 80,
    },
  ];
}

function renderCharts() {
  // 题目与分类概览：甜甜圈（中心显示总数）
  if (categoryChartRef.value) {
    categoryChart = categoryChart || echarts.init(categoryChartRef.value);
    // 按学科聚合（批量导入常已选学科但未选章节；原 problems_by_category 为章节，易整饼为「未归类」）
    const cats = dashboard.value.problems_by_subject || [];
    const data = cats.map((c) => ({ value: c.cnt ?? 0, name: c.name }));
    categoryChart.setOption(
      {
        color: CHART_COLORS,
        textStyle: baseTextStyle,
        tooltip: {
          ...baseTooltip,
          trigger: 'item',
          formatter: '{b}<br/><b>{c}</b> 题 ({d}%)',
        },
        legend: {
          ...baseLegend,
          left: 'center',
          data: data.map((d) => d.name),
        },
        series: makeDonutSeries('学科分布', data),
      },
      { notMerge: true },
    );
  }

  // 标签与校验统计：圆角 + 线性渐变柱状图 + 数值标签
  if (tagChartRef.value) {
    tagChart = tagChart || echarts.init(tagChartRef.value);
    const tags = [...(dashboard.value.top_tags || [])].sort(
      (a, b) => (b.cnt ?? 0) - (a.cnt ?? 0),
    );
    tagChart.setOption(
      {
        color: CHART_COLORS,
        textStyle: baseTextStyle,
        tooltip: {
          ...baseTooltip,
          trigger: 'axis',
          axisPointer: {
            type: 'shadow',
            shadowStyle: { color: 'rgba(120,170,242,0.12)' },
          },
          formatter: (params) => {
            const p = params[0] || {};
            return `${p.name}<br/><b>${p.value}</b> 题`;
          },
        },
        grid: { top: 24, left: 12, right: 12, bottom: 36, containLabel: true },
        xAxis: [
          {
            type: 'category',
            data: tags.map((t) => t.name),
            ...axisCommon,
            axisLabel: {
              ...axisCommon.axisLabel,
              interval: 0,
              rotate: tags.length > 6 ? 25 : 0,
            },
            splitLine: { show: false },
          },
        ],
        yAxis: [
          {
            type: 'value',
            ...axisCommon,
            minInterval: 1,
          },
        ],
        series: [
          {
            name: '题目数',
            type: 'bar',
            barMaxWidth: 36,
            barCategoryGap: '42%',
            itemStyle: {
              borderRadius: [10, 10, 0, 0],
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: BRAND_BLUE },
                { offset: 0.6, color: '#a4d7de' },
                { offset: 1, color: ACCENT_TEAL },
              ]),
            },
            emphasis: {
              itemStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: BRAND_BLUE_DARK },
                  { offset: 0.6, color: BRAND_BLUE },
                  { offset: 1, color: ACCENT_TEAL },
                ]),
                shadowBlur: 14,
                shadowColor: 'rgba(123,203,192,0.45)',
              },
            },
            label: {
              show: true,
              position: 'top',
              color: '#7a869a',
              fontSize: 11,
              fontFamily: 'inherit',
              formatter: (p) => (p.value ? p.value : ''),
            },
            data: tags.map((t) => t.cnt ?? 0),
            animationDuration: 900,
            animationEasing: 'cubicOut',
            animationDelay: (idx) => idx * 60,
          },
        ],
      },
      { notMerge: true },
    );
  }

  // 校验状态分布：甜甜圈
  if (validationChartRef.value) {
    validationChart = validationChart || echarts.init(validationChartRef.value);
    const vs = dashboard.value.validations_by_status || [];
    const data = vs.map((v) => ({ name: v.status || '未知', value: v.cnt ?? 0 }));
    validationChart.setOption(
      {
        color: CHART_COLORS,
        textStyle: baseTextStyle,
        tooltip: {
          ...baseTooltip,
          trigger: 'item',
          formatter: '{b}<br/><b>{c}</b> 次 ({d}%)',
        },
        legend: {
          ...baseLegend,
          left: 'center',
          data: data.map((d) => d.name),
        },
        series: makeDonutSeries('校验总次数', data),
      },
      { notMerge: true },
    );
  }

  // 校验次数趋势：平滑折线 + 渐变面积 + 悬停标记
  if (timeLineChartRef.value) {
    timeLineChart = timeLineChart || echarts.init(timeLineChartRef.value);
    const byDate = dashboard.value.parses_by_date || dashboard.value.validations_by_date || [];
    const dates = byDate.map((d) => (d.date && d.date.length >= 10 ? d.date.slice(5) : d.date));
    const values = byDate.map((d) => d.cnt ?? 0);
    timeLineChart.setOption(
      {
        color: CHART_COLORS,
        textStyle: baseTextStyle,
        grid: { top: 24, left: 12, right: 16, bottom: 24, containLabel: true },
        tooltip: {
          ...baseTooltip,
          trigger: 'axis',
          axisPointer: {
            type: 'line',
            lineStyle: { color: BRAND_BLUE, type: 'dashed', width: 1 },
          },
          formatter: (params) => {
            const p = params[0] || {};
            return `${p.name}<br/><b>${p.value}</b> 次解析`;
          },
        },
        xAxis: {
          type: 'category',
          data: dates,
          boundaryGap: false,
          ...axisCommon,
          splitLine: { show: false },
          axisLabel: {
            ...axisCommon.axisLabel,
            hideOverlap: true,
          },
        },
        yAxis: {
          type: 'value',
          ...axisCommon,
          minInterval: 1,
        },
        series: [
          {
            name: '解析次数',
            type: 'line',
            smooth: true,
            symbol: 'circle',
            symbolSize: 6,
            showSymbol: false,
            emphasis: {
              focus: 'series',
              scale: 1.6,
              itemStyle: {
                color: BRAND_BLUE,
                borderColor: '#fff',
                borderWidth: 2,
                shadowBlur: 10,
                shadowColor: 'rgba(120,170,242,0.45)',
              },
            },
            lineStyle: {
              width: 3,
              color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                { offset: 0, color: BRAND_BLUE_DARK },
                { offset: 0.5, color: BRAND_BLUE },
                { offset: 1, color: ACCENT_LAVENDER },
              ]),
              shadowColor: 'rgba(120,170,242,0.3)',
              shadowBlur: 10,
              shadowOffsetY: 6,
            },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: 'rgba(168,164,230,0.30)' },
                { offset: 0.5, color: 'rgba(120,170,242,0.22)' },
                { offset: 1, color: 'rgba(123,203,192,0.04)' },
              ]),
            },
            itemStyle: { color: BRAND_BLUE },
            data: values,
            animationDuration: 1200,
            animationEasing: 'cubicOut',
          },
        ],
      },
      { notMerge: true },
    );
  }

  // 校验类型分布：甜甜圈（圆角切片 + 外部指引线）
  if (typePieChartRef.value) {
    typePieChart = typePieChart || echarts.init(typePieChartRef.value);
    const vt = dashboard.value.validations_by_type || [];
    const data = vt.map((x) => ({
      name: x.validation_type || '未知',
      value: x.cnt ?? 0,
    }));
    typePieChart.setOption(
      {
        color: CHART_COLORS,
        textStyle: baseTextStyle,
        tooltip: {
          ...baseTooltip,
          trigger: 'item',
          formatter: '{b}<br/><b>{c}</b> 次 ({d}%)',
        },
        legend: {
          ...baseLegend,
          left: 'center',
          data: data.map((d) => d.name),
        },
        series: makeDonutSeries('校验类型', data),
      },
      { notMerge: true },
    );
  }
}

function handleResize() {
  categoryChart && categoryChart.resize();
  tagChart && tagChart.resize();
  validationChart && validationChart.resize();
  timeLineChart && timeLineChart.resize();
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
  typePieChart && typePieChart.dispose();
});
</script>

<style lang="scss" scoped>
.dashboard-board {
  padding-bottom: 8px;
}

/* 与登录 / 工作台一致的浅色描边 + 磨砂玻璃（无旋转光圈） */
.dashboard-board .neon-card--dash {
  position: relative;
  width: 100%;
  border-radius: 1rem;
  filter: drop-shadow(0 12px 40px rgba(48, 65, 86, 0.1));
}

.dashboard-editor-container .neon-card--dash {
  margin-bottom: 32px;
}

.dashboard-board .neon-card__border {
  overflow: hidden;
  pointer-events: none;
  position: absolute;
  z-index: 0;
  inset: 0;
  border-radius: inherit;
  background-image: linear-gradient(145deg, hsl(210, 40%, 92%), hsl(210, 25%, 98%) 55%, hsl(210, 35%, 90%));
}

.dashboard-board .neon-card__surface--dash {
  position: relative;
  z-index: 1;
  margin: 1px;
  border-radius: calc(1rem - 1px);
  overflow: hidden;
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
}

.dashboard-board .neon-card__surface--dash-chart {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.dashboard-editor-container {
  padding: 24px 0 8px;
  margin-top: 8px;
  background: transparent;
  border-radius: 0;
}
.dashboard-editor-container .chart-wrapper {
  background: transparent;
  padding: 16px 16px 0;
  margin-bottom: 0;
  border-radius: 0;
  box-shadow: none;
}
.dashboard-editor-container .chart-title {
  position: relative;
  margin: 0 0 14px 0;
  padding-left: 10px;
  font-size: 15px;
  font-weight: 600;
  color: #1f2937;
  letter-spacing: 0.2px;
}

.dashboard-editor-container .chart-title::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 14px;
  border-radius: 2px;
  background: linear-gradient(180deg, #5d90e0 0%, #7bcbc0 55%, #a8a4e6 100%);
}

@media (max-width: 1024px) {
  .dashboard-editor-container .chart-wrapper {
    padding: 8px;
  }
}
</style>

