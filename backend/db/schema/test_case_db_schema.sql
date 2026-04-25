SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- 为安全起见，执行前请确认是在目标库中。
-- 兼容老库：本脚本会先 DROP 所有当前架构使用的表，以及历史遗留表
-- （test_cases / test_case_sets / categories / user_favorites），
-- 从而保证库内不残留任何旧表与「测试用例数据」表。
DROP TABLE IF EXISTS `test_case_sets`;
DROP TABLE IF EXISTS `test_cases`;
DROP TABLE IF EXISTS `user_favorites`;
DROP TABLE IF EXISTS `system_configs`;
DROP TABLE IF EXISTS `parsing_logs`;
DROP TABLE IF EXISTS `operation_logs`;
DROP TABLE IF EXISTS `rule_similarities`;
DROP TABLE IF EXISTS `rule_validations`;
DROP TABLE IF EXISTS `rule_templates`;
DROP TABLE IF EXISTS `rule_versions`;
DROP TABLE IF EXISTS `problem_tags`;
DROP TABLE IF EXISTS `problems`;
DROP TABLE IF EXISTS `tags`;
DROP TABLE IF EXISTS `chapters`;
DROP TABLE IF EXISTS `subject_leads`;
DROP TABLE IF EXISTS `subjects`;
DROP TABLE IF EXISTS `categories`;
DROP TABLE IF EXISTS `user_roles`;
DROP TABLE IF EXISTS `roles`;
DROP TABLE IF EXISTS `users`;

-- 注：旧版 user_favorites（用户收藏）与 categories（题目分类）已删除/迁移，
-- 当前架构使用 subjects + chapters 两层组织题目。

