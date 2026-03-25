/**
 * 规则模板 API（rule_templates 表）
 * 后端需实现：GET /api/templates, GET /api/templates/:id, POST /api/templates, PUT /api/templates/:id, DELETE /api/templates/:id
 */
import http from './http';

export function listTemplates(params = {}) {
  return http.get('/api/templates', { params });
}

export function getTemplate(id) {
  return http.get(`/api/templates/${id}`);
}

export function createTemplate(data) {
  return http.post('/api/templates', data);
}

export function updateTemplate(id, data) {
  return http.put(`/api/templates/${id}`, data);
}

export function deleteTemplate(id) {
  return http.delete(`/api/templates/${id}`);
}

export function recommendTemplatesByProblem(problemId, params = {}) {
  return http.get(`/api/problems/${problemId}/recommended-templates`, {
    params,
  });
}

/** 记录模板被应用一次（使用次数 +1） */
export function applyTemplateRecord(id) {
  return http.post(`/api/templates/${id}/apply`);
}

/** 提交模板评分 0-5 */
export function rateTemplate(id, rating) {
  return http.put(`/api/templates/${id}/rate`, { rating });
}

/**
 * 获取规范规则模版（符合下游 JSON 格式说明），用于新建规则/模板的默认值。
 * @param {boolean} example - 是否返回带示例的完整模版
 */
export function getRuleTemplate(example = false) {
  return http.get('/api/rule-template', { params: { example: example ? 'true' : 'false' } });
}
