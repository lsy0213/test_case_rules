import http from './http';

// 获取题目分类列表
export function listCategories() {
  return http.get('/api/categories');
}

// 获取标签列表
export function listTags() {
  return http.get('/api/tags');
}

// 创建标签
export function createTag(payload) {
  return http.post('/api/tags', payload);
}

// 设置题目标签（覆盖式）
export function updateProblemTags(problemId, tagIds) {
  return http.put(`/api/problems/${problemId}/tags`, { tag_ids: tagIds });
}

