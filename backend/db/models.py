from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Enum,
    Boolean,
    ForeignKey,
    JSON,
    DECIMAL,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    username: str = Column(String(50), unique=True, nullable=False)
    email: str = Column(String(100), unique=True, nullable=False)
    password_hash: str = Column(String(255), nullable=False)
    real_name: Optional[str] = Column(String(100))
    status: str = Column(Enum("active", "inactive", "suspended"), default="active")
    avatar_url: Optional[str] = Column(String(500))
    last_login_at: Optional[datetime] = Column(DateTime)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Role(Base):
    __tablename__ = "roles"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    name: str = Column(String(50), unique=True, nullable=False)
    description: Optional[str] = Column(String(200))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)


class UserRole(Base):
    __tablename__ = "user_roles"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    user_id: int = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: int = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# 学科与章节
# ---------------------------------------------------------------------------


class Subject(Base):
    """学科目录表（admin 维护）。"""

    __tablename__ = "subjects"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    code: Optional[str] = Column(String(50))
    name: str = Column(String(100), unique=True, nullable=False)
    description: Optional[str] = Column(Text)
    sort_order: int = Column(Integer, default=0)
    is_active: bool = Column(Boolean, default=True)
    created_by: Optional[int] = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SubjectLead(Base):
    """学科 ↔ 课程负责人授权（admin 配置）。"""

    __tablename__ = "subject_leads"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    subject_id: int = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    user_id: int = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    granted_by: Optional[int] = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    granted_at: datetime = Column(DateTime, default=datetime.utcnow)


class Chapter(Base):
    """章节/知识点表（树形，归属于某个学科）。"""

    __tablename__ = "chapters"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    subject_id: int = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    name: str = Column(String(100), nullable=False)
    description: Optional[str] = Column(Text)
    parent_id: Optional[int] = Column(Integer, ForeignKey("chapters.id", ondelete="SET NULL"))
    path: Optional[str] = Column(String(500))
    level: int = Column(Integer, default=0)
    sort_order: int = Column(Integer, default=0)
    is_active: bool = Column(Boolean, default=True)
    created_by: Optional[int] = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Tag(Base):
    __tablename__ = "tags"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    name: str = Column(String(50), unique=True, nullable=False)
    color: Optional[str] = Column(String(7), default="#1890ff")
    description: Optional[str] = Column(Text)
    use_count: int = Column(Integer, default=0)
    created_by: Optional[int] = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ProblemTag(Base):
    __tablename__ = "problem_tags"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    problem_id: int = Column(Integer, ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    tag_id: int = Column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), nullable=False)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)


class Problem(Base):
    __tablename__ = "problems"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    title: str = Column(String(200), nullable=False)
    description: str = Column(Text, nullable=False)
    input_format: Optional[str] = Column(Text)
    output_format: Optional[str] = Column(Text)
    sample_input: Optional[str] = Column(Text)
    sample_output: Optional[str] = Column(Text)
    rule_json = Column(JSON)
    rule_version: int = Column(Integer, default=1)
    subject_id: Optional[int] = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"))
    chapter_id: Optional[int] = Column(Integer, ForeignKey("chapters.id", ondelete="SET NULL"))
    difficulty: str = Column(Enum("easy", "medium", "hard"), default="medium")
    complexity_score = Column(DECIMAL(3, 2), default=0.00)
    status: str = Column(
        Enum("draft", "under_review", "published", "archived"), default="draft"
    )
    visibility: str = Column(
        Enum("private", "team", "public"), default="private"
    )
    created_by: int = Column(Integer, ForeignKey("users.id"), nullable=False)
    updated_by: Optional[int] = Column(Integer, ForeignKey("users.id"))
    published_by: Optional[int] = Column(Integer, ForeignKey("users.id"))
    published_at: Optional[datetime] = Column(DateTime)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active: bool = Column(Boolean, default=True)


