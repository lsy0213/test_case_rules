"""
规则数据库操作模块。

只负责 ``problems.rule_json`` —— 即「当前生效规则」的存取，供 API 与
测试数据生成模块（外部）调用。规则的历史快照、模板、校验、相似度等扩展数据
请走 ``db.extra_queries``；用户/学科/章节/标签等元数据走 ``db.query_helpers``。
"""

import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from db.models import Problem
from db.session import SessionLocal


def _as_dict(v: Any) -> Dict[str, Any]:
    """嵌套 JSON 字段若被存成 list/tuple，避免链式 .get 报错。"""
    return v if isinstance(v, dict) else {}


def normalize_problem_id(problem_id: Any) -> Optional[int]:
    """将 problem_id（数字或字符串）规范化为整数 ID，无法解析时返回 None。"""
    if problem_id is None:
        return None
    try:
        if isinstance(problem_id, str):
            numbers = re.findall(r"\d+", problem_id)
            if numbers:
                return int(numbers[-1])
            return int(problem_id)
        return int(problem_id)
    except Exception:
        return None


class RuleDB:
    """规则数据库操作类（围绕 problems 表的 rule_json 字段）。"""

    def save_rule(
        self,
        problem_id: Any,
        rule_json: Dict[str, Any],
        created_by: str = "teacher",  # noqa: ARG002 — 兼容旧签名
        created_by_user_id: Optional[int] = None,
        set_status_draft: bool = False,
        problem_full_description: Optional[str] = None,
        problem_title: Optional[str] = None,
        subject_id: Optional[int] = None,
        chapter_id: Optional[int] = None,
        raise_on_error: bool = False,
    ) -> Optional[int]:
        """
        保存规则到 problems 表。

        参数说明：
        - ``created_by_user_id``：写入 problems.created_by；新建题目时使用。
        - ``problem_full_description``：题目全文，写入 problems.description；
          下游规则格式没有顶层 description，所以题面正文存表里。
        - ``problem_title``：题目标题，写入 problems.title；
          下游格式无 title，存库前会从 rule_json 中剥掉。
        - ``set_status_draft``：复用历史题目时，是否把状态强制改回草稿。
        - ``subject_id`` / ``chapter_id``：题目所属学科与章节。
          新建题目时会直接写入；复用已有题目时，仅在当前对应字段为空时
          才补写，避免把用户之前在详情页显式归类好的结果被覆盖。
        """
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            if not isinstance(rule_json, dict):
                if isinstance(rule_json, str):
                    try:
                        rule_json = json.loads(rule_json) if rule_json.strip() else {}
                    except Exception:
                        return None
                else:
                    return None

            if "title" in rule_json:
                rule_json = {k: v for k, v in rule_json.items() if k != "title"}

            description = (
                problem_full_description
                if problem_full_description is not None
                else (
                    rule_json.get("description", "")
                    or _as_dict(rule_json.get("inputFormat")).get("description", "")
                )
            )
            raw_title = (
                problem_title
                if problem_title is not None
                else rule_json.get("title")
            ) or ""
            title = raw_title[:200] if raw_title else ""
            creator_id = created_by_user_id if created_by_user_id is not None else 1

            sid_int: Optional[int]
            cid_int: Optional[int]
            try:
                sid_int = int(subject_id) if subject_id not in (None, "",) else None
            except (TypeError, ValueError):
                sid_int = None
            try:
                cid_int = int(chapter_id) if chapter_id not in (None, "",) else None
            except (TypeError, ValueError):
                cid_int = None

            db_id = normalize_problem_id(problem_id)
            if db_id:
                prob = db.scalars(select(Problem).where(Problem.id == db_id)).first()
                if prob:
                    rule_json["problemId"] = str(db_id)
                    prob.rule_json = rule_json
                    if problem_title is not None:
                        prob.title = title or ""
                    # 仅当显式传入题目全文时才覆盖 description，避免被 inputFormat 短描述顶掉
                    if problem_full_description is not None:
                        prob.description = description or ""
                    # 仅在当前未归类时才补写学科/章节，避免覆盖用户在详情页的显式归类
                    if sid_int is not None and prob.subject_id is None:
                        prob.subject_id = sid_int
                    if cid_int is not None and prob.chapter_id is None:
                        prob.chapter_id = cid_int
                    prob.updated_at = datetime.utcnow()
                    if set_status_draft:
                        prob.status = "draft"
                    db.commit()
                    return db_id

            prob = Problem(
                title=title,
                description=description or "",
                rule_json=rule_json,
                created_by=creator_id,
                is_active=True,
                status="draft",
                visibility="private",
                subject_id=sid_int,
                chapter_id=cid_int,
            )
            db.add(prob)
            db.commit()
            db.refresh(prob)
            db_id = prob.id
            rule_json["problemId"] = str(db_id)
            prob.rule_json = rule_json
            db.commit()
            return db_id
        except Exception as e:
            print(f"保存规则失败: {e}")
            import traceback
            traceback.print_exc()
            if db:
                try:
                    db.rollback()
                except Exception:
                    pass
            if raise_on_error:
                raise
            return None
        finally:
            if db:
                SessionLocal.remove()

    def get_rule(self, problem_id: Any) -> Optional[Dict[str, Any]]:
        """读取某题的当前规则；不存在或软删除返回 None。"""
        db: Optional[Session] = None
        try:
            db_id = normalize_problem_id(problem_id)
            if not db_id:
                return None
            db = SessionLocal()
            prob = db.scalars(
                select(Problem).where(
                    Problem.id == db_id,
                    Problem.is_active == True,  # noqa: E712
                    Problem.rule_json.is_not(None),
                )
            ).first()
            if not prob or not prob.rule_json:
                return None
            rule_data = (
                prob.rule_json
                if isinstance(prob.rule_json, dict)
                else json.loads(prob.rule_json)
            )
            rule_data["problemId"] = str(prob.id)
            return rule_data
        except Exception as e:
            print(f"获取规则失败: {e}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            if db:
                SessionLocal.remove()

    def list_rules(
        self,
        limit: int = 100,
        offset: int = 0,
        published_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """列出有效且含 rule_json 的题目规则（按更新时间倒序）。

        - published_only=True：仅「已发布」题目，供「题目列表」题库展示；草稿仅在「我的草稿」。
        - published_only=False：含草稿等，供相似度比对等内部逻辑。
        """
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            stmt = (
                select(Problem)
                .where(
                    Problem.is_active == True,  # noqa: E712
                    Problem.rule_json.is_not(None),
                )
            )
            if published_only:
                stmt = stmt.where(Problem.status == "published")
            stmt = stmt.order_by(desc(Problem.updated_at)).limit(limit).offset(offset)
            rows = db.scalars(stmt).all()
            rules: List[Dict[str, Any]] = []
            for row in rows:
                rj = row.rule_json
                if isinstance(rj, str):
                    try:
                        rj = json.loads(rj)
                    except Exception:
                        continue
                if not isinstance(rj, dict):
                    continue
                rj["problemId"] = str(row.id)
                created_at = row.created_at
                updated_at = row.updated_at
                rules.append({
                    "problemId": str(row.id),
                    "id": row.id,
                    "title": row.title or (
                        _as_dict(rj.get("inputFormat")).get("description", "")[:200]
                        or ""
                    ),
                    "description": row.description or "",
                    "rule": rj,
                    "created_at": (
                        created_at.strftime("%Y-%m-%d %H:%M:%S")
                        if created_at and hasattr(created_at, "strftime")
                        else str(created_at or "")
                    ),
                    "updated_at": (
                        updated_at.strftime("%Y-%m-%d %H:%M:%S")
                        if updated_at and hasattr(updated_at, "strftime")
                        else str(updated_at or "")
                    ),
                    "created_by": row.created_by,
                })
            return rules
        except Exception as e:
            print(f"列出规则失败: {e}")
            return []
        finally:
            if db:
                SessionLocal.remove()

    def update_rule(self, problem_id: Any, rule_json: Dict[str, Any]) -> bool:
        """更新规则，本质上复用 save_rule。"""
        return self.save_rule(problem_id, rule_json) is not None

    def delete_rule(self, problem_id: Any) -> bool:
        """软删除题目：将 problems.is_active 置为 False。"""
        db: Optional[Session] = None
        try:
            db_id = normalize_problem_id(problem_id)
            if not db_id:
                return False
            db = SessionLocal()
            prob = db.scalars(select(Problem).where(Problem.id == db_id)).first()
            if not prob:
                return False
            prob.is_active = False
            prob.updated_at = datetime.utcnow()
            db.commit()
            return True
        except Exception as e:
            print(f"删除规则失败: {e}")
            if db:
                try:
                    db.rollback()
                except Exception:
                    pass
            return False
        finally:
            if db:
                SessionLocal.remove()


rule_db = RuleDB()
