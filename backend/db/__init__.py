"""
数据库访问包。

子模块职责划分：
    session         SQLAlchemy 引擎与 Session 工厂
    models          ORM 模型（与 schema/test_case_db_schema.sql 对齐）
    user_db         用户/角色/登录相关
    rule_db         problems.rule_json 当前生效规则
    query_helpers   学科/章节/标签/题目元数据/解析日志/系统配置/仪表盘
    extra_queries   规则模板、版本快照、校验记录、相似度
    operation_log_db 操作审计日志
    schema/         可执行 SQL：建表 + 历史迁移
"""
