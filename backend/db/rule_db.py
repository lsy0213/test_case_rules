"""
规则数据库操作模块，规则存储、查询、更新等功能。
存储标准格式的 JSON 规则，供测试数据生成模块调用。
"""

import re
import json
from typing import Optional, Dict, Any, List
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from db.session import SessionLocal
from db.models import Problem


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
    """规则数据库操作类"""

    def save_rule(
        self,
        problem_id: Any,
        rule_json: Dict[str, Any],
        created_by: str = "teacher",
        created_by_user_id: Optional[int] = None,
        set_status_draft: bool = False,
        problem_full_description: Optional[str] = None,
        problem_title: Optional[str] = None,
    ) -> Optional[int]:
        """
        保存规则到数据库。
        created_by: 创建者用户名（兼容旧逻辑）；created_by_user_id: 创建者用户ID，写入 problems.created_by。
        problem_full_description: 题目全文描述，若提供则写入 problems.description（下游格式规则无顶层 description，题目全文存表）。
        problem_title: 题目标题，若提供则写入 problems.title；下游格式无 title 字段，存库前会从 rule_json 中移除。
        """
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            # 下游格式无 title，存库前移除，避免下游接收失败
            if "title" in rule_json:
                rule_json = {k: v for k, v in rule_json.items() if k != "title"}
            rule_json_str = json.dumps(rule_json, ensure_ascii=False)
            # 题目表 description 优先用传入的全文；否则兼容旧规则中的顶层或 inputFormat.description
            description = problem_full_description if problem_full_description is not None else (
                rule_json.get("description", "")
                or (rule_json.get("inputFormat") or {}).get("description", "")
            )
            raw_title = (problem_title if problem_title is not None else rule_json.get("title")) or ""
            title = (raw_title[:200]) if raw_title else ""
            creator_id = created_by_user_id if created_by_user_id is not None else 1

            db_id = normalize_problem_id(problem_id)
            if db_id:
                prob = db.scalars(select(Problem).where(Problem.id == db_id)).first()
                if prob:
                    rule_json["problemId"] = str(db_id)
                    prob.rule_json = rule_json
                    if problem_title is not None:
                        prob.title = title or ""
                    # 仅当显式传入题目全文时更新 description，避免用 inputFormat 的短描述覆盖
                    if problem_full_description is not None:
                        prob.description = description or ""
                    prob.updated_at = datetime.utcnow()
                    if set_status_draft:
                        prob.status = "draft"
                    db.commit()
                    return db_id

            # 新增：显式设为草稿，便于「我的草稿」等筛选
            prob = Problem(
                title=title,
                description=description or "",
                rule_json=rule_json,
                created_by=creator_id,
                is_active=True,
                status="draft",
                visibility="private",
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
            return None
        finally:
            if db:
                SessionLocal.remove()

    def get_rule(self, problem_id: Any) -> Optional[Dict[str, Any]]:
        """
        从数据库获取规则。
        problem_id: 题目ID（数字或字符串）。
        返回: 规则 JSON 字典，不存在则 None。
        """
        db: Optional[Session] = None
        try:
            db_id = normalize_problem_id(problem_id)
            if not db_id:
                return None
            db = SessionLocal()
            prob = db.scalars(
                select(Problem).where(
                    Problem.id == db_id,
                    Problem.is_active == True,
                    Problem.rule_json.is_not(None),
                )
            ).first()
            if not prob or not prob.rule_json:
                return None
            rule_data = prob.rule_json if isinstance(prob.rule_json, dict) else json.loads(prob.rule_json)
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

    def list_rules(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """列出所有有效且含 rule_json 的题目规则。"""
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            stmt = (
                select(Problem)
                .where(Problem.is_active == True, Problem.rule_json.is_not(None))
                .order_by(desc(Problem.updated_at))
                .limit(limit)
                .offset(offset)
            )
            rows = db.scalars(stmt).all()
            rules = []
            for row in rows:
                rj = row.rule_json
                if isinstance(rj, str):
                    rj = json.loads(rj)
                rj["problemId"] = str(row.id)
                created_at = row.created_at
                updated_at = row.updated_at
                rules.append({
                    "problemId": str(row.id),
                    "id": row.id,
                    "title": row.title or ((rj.get("inputFormat") or {}).get("description", "")[:200] or ""),
                    "description": row.description or "",
                    "rule": rj,
                    "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S") if created_at and hasattr(created_at, "strftime") else str(created_at or ""),
                    "updated_at": updated_at.strftime("%Y-%m-%d %H:%M:%S") if updated_at and hasattr(updated_at, "strftime") else str(updated_at or ""),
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
        """更新规则，内部调用 save_rule。"""
        return self.save_rule(problem_id, rule_json) is not None

    def delete_rule(self, problem_id: Any) -> bool:
        """软删除：将 is_active 置为 0。"""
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
