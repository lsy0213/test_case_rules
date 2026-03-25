-- ============================================================
-- 控制台编程题输入约束解析与测试用例规则生成系统 - 完整数据库结构
-- 综合版：符合第三范式、适度反范式、统一命名、外键与索引完整
-- 执行顺序：按文件顺序执行，依赖关系已考虑
-- 字符集：utf8mb4
-- ============================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- 按依赖关系逆序删除（避免外键约束）
-- ----------------------------
DROP TABLE IF EXISTS `test_case_sets`;
DROP TABLE IF EXISTS `test_cases`;
DROP TABLE IF EXISTS `system_configs`;
DROP TABLE IF EXISTS `parsing_logs`;
DROP TABLE IF EXISTS `user_favorites`;
DROP TABLE IF EXISTS `operation_logs`;
DROP TABLE IF EXISTS `rule_similarities`;
DROP TABLE IF EXISTS `rule_validations`;
DROP TABLE IF EXISTS `rule_templates`;
DROP TABLE IF EXISTS `rule_comments`;
DROP TABLE IF EXISTS `rule_versions`;
DROP TABLE IF EXISTS `problem_tags`;
DROP TABLE IF EXISTS `problems`;
DROP TABLE IF EXISTS `tags`;
DROP TABLE IF EXISTS `categories`;
DROP TABLE IF EXISTS `user_roles`;
DROP TABLE IF EXISTS `roles`;
DROP TABLE IF EXISTS `users`;

-- ----------------------------
-- 1. 用户与权限
-- ----------------------------
CREATE TABLE `users` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '用户主键ID',
  `username` varchar(50) NOT NULL COMMENT '登录用户名，唯一',
  `email` varchar(100) NOT NULL COMMENT '用户邮箱，唯一',
  `password_hash` varchar(255) NOT NULL COMMENT '密码哈希值',
  `real_name` varchar(100) DEFAULT NULL COMMENT '真实姓名',
  `role` enum('admin','teacher','assistant','student') DEFAULT 'teacher' COMMENT '主角色标识（冗余），与 user_roles 配合使用',
  `status` enum('active','inactive','suspended') DEFAULT 'active' COMMENT '账号状态：active=正常，inactive=停用，suspended=冻结',
  `avatar_url` varchar(500) DEFAULT NULL COMMENT '头像地址',
  `last_login_at` datetime DEFAULT NULL COMMENT '最后登录时间',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`),
  UNIQUE KEY `uk_email` (`email`),
  KEY `idx_role` (`role`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

CREATE TABLE `roles` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '角色主键ID',
  `name` varchar(50) NOT NULL COMMENT '角色标识，如 admin/teacher',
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
-- 2. 分类与标签
-- ----------------------------
CREATE TABLE `categories` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '分类主键ID',
  `name` varchar(100) NOT NULL COMMENT '分类名称',
  `description` text COMMENT '分类描述',
  `parent_id` int DEFAULT NULL COMMENT '父分类ID，NULL 表示顶级',
  `path` varchar(500) DEFAULT NULL COMMENT '路径如 /1/3/5/，便于一次查询子树',
  `level` int DEFAULT 0 COMMENT '层级深度，从0开始',
  `sort_order` int DEFAULT 0 COMMENT '显示排序',
  `is_active` tinyint(1) DEFAULT 1 COMMENT '是否启用：1=启用，0=停用',
  `created_by` int DEFAULT NULL COMMENT '创建人用户ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_parent_id` (`parent_id`),
  KEY `idx_path` (`path`(255)),
  KEY `idx_level` (`level`),
  KEY `idx_is_active` (`is_active`),
  CONSTRAINT `fk_cat_parent` FOREIGN KEY (`parent_id`) REFERENCES `categories` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_cat_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='题目分类表(树形)';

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
  `category_id` int DEFAULT NULL COMMENT '所属分类ID',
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
  KEY `idx_category_id` (`category_id`),
  KEY `idx_difficulty` (`difficulty`),
  KEY `idx_status` (`status`),
  KEY `idx_visibility` (`visibility`),
  KEY `idx_created_by` (`created_by`),
  KEY `idx_published_at` (`published_at`),
  FULLTEXT KEY `ft_title_desc` (`title`,`description`),
  CONSTRAINT `fk_prob_category` FOREIGN KEY (`category_id`) REFERENCES `categories` (`id`) ON DELETE SET NULL,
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