-- ----------------------------
-- 1. 用户与权限
-- ----------------------------
CREATE TABLE `users` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '用户主键ID',
  `username` varchar(50) NOT NULL COMMENT '登录用户名，唯一',
  `email` varchar(100) NOT NULL COMMENT '用户邮箱，唯一',
  `password_hash` varchar(255) NOT NULL COMMENT '密码哈希值',
  `real_name` varchar(100) DEFAULT NULL COMMENT '真实姓名',
  `status` enum('active','inactive','suspended') DEFAULT 'active' COMMENT '账号状态：active=正常，inactive=停用，suspended=冻结',
  `avatar_url` varchar(500) DEFAULT NULL COMMENT '头像地址',
  `last_login_at` datetime DEFAULT NULL COMMENT '最后登录时间',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`),
  UNIQUE KEY `uk_email` (`email`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

CREATE TABLE `roles` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '角色主键ID',
  `name` varchar(50) NOT NULL COMMENT '角色标识：admin/course_lead/teacher',
  `description` varchar(200) DEFAULT NULL COMMENT '角色说明',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色表';

CREATE TABLE `user_roles` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '用户-角色关系主键ID',
  `user_id` int NOT NULL COMMENT '关联用户ID',
  `role_id` int NOT NULL COMMENT '关联角色ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_role` (`user_id`,`role_id`),
  KEY `idx_role_id` (`role_id`),
  CONSTRAINT `fk_ur_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_ur_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户-角色关联表';

-- ----------------------------
-- 2. 学科与章节
-- ----------------------------
CREATE TABLE `subjects` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '学科主键ID',
  `code` varchar(50) DEFAULT NULL COMMENT '学科编码（可选，方便外部系统对接）',
  `name` varchar(100) NOT NULL COMMENT '学科名称，如「数据结构」',
  `description` text COMMENT '学科描述',
  `sort_order` int DEFAULT 0 COMMENT '显示排序',
  `is_active` tinyint(1) DEFAULT 1 COMMENT '是否启用',
  `created_by` int DEFAULT NULL COMMENT '创建人用户ID（一般为 admin）',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_subject_name` (`name`),
  KEY `idx_subject_code` (`code`),
  KEY `idx_subject_active` (`is_active`),
  CONSTRAINT `fk_subj_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='学科目录表';

CREATE TABLE `subject_leads` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '学科-课程负责人关系ID',
  `subject_id` int NOT NULL COMMENT '学科ID',
  `user_id` int NOT NULL COMMENT '用户ID（角色应为 course_lead）',
  `granted_by` int DEFAULT NULL COMMENT '授权人（一般为 admin）',
  `granted_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '授权时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_subject_user` (`subject_id`,`user_id`),
  KEY `idx_lead_user` (`user_id`),
  CONSTRAINT `fk_sl_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_sl_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_sl_granted_by` FOREIGN KEY (`granted_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='学科-课程负责人授权表';

CREATE TABLE `chapters` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '章节/知识点主键ID',
  `subject_id` int NOT NULL COMMENT '所属学科ID',
  `name` varchar(100) NOT NULL COMMENT '章节/知识点名称',
  `description` text COMMENT '描述',
  `parent_id` int DEFAULT NULL COMMENT '父节点ID，NULL 表示学科下的顶级章节',
  `path` varchar(500) DEFAULT NULL COMMENT '路径如 /1/3/5/，便于一次查询子树',
  `level` int DEFAULT 0 COMMENT '层级深度，从0开始',
  `sort_order` int DEFAULT 0 COMMENT '同级排序',
  `is_active` tinyint(1) DEFAULT 1 COMMENT '是否启用',
  `created_by` int DEFAULT NULL COMMENT '创建人用户ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_chap_subject` (`subject_id`),
  KEY `idx_chap_parent` (`parent_id`),
  KEY `idx_chap_path` (`path`(255)),
  KEY `idx_chap_level` (`level`),
  KEY `idx_chap_active` (`is_active`),
  CONSTRAINT `fk_chap_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_chap_parent` FOREIGN KEY (`parent_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_chap_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='章节/知识点表(树形，归属于某个学科)';

CREATE TABLE `tags` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '标签主键ID',
  `name` varchar(50) NOT NULL COMMENT '标签名，唯一',
  `color` varchar(7) DEFAULT '#1890ff' COMMENT '显示颜色，如 #1890ff',
  `description` text COMMENT '标签说明',
  `use_count` int DEFAULT 0 COMMENT '标签使用次数（冗余统计）',
  `created_by` int DEFAULT NULL COMMENT '创建人用户ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_name` (`name`),
  KEY `idx_use_count` (`use_count`),
  CONSTRAINT `fk_tag_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='标签表';

-- ----------------------------
-- 3. 题目与规则核心
-- ----------------------------
CREATE TABLE `problems` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '题目主键ID',
  `title` varchar(200) NOT NULL COMMENT '题目标题',
  `description` text NOT NULL COMMENT '题目完整描述',
  `input_format` text COMMENT '输入格式说明',
  `output_format` text COMMENT '输出格式说明',
  `sample_input` text COMMENT '样例输入',
  `sample_output` text COMMENT '样例输出',
  `rule_json` json DEFAULT NULL COMMENT '当前生效的规则 JSON',
  `rule_version` int DEFAULT 1 COMMENT '当前规则版本号',
  `subject_id` int DEFAULT NULL COMMENT '所属学科ID（强约束建议非空）',
  `chapter_id` int DEFAULT NULL COMMENT '所属章节/知识点ID',
  `difficulty` enum('easy','medium','hard') DEFAULT 'medium' COMMENT '难度等级',
  `complexity_score` decimal(3,2) DEFAULT 0.00 COMMENT '复杂度评分 0-5',
  `status` enum('draft','under_review','published','archived') DEFAULT 'draft' COMMENT '状态：草稿/审核中/已发布/已归档',
  `visibility` enum('private','team','public') DEFAULT 'private' COMMENT '可见性：private/team/public',
  `created_by` int NOT NULL COMMENT '创建人用户ID',
  `updated_by` int DEFAULT NULL COMMENT '最后修改人用户ID',
  `published_by` int DEFAULT NULL COMMENT '发布人用户ID',
  `published_at` datetime DEFAULT NULL COMMENT '发布时间',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  `is_active` tinyint(1) DEFAULT 1 COMMENT '是否有效：1=有效，0=逻辑删除',
  PRIMARY KEY (`id`),
  KEY `idx_subject_id` (`subject_id`),
  KEY `idx_chapter_id` (`chapter_id`),
  KEY `idx_difficulty` (`difficulty`),
  KEY `idx_status` (`status`),
  KEY `idx_visibility` (`visibility`),
  KEY `idx_created_by` (`created_by`),
  KEY `idx_published_at` (`published_at`),
  FULLTEXT KEY `ft_title_desc` (`title`,`description`),
  CONSTRAINT `fk_prob_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_prob_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_prob_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_prob_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_prob_published_by` FOREIGN KEY (`published_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='题目表';

CREATE TABLE `problem_tags` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '题目-标签关联主键ID',
  `problem_id` int NOT NULL COMMENT '题目ID',
  `tag_id` int NOT NULL COMMENT '标签ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '打标签时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_problem_tag` (`problem_id`,`tag_id`),
  KEY `idx_tag_id` (`tag_id`),
  CONSTRAINT `fk_pt_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_pt_tag` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='题目-标签关联表';

-- ----------------------------
-- 4. 规则版本与协作
-- ----------------------------
CREATE TABLE `rule_versions` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '规则版本主键ID',
  `problem_id` int NOT NULL COMMENT '所属题目ID',
  `version_number` int NOT NULL COMMENT '版本号（1,2,3…）',
  `version_name` varchar(100) DEFAULT NULL COMMENT '版本名称，如 v1.0',
  `rule_json` json NOT NULL COMMENT '该版本的规则 JSON 快照',
  `rule_hash` varchar(64) DEFAULT NULL COMMENT '规则内容哈希值',
  `change_summary` text COMMENT '本次修改摘要说明',
  `change_type` enum('major','minor','patch') DEFAULT 'minor' COMMENT '修改类型：主版本/小版本/补丁',
  `quality_score` decimal(3,2) DEFAULT 0.00 COMMENT '规则质量评分 0-5',
  `completeness_score` decimal(3,2) DEFAULT 0.00 COMMENT '完整性评分 0-5',
  `validation_status` enum('pending','passed','failed') DEFAULT 'pending' COMMENT '最近一次校验状态',
  `created_by` int NOT NULL COMMENT '创建该版本的用户ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '版本创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_problem_version` (`problem_id`,`version_number`),
  KEY `idx_problem_id` (`problem_id`),
  KEY `idx_quality_score` (`quality_score`),
  KEY `idx_created_at` (`created_at`),
  CONSTRAINT `fk_rv_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rv_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='规则版本表';

-- ----------------------------
-- 5. 规则模板
-- ----------------------------
CREATE TABLE `rule_templates` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '规则模板主键ID',
  `name` varchar(100) NOT NULL COMMENT '模板名称',
  `description` text COMMENT '模板描述与适用场景',
  `category` varchar(50) DEFAULT NULL COMMENT '模板分类码，如 array/matrix/string（结构标签，仅作模板筛选用）',
  `subject_id` int DEFAULT NULL COMMENT '所属学科ID；NULL 表示系统级模板，所有学科可见',
  `template_json` json NOT NULL COMMENT '模板规则 JSON（可参数化）',
  `parameters` json DEFAULT NULL COMMENT '模板参数定义 JSON',
  `usage_example` text COMMENT '使用示例说明',
  `use_count` int DEFAULT 0 COMMENT '模板被使用次数',
  `success_rate` decimal(3,2) DEFAULT 0.00 COMMENT '模板应用成功率（0-1）',
  `rating` decimal(2,1) DEFAULT 0.0 COMMENT '用户评分（0-5）',
  `is_active` tinyint(1) DEFAULT 1 COMMENT '是否启用模板',
  `is_builtin` tinyint(1) DEFAULT 0 COMMENT '是否为内置模板',
  `created_by` int DEFAULT NULL COMMENT '创建人用户ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_tpl_category` (`category`),
  KEY `idx_tpl_subject` (`subject_id`),
  KEY `idx_tpl_use_count` (`use_count`),
  KEY `idx_tpl_rating` (`rating`),
  KEY `idx_tpl_active` (`is_active`),
  CONSTRAINT `fk_rt_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_rt_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='规则模板表';

-- ----------------------------
-- 6. 规则质量
-- ----------------------------
CREATE TABLE `rule_validations` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '规则校验记录主键ID',
  `problem_id` int NOT NULL COMMENT '被校验的题目ID',
  `rule_version_id` int DEFAULT NULL COMMENT '被校验的规则版本ID',
  `validation_type` enum('completeness','consistency','conflict','similarity','llm') NOT NULL COMMENT '校验类型',
  `validator_name` varchar(100) DEFAULT NULL COMMENT '校验器名称',
  `status` enum('passed','failed','warning') NOT NULL COMMENT '校验结果状态',
  `score` decimal(5,2) DEFAULT 0.00 COMMENT '本次校验得分',
  `result_summary` varchar(500) DEFAULT NULL COMMENT '结果摘要',
  `result_details` json DEFAULT NULL COMMENT '详细结果 JSON',
  `suggestions` json DEFAULT NULL COMMENT '改进建议 JSON',
  `auto_fix_available` tinyint(1) DEFAULT 0 COMMENT '是否支持自动修复',
  `validated_by` int DEFAULT NULL COMMENT '发起校验的用户ID',
  `validated_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '校验时间',
  PRIMARY KEY (`id`),
  KEY `idx_problem_id` (`problem_id`),
  KEY `idx_validation_type` (`validation_type`),
  KEY `idx_status` (`status`),
  KEY `idx_score` (`score`),
  KEY `idx_validated_at` (`validated_at`),
  CONSTRAINT `fk_rval_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rval_version` FOREIGN KEY (`rule_version_id`) REFERENCES `rule_versions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rval_user` FOREIGN KEY (`validated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='规则校验记录表';

CREATE TABLE `rule_similarities` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '相似度记录主键ID',
  `problem_id_1` int NOT NULL COMMENT '题目1 ID（较小）',
  `problem_id_2` int NOT NULL COMMENT '题目2 ID（较大）',
  `similarity_type` enum('structure','semantic','text') NOT NULL COMMENT '相似度类型',
  `similarity_score` decimal(3,2) NOT NULL COMMENT '相似度分值（0-1）',
  `comparison_details` json DEFAULT NULL COMMENT '比较详情 JSON',
  `computed_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '计算时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_problem_pair_type` (`problem_id_1`,`problem_id_2`,`similarity_type`),
  KEY `idx_similarity_score` (`similarity_score`),
  KEY `idx_computed_at` (`computed_at`),
  CONSTRAINT `fk_rs_p1` FOREIGN KEY (`problem_id_1`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rs_p2` FOREIGN KEY (`problem_id_2`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `chk_rs_order` CHECK ((`problem_id_1` < `problem_id_2`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='规则相似度表';

-- ----------------------------
-- 7. 审计与日志（操作日志整合到用户管理模块）
-- ----------------------------
CREATE TABLE `operation_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '操作日志主键ID',
  `user_id` int DEFAULT NULL COMMENT '执行操作的用户ID',
  `session_id` varchar(128) DEFAULT NULL COMMENT '会话ID',
  `action` varchar(100) NOT NULL COMMENT '操作类型标识',
  `target_type` varchar(50) NOT NULL COMMENT '目标类型：problem/rule/template/subject/chapter/user/system',
  `target_id` int DEFAULT NULL COMMENT '目标ID',
  `method` varchar(10) DEFAULT NULL COMMENT 'HTTP 方法，如 GET/POST',
  `url` varchar(500) DEFAULT NULL COMMENT '请求URL',
  `user_agent` text COMMENT 'User-Agent 信息',
  `ip_address` varchar(45) DEFAULT NULL COMMENT '客户端IP地址',
  `request_data` json DEFAULT NULL COMMENT '请求参数 JSON',
  `execution_time` int DEFAULT NULL COMMENT '执行耗时（毫秒）',
  `status_code` int DEFAULT NULL COMMENT 'HTTP 状态码',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '日志创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_action` (`action`),
  KEY `idx_target` (`target_type`,`target_id`),
  KEY `idx_created_at` (`created_at`),
  KEY `idx_ip_address` (`ip_address`),
  CONSTRAINT `fk_ol_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志表';

-- ----------------------------
-- 8. 解析与配置
-- ----------------------------
CREATE TABLE `parsing_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '解析日志主键ID',
  `problem_id` int DEFAULT NULL COMMENT '关联题目ID（可为空）',
  `user_id` int DEFAULT NULL COMMENT '发起解析的用户ID',
  `input_text` longtext NOT NULL COMMENT '输入的题目文本原文',
  `input_hash` varchar(64) DEFAULT NULL COMMENT '输入文本哈希',
  `parsing_steps` json DEFAULT NULL COMMENT '解析步骤 JSON',
  `intermediate_results` json DEFAULT NULL COMMENT '中间结果 JSON',
  `confidence_scores` json DEFAULT NULL COMMENT '各步骤置信度 JSON',
  `final_rule` json DEFAULT NULL COMMENT '最终生成的规则 JSON',
  `parsing_status` enum('success','partial','failed') NOT NULL COMMENT '解析状态',
  `error_message` text COMMENT '错误信息描述',
  `execution_time` int DEFAULT NULL COMMENT '解析耗时（毫秒）',
  `llm_calls` int DEFAULT 0 COMMENT 'LLM 调用次数',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_problem_id` (`problem_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_parsing_status` (`parsing_status`),
  KEY `idx_created_at` (`created_at`),
  KEY `idx_input_hash` (`input_hash`),
  CONSTRAINT `fk_pl_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_pl_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='解析过程记录表';

CREATE TABLE `system_configs` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '配置主键ID',
  `config_key` varchar(100) NOT NULL COMMENT '配置键名，唯一',
  `config_value` text COMMENT '配置值',
  `description` text COMMENT '配置说明',
  `data_type` enum('string','integer','float','boolean','json') DEFAULT 'string' COMMENT '配置值数据类型',
  `is_public` tinyint(1) DEFAULT 0 COMMENT '是否对前端公开',
  `updated_by` int DEFAULT NULL COMMENT '最后更新人用户ID',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_config_key` (`config_key`),
  KEY `idx_is_public` (`is_public`),
  CONSTRAINT `fk_sc_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统配置表';



SET FOREIGN_KEY_CHECKS = 1;
