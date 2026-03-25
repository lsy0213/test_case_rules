<template>
  <div class="app-container">
    <el-card shadow="hover">
      <template #header>
        <span>使用说明 / 关于系统</span>
      </template>
      <h3>系统简介</h3>
      <p>本系统为控制台编程题输入约束解析与测试用例规则生成系统，用于从自然语言题目描述中抽取输入变量、类型、约束等，并生成结构化的测试用例规则（JSON），供后续测试数据生成模块使用。系统不直接生成测试数据。</p>
      <h3>主要功能</h3>
      <ul>
        <li><strong>工作台</strong>：输入题目描述，一键解析并预览规则。</li>
        <li><strong>题目与规则</strong>：查看历史题目与规则详情、版本与校验。</li>
        <li><strong>规则模板库</strong>：管理常用规则模板，快速应用到新题。</li>
        <li><strong>规则校验</strong>：对规则进行质量评估与完整性检查。</li>
        <li><strong>版本与导出</strong>：版本历史与导出记录。</li>
      </ul>
      <p class="muted">更多说明请参考论文与任务书。</p>
    </el-card>
  </div>
</template>

<style scoped>
.muted { color: #909399; }
h3 { margin-top: 16px; }
ul { padding-left: 20px; }
</style>