CREATE TABLE `rule_comments` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '规则评论主键ID',
  `problem_id` int NOT NULL COMMENT '关联题目ID',
  `rule_version_id` int DEFAULT NULL COMMENT '关联规则版本ID',
  `parent_id` int DEFAULT NULL COMMENT '父评论ID，用于回复',
  `content` text NOT NULL COMMENT '评论内容',
  `comment_type` enum('general','suggestion','issue') DEFAULT 'general' COMMENT '评论类型：普通/建议/问题',
  `created_by` int NOT NULL COMMENT '评论人用户ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '评论创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_problem_id` (`problem_id`),
  KEY `idx_rule_version_id` (`rule_version_id`),
  KEY `idx_parent_id` (`parent_id`),
  KEY `idx_created_at` (`created_at`),
  CONSTRAINT `fk_rc_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rc_version` FOREIGN KEY (`rule_version_id`) REFERENCES `rule_versions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rc_parent` FOREIGN KEY (`parent_id`) REFERENCES `rule_comments` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_rc_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='规则评论表';

-- ----------------------------
-- 5. 规则模板
-- ----------------------------
CREATE TABLE `rule_templates` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '规则模板主键ID',
  `name` varchar(100) NOT NULL COMMENT '模板名称',
  `description` text COMMENT '模板描述与适用场景',
  `category` varchar(50) DEFAULT NULL COMMENT '模板分类，如 array/matrix/string',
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
  KEY `idx_category` (`category`),
  KEY `idx_use_count` (`use_count`),
  KEY `idx_rating` (`rating`),
  KEY `idx_is_active` (`is_active`),
  CONSTRAINT `fk_rt_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='规则模板表';

-- ----------------------------
-- 6. 规则质量
-- ----------------------------
CREATE TABLE `rule_validations` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '规则校验记录主键ID',
  `problem_id` int NOT NULL COMMENT '被校验的题目ID',
  `rule_version_id` int DEFAULT NULL COMMENT '被校验的规则版本ID',
  `validation_type` enum('completeness','consistency','conflict','similarity') NOT NULL COMMENT '校验类型',
  `validator_name` varchar(100) DEFAULT NULL COMMENT '校验器名称',
  `status` enum('passed','failed','warning') NOT NULL COMMENT '校验结果状态',
  `score` decimal(3,2) DEFAULT 0.00 COMMENT '本次校验得分',
  `result_summary` text COMMENT '结果摘要',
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
-- 7. 审计与个性化
-- ----------------------------
CREATE TABLE `operation_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '操作日志主键ID',
  `user_id` int DEFAULT NULL COMMENT '执行操作的用户ID',
  `session_id` varchar(128) DEFAULT NULL COMMENT '会话ID',
  `action` varchar(100) NOT NULL COMMENT '操作类型标识',
  `target_type` varchar(50) NOT NULL COMMENT '目标类型：problem/rule/template',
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

CREATE TABLE `user_favorites` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '收藏主键ID',
  `user_id` int NOT NULL COMMENT '用户ID',
  `target_type` enum('problem','template','category') NOT NULL COMMENT '收藏目标类型',
  `target_id` int NOT NULL COMMENT '收藏目标ID',
  `folder_name` varchar(100) DEFAULT 'default' COMMENT '收藏夹名称',
  `notes` text COMMENT '备注说明',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '收藏时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_target` (`user_id`,`target_type`,`target_id`),
  KEY `idx_user_folder` (`user_id`,`folder_name`),
  KEY `idx_target` (`target_type`,`target_id`),
  CONSTRAINT `fk_uf_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户收藏表';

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

-- ----------------------------
-- 9. 预留：测试用例（与现有或外部模块对接）
-- ----------------------------
CREATE TABLE `test_cases` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '测试用例主键ID',
  `title` varchar(255) DEFAULT NULL COMMENT '测试用例标题',
  `description` text COMMENT '测试用例描述',
  `input_data` json NOT NULL COMMENT '输入数据 JSON',
  `expected_output` json NOT NULL COMMENT '期望输出 JSON',
  `test_type` varchar(50) DEFAULT NULL COMMENT '用例类型，如 normal/boundary/error',
  `tags` json DEFAULT NULL COMMENT '用例标签 JSON',
  `difficulty` varchar(20) DEFAULT 'medium' COMMENT '用例难度',
  `is_active` tinyint(1) DEFAULT 1 COMMENT '是否有效',
  `created_by` varchar(100) DEFAULT NULL COMMENT '创建人标识（预留，与现有系统兼容）',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_test_type` (`test_type`),
  KEY `idx_difficulty` (`difficulty`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试用例表(预留)';

CREATE TABLE `test_case_sets` (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '题目-用例关联主键ID',
  `problem_id` int NOT NULL COMMENT '题目ID',
  `test_case_id` int NOT NULL COMMENT '测试用例ID',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '关联创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_problem_testcase` (`problem_id`,`test_case_id`),
  KEY `idx_test_case_id` (`test_case_id`),
  CONSTRAINT `fk_tcs_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_tcs_testcase` FOREIGN KEY (`test_case_id`) REFERENCES `test_cases` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='题目-测试用例关联表(预留)';

SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------
-- 初始化数据（可选）
-- ----------------------------
-- INSERT INTO roles (name, description) VALUES ('admin','管理员'),('teacher','教师'),('assistant','助教');
