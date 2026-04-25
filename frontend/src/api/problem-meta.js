import http from './http';

// 获取题目分类列表（兼容老接口，等价于 /api/chapters）
export function listCategories() {
  return http.get('/api/categories');
}

// ---------------- 学科（Subject） ----------------

export function listSubjects(params = {}) {
  return http.get('/api/subjects', { params });
}

// 当前登录用户可管理的学科 ID 列表（admin=全部 active 学科；course_lead=被授权学科；teacher=空）
export function listMyLeadSubjects() {
  return http.get('/api/me/lead-subjects');
}

export function createSubject(payload) {
  return http.post('/api/subjects', payload);
}

export function updateSubject(subjectId, payload) {
  return http.put(`/api/subjects/${subjectId}`, payload);
}

export function deleteSubject(subjectId) {
  return http.delete(`/api/subjects/${subjectId}`);
}

// 学科负责人（subject_leads）
export function listSubjectLeads(subjectId) {
  return http.get(`/api/subjects/${subjectId}/leads`);
}

export function grantSubjectLead(subjectId, userId) {
  return http.post(`/api/subjects/${subjectId}/leads`, { user_id: userId });
}

export function revokeSubjectLead(subjectId, userId) {
  return http.delete(`/api/subjects/${subjectId}/leads/${userId}`);
}

// ---------------- 章节 / 知识点（Chapter） ----------------

export function listChapters(params = {}) {
  return http.get('/api/chapters', { params });
}

export function createChapter(payload) {
  return http.post('/api/chapters', payload);
}

export function updateChapter(chapterId, payload) {
  return http.put(`/api/chapters/${chapterId}`, payload);
}

export function deleteChapter(chapterId) {
  return http.delete(`/api/chapters/${chapterId}`);
}

// 修改题目的学科 / 章节
export function updateProblemClassification(problemId, payload) {
  return http.put(`/api/problems/${problemId}/classification`, payload);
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

/**
 * 更新题目基本信息（目前支持 title，后续可扩展 description/difficulty）。
 * @param {number|string} problemId
 * @param {object} payload { title?: string }
 */
export function updateProblemBasic(problemId, payload) {
  return http.put(`/api/problems/${problemId}/basic`, payload);
}

