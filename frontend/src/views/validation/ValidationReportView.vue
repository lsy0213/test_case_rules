<template>
  <div class="app-container">
    <el-card shadow="hover" class="card">
      <template #header>
        <div class="card-header">
          <span>校验报告 #{{ validationId }}</span>
          <el-button size="small" @click="goBack">返回</el-button>
        </div>
      </template>

      <el-skeleton v-if="loading" :rows="6" animated />
      <template v-else>
        <div v-if="!detail" class="muted">未找到该校验记录</div>
        <template v-else>
          <div class="summary">
            <p><strong>题目ID：</strong>{{ detail.problem_id }}</p>
            <p><strong>校验类型：</strong>{{ validationTypeLabel(detail.validation_type) }}</p>
            <p><strong>状态：</strong>
              <el-tag
                :type="detail.status === 'passed' ? 'success' : detail.status === 'failed' ? 'danger' : 'warning'"
                size="small"
              >
                {{ detail.status }}
              </el-tag>
            </p>
            <p><strong>得分：</strong>{{ detail.score ?? '—' }}</p>
            <p><strong>校验时间：</strong>{{ detail.validated_at ?? '—' }}</p>
          </div>
          <h4>结果摘要</h4>
          <p class="result-summary">{{ detail.result_summary || '无' }}</p>

          <h4 v-if="detail.suggestions">改进建议</h4>
          <pre v-if="detail.suggestions" class="json-block">{{ stringifyJson(detail.suggestions) }}</pre>

          <!-- 相似题目列表（仅 similarity 类型显示） -->
          <template v-if="detail.validation_type === 'similarity'">
            <h4 style="margin-top: 16px">相似题目</h4>
            <div v-if="similarLoading" class="muted">正在加载相似题目...</div>
            <div v-else>
              <div v-if="similarProblems.length === 0" class="muted">
                暂无相似题目记录。
              </div>
              <el-table
                v-else
                :data="similarProblems"
                size="small"
                border
                style="margin-top: 8px"
              >
                <el-table-column prop="other_problem_id" label="题目ID" width="100" />
                <el-table-column prop="other_title" label="题目标题" min-width="220" show-overflow-tooltip />
                <el-table-column prop="similarity_type" label="类型" width="100">
                  <template #default="{ row }">
                    {{ row.similarity_type === 'structure' ? '结构' : row.similarity_type }}
                  </template>
                </el-table-column>
                <el-table-column prop="similarity_score" label="相似度" width="100">
                  <template #default="{ row }">
                    <el-tag
                      :type="
                        Number(row.similarity_score) >= 0.8
                          ? 'warning'
                          : Number(row.similarity_score) >= 0.5
                          ? 'info'
                          : 'success'
                      "
                      size="small"
                    >
                      {{ (Number(row.similarity_score) * 100).toFixed(0) }}%
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="computed_at" label="计算时间" width="180" />
                <el-table-column label="操作" width="120">
                  <template #default="{ row }">
                    <el-button
                      type="primary"
                      size="small"
                      text
                      @click="goToProblem(row.other_problem_id)"
                    >
                      查看题目
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </template>
        </template>
      </template>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { getValidation } from '@/api/validation';
import http from '@/api/http';

const route = useRoute();
const router = useRouter();

const validationId = computed(() => route.params.id);
const loading = ref(false);
const detail = ref(null);
const similarLoading = ref(false);
const similarProblems = ref([]);

const validationTypeLabels = {
  completeness: '完整性',
  consistency: '一致性',
  conflict: '冲突',
  logic: '逻辑',
  similarity: '相似度',
  llm: '大模型辅助',
};
function validationTypeLabel(type) {
  return type ? (validationTypeLabels[type] || type) : '—';
}

function stringifyJson(v) {
  if (v == null) return '';
  return typeof v === 'string' ? v : JSON.stringify(v, null, 2);
}

async function loadDetail() {
  try {
    loading.value = true;
    const resp = await getValidation(validationId.value);
    if (resp.data?.success && resp.data.data) {
      detail.value = resp.data.data;
      // 仅在相似度校验时加载相似题目列表
      if (detail.value.validation_type === 'similarity') {
        await loadSimilarProblems();
      }
    } else {
      detail.value = null;
      ElMessage.info('校验报告接口尚未实现或数据不存在');
    }
  } catch (err) {
    console.error(err);
    detail.value = null;
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

async function loadSimilarProblems() {
  if (!detail.value || !detail.value.problem_id) return;
  try {
    similarLoading.value = true;
    const resp = await http.get(`/api/problems/${detail.value.problem_id}/similarities`);
    if (resp.data?.success) {
      similarProblems.value = resp.data.data || [];
    } else if (Array.isArray(resp.data)) {
      // 兼容直接返回数组的情况
      similarProblems.value = resp.data;
    } else {
      similarProblems.value = [];
    }
  } catch (err) {
    console.error(err);
    similarProblems.value = [];
  } finally {
    similarLoading.value = false;
  }
}

function goBack() {
  router.push({ name: 'validation' });
}

function goToProblem(problemId) {
  if (!problemId) return;
  router.push({ name: 'problemDetail', params: { id: problemId } });
}

onMounted(() => {
  loadDetail();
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

.summary p {
  margin: 4px 0;
}

.result-summary {
  color: #606266;
  line-height: 1.6;
}

.json-block {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 4px;
  font-size: 13px;
  overflow-x: auto;
}

.muted {
  color: #909399;
}
</style>