class RuleVersion(Base):
    __tablename__ = "rule_versions"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    problem_id: int = Column(Integer, ForeignKey("problems.id"), nullable=False)
    version_number: int = Column(Integer, nullable=False)
    version_name: Optional[str] = Column(String(100))
    rule_json = Column(JSON, nullable=False)
    rule_hash: Optional[str] = Column(String(64))
    change_summary: Optional[str] = Column(Text)
    change_type: str = Column(
        Enum("major", "minor", "patch"), default="minor", nullable=False
    )
    quality_score = Column(DECIMAL(3, 2), default=0.00)
    completeness_score = Column(DECIMAL(3, 2), default=0.00)
    validation_status: str = Column(
        Enum("pending", "passed", "failed"), default="pending"
    )
    created_by: int = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)


class RuleTemplate(Base):
    __tablename__ = "rule_templates"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    name: str = Column(String(100), nullable=False)
    description: Optional[str] = Column(Text)
    category: Optional[str] = Column(String(50))
    subject_id: Optional[int] = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"))
    template_json = Column(JSON, nullable=False)
    parameters = Column(JSON)
    usage_example: Optional[str] = Column(Text)
    use_count: int = Column(Integer, default=0)
    rating = Column(DECIMAL(3, 2), default=0.00)
    is_active: bool = Column(Boolean, default=True)
    is_builtin: bool = Column(Boolean, default=False)
    created_by: int = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class RuleSimilarity(Base):
    __tablename__ = "rule_similarities"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    problem_id_1: int = Column(Integer, ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    problem_id_2: int = Column(Integer, ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    similarity_type: str = Column(
        Enum("structure", "semantic", "text"), nullable=False, default="structure"
    )
    similarity_score = Column(DECIMAL(3, 2), nullable=False)
    comparison_details = Column(JSON)
    computed_at: datetime = Column(DateTime, default=datetime.utcnow)


class RuleValidation(Base):
    __tablename__ = "rule_validations"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    problem_id: int = Column(Integer, ForeignKey("problems.id"), nullable=False)
    rule_version_id: Optional[int] = Column(Integer, ForeignKey("rule_versions.id"))
    validation_type: str = Column(
        Enum("completeness", "consistency", "conflict", "similarity", "llm"),
        nullable=False,
    )
    status: str = Column(
        Enum("passed", "failed", "warning"), nullable=False, default="warning"
    )
    score = Column(DECIMAL(5, 2), nullable=False)
    result_summary: str = Column(String(500), nullable=False)
    result_details = Column(JSON)
    suggestions = Column(JSON)
    validated_by: Optional[int] = Column(Integer, ForeignKey("users.id"))
    validated_at: datetime = Column(DateTime, default=datetime.utcnow)


class ParsingLog(Base):
    __tablename__ = "parsing_logs"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    problem_id: Optional[int] = Column(Integer, ForeignKey("problems.id"))
    user_id: Optional[int] = Column(Integer, ForeignKey("users.id"))
    input_text: str = Column(Text, nullable=False)
    input_hash: Optional[str] = Column(String(64))
    final_rule = Column(JSON)
    parsing_status: str = Column(
        Enum("success", "partial", "failed"), nullable=False, default="success"
    )
    error_message: Optional[str] = Column(Text)
    execution_time: Optional[int] = Column(Integer)
    llm_calls: int = Column(Integer, default=0)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)


class OperationLog(Base):
    __tablename__ = "operation_logs"

    id: int = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Optional[int] = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    session_id: Optional[str] = Column(String(128))
    action: str = Column(String(100), nullable=False)
    target_type: str = Column(String(50), nullable=False)
    target_id: Optional[int] = Column(Integer)
    method: Optional[str] = Column(String(10))
    url: Optional[str] = Column(String(500))
    user_agent: Optional[str] = Column(Text)
    ip_address: Optional[str] = Column(String(45))
    request_data = Column(JSON)
    execution_time: Optional[int] = Column(Integer)
    status_code: Optional[int] = Column(Integer)
    created_at: datetime = Column(DateTime, default=datetime.utcnow)


class SystemConfig(Base):
    __tablename__ = "system_configs"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    config_key: str = Column(String(100), unique=True, nullable=False)
    config_value: Optional[str] = Column(Text)
    description: Optional[str] = Column(Text)
    data_type: str = Column(
        Enum("string", "integer", "float", "boolean", "json"),
        default="string",
    )
    is_public: bool = Column(Boolean, default=False)
    updated_by: Optional[int] = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: datetime = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
