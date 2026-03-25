"""
SQLAlchemy 查询辅助：供 app 使用的分类、标签、题目元数据、解析日志、系统配置、仪表盘等。
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, date
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select, delete, exists
from sqlalchemy.orm import Session

from db.session import SessionLocal
from db.models import (
    Category,
    Tag,
    ProblemTag,
    Problem,
    ParsingLog,
    RuleVersion,
    RuleValidation,
    SystemConfig,
)


def serialize_dt(v):
    if v is not None and hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return v


def list_categories() -> List[Dict[str, Any]]:
    """题目分类列表 id, name；仅 is_active=1，按 sort_order DESC, id ASC。"""
    try:
        db = SessionLocal()
        try:
            stmt = (
                select(Category.id, Category.name)
                .where(Category.is_active == True)
                .order_by(desc(Category.sort_order), Category.id)
            )
            rows = db.execute(stmt).all()
            return [{"id": r.id, "name": r.name} for r in rows]
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"list_categories: {e}")
        return []


# 默认建议标签（列表为空或过少时预置，便于编辑时可选）
DEFAULT_TAG_NAMES = [
    "数组", "矩阵", "字符串", "表达式约束", "多行输入",
    "排序", "图论/树", "算法", "模拟", "数学", "动态规划", "贪心", "搜索", "数据结构",
]


def ensure_default_tags(db: Session) -> None:
    """若标签表为空或很少，则预置默认标签（仅插入不存在的）。"""
    try:
        count = db.scalar(select(func.count()).select_from(Tag))
        if count >= 10:
            return
        for name in DEFAULT_TAG_NAMES:
            if not name or not name.strip():
                continue
            existing = db.scalars(select(Tag).where(Tag.name == name)).first()
            if not existing:
                db.add(Tag(name=name.strip(), color="#1890ff", use_count=0))
        db.commit()
    except Exception as e:
        print(f"ensure_default_tags 失败（可忽略）: {e}")
        try:
            db.rollback()
        except Exception:
            pass


def list_tags() -> List[Dict[str, Any]]:
    """标签列表 id, name, color；按 use_count DESC, id ASC。标签过少时先预置默认标签。"""
    try:
        db = SessionLocal()
        try:
            ensure_default_tags(db)
            stmt = (
                select(Tag.id, Tag.name, Tag.color)
                .order_by(desc(Tag.use_count), Tag.id)
            )
            rows = db.execute(stmt).all()
            out = []
            for r in rows:
                out.append({
                    "id": r.id,
                    "name": r.name,
                    "color": r.color or "#1890ff",
                })
            return out
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"list_tags: {e}")
        return []


def set_problem_tags(problem_id: int, tag_ids: List[int]) -> bool:
    """
    设置题目的标签（覆盖式）。更新 problem_tags 并同步 Tag.use_count。
    """
    try:
        pid = int(problem_id)
        tag_ids = [int(t) for t in tag_ids if t is not None]
    except (TypeError, ValueError):
        return False
    try:
        db = SessionLocal()
        try:
            old_links = db.execute(
                select(ProblemTag.tag_id).where(ProblemTag.problem_id == pid)
            ).all()
            old_tag_ids = {r[0] for r in old_links}
            new_tag_ids = set(tag_ids or [])

            to_remove = old_tag_ids - new_tag_ids
            if to_remove:
                db.execute(
                    delete(ProblemTag).where(
                        ProblemTag.problem_id == pid,
                        ProblemTag.tag_id.in_(to_remove),
                    )
                )
                for tag in db.scalars(select(Tag).where(Tag.id.in_(to_remove))).all():
                    tag.use_count = max(0, (tag.use_count or 0) - 1)

            to_add = new_tag_ids - old_tag_ids
            if to_add:
                for tid in to_add:
                    db.add(ProblemTag(problem_id=pid, tag_id=tid))
                for tag in db.scalars(select(Tag).where(Tag.id.in_(to_add))).all():
                    tag.use_count = (tag.use_count or 0) + 1

            db.commit()
            return True
        except Exception as e:
            db.rollback()
            print(f"set_problem_tags: {e}")
            return False
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"set_problem_tags 总体失败: {e}")
        return False


def create_tag(name: str, color: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """创建标签，返回 {id, name, color}；若名称已存在则返回已有标签。"""
    name = (name or "").strip()
    if not name:
        return None
    try:
        db = SessionLocal()
        try:
            tag = db.scalars(select(Tag).where(Tag.name == name)).first()
            if tag:
                return {"id": tag.id, "name": tag.name, "color": tag.color or "#1890ff"}
            tag = Tag(name=name, color=color or "#1890ff", use_count=0)
            db.add(tag)
            db.commit()
            db.refresh(tag)
            return {"id": tag.id, "name": tag.name, "color": tag.color or "#1890ff"}
        except Exception as e:
            db.rollback()
            print(f"create_tag: {e}")
            return None
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"create_tag 总体失败: {e}")
        return None


def get_problem_meta(problem_id: Any) -> Tuple[Optional[str], Optional[str], Optional[Dict], List[Dict]]:
    """
    返回 (status, visibility, category_dict, tags_list)。
    category_dict 为 {id, name} 或 None；tags_list 为 [{"id", "name", "color"}, ...]。
    """
    try:
        pid = int(problem_id)
    except (TypeError, ValueError):
        return None, None, None, []
    try:
        db = SessionLocal()
        try:
            prob = db.execute(
                select(Problem.status, Problem.visibility, Problem.category_id)
                .where(Problem.id == pid, Problem.is_active == True)
            ).first()
            status = prob[0] if prob else None
            visibility = prob[1] if prob else None
            category = None
            if prob and prob[2]:
                cat = db.execute(
                    select(Category.id, Category.name).where(Category.id == prob[2])
                ).first()
                if cat:
                    category = {"id": cat.id, "name": cat.name}
            tags_q = db.execute(
                select(Tag.id, Tag.name, Tag.color)
                .join(ProblemTag, ProblemTag.tag_id == Tag.id)
                .where(ProblemTag.problem_id == pid)
            ).all()
            tags = [
                {"id": t.id, "name": t.name, "color": t.color or "#1890ff"}
                for t in tags_q
            ]
            return status, visibility, category, tags
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"get_problem_meta: {e}")
        return None, None, None, []


def get_problem_description(problem_id: Any) -> Optional[str]:
    """按题目 id 从 problems 表取 description（题目全文），供详情/列表用。"""
    try:
        pid = int(problem_id)
    except (TypeError, ValueError):
        return None
    try:
        db = SessionLocal()
        try:
            row = db.execute(
                select(Problem.description).where(Problem.id == pid, Problem.is_active == True)
            ).first()
            return (row[0] or "") if row else None
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"get_problem_description: {e}")
        return None


def get_problem_title(problem_id: Any) -> Optional[str]:
    """按题目 id 从 problems 表取 title（下游格式规则无 title 字段，详情/列表从表取）。"""
    try:
        pid = int(problem_id)
    except (TypeError, ValueError):
        return None
    try:
        db = SessionLocal()
        try:
            row = db.execute(
                select(Problem.title).where(Problem.id == pid, Problem.is_active == True)
            ).first()
            return (row[0] or "") if row else None
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"get_problem_title: {e}")
        return None


def get_public_problem_ids(limit: int = 5000) -> List[str]:
    """
    获取所有有效且含规则的题目 id 列表（供外部测试数据生成模块发现题目，无需 token）。
    返回 id 的字符串列表，便于下游轮询 GET /api/rules/<id> 获取每条规则。
    """
    try:
        db = SessionLocal()
        try:
            stmt = (
                select(Problem.id)
                .where(Problem.is_active == True, Problem.rule_json.is_not(None))
                .order_by(Problem.id)
                .limit(limit)
            )
            rows = db.execute(stmt).all()
            return [str(r[0]) for r in rows]
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"get_public_problem_ids: {e}")
        return []


def get_problems_categories_tags(problem_ids: List[int]) -> Tuple[Dict[int, Dict], Dict[int, List[Dict]]]:
    """
    给定题目 id 列表，返回 (cat_map, tag_map)。
    cat_map[problem_id] = {id, name}; tag_map[problem_id] = [{id, name, color}, ...]。
    """
    if not problem_ids:
        return {}, {}
    try:
        db = SessionLocal()
        try:
            probs = db.execute(
                select(Problem.id, Problem.category_id)
                .where(Problem.id.in_(problem_ids), Problem.is_active == True)
            ).all()
            cat_ids = {p.category_id for p in probs if p.category_id}
            categories = {}
            if cat_ids:
                for c in db.execute(
                    select(Category.id, Category.name).where(Category.id.in_(cat_ids))
                ).all():
                    categories[c.id] = {"id": c.id, "name": c.name}
            cat_map = {}
            for p in probs:
                if p.category_id and p.category_id in categories:
                    cat_map[p.id] = categories[p.category_id]
            pt = db.execute(
                select(ProblemTag.problem_id, Tag.id, Tag.name, Tag.color)
                .join(Tag, ProblemTag.tag_id == Tag.id)
                .where(ProblemTag.problem_id.in_(problem_ids))
            ).all()
            tag_map = {}
            for r in pt:
                tag_map.setdefault(r.problem_id, []).append({
                    "id": r.id,
                    "name": r.name,
                    "color": r.color or "#1890ff",
                })
            return cat_map, tag_map
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"get_problems_categories_tags: {e}")
        return {}, {}


def write_parsing_log(
    problem_id: Optional[int],
    user_id: Optional[int],
    input_text: str,
    final_rule: Optional[Dict],
    status: str,
    error_message: Optional[str] = None,
    execution_time: Optional[int] = None,
    llm_calls: int = 0,
) -> None:
    """写入一条解析日志。"""
    try:
        db = SessionLocal()
        try:
            input_hash = hashlib.sha256((input_text or "").encode("utf-8")).hexdigest() if input_text else None
            final_rule_json = final_rule if isinstance(final_rule, (dict, list)) else None
            if final_rule_json is not None and not isinstance(final_rule_json, (dict, list)):
                final_rule_json = json.loads(final_rule_json) if isinstance(final_rule, str) else None
            log = ParsingLog(
                problem_id=problem_id,
                user_id=user_id,
                input_text=input_text or "",
                input_hash=input_hash,
                final_rule=final_rule_json,
                parsing_status=status,
                error_message=error_message,
                execution_time=execution_time,
                llm_calls=int(llm_calls or 0),
            )
            db.add(log)
            db.commit()
        except Exception as e:
            print(f"写入解析日志失败（可忽略）: {e}")
            db.rollback()
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"写入解析日志失败（可忽略）: {e}")


def get_config_effective(key: str, default: Any = None, data_type: str = "string") -> Any:
    """从 system_configs 读取 config_key 对应的有效值，按 data_type 转换；无则返回 default。"""
    try:
        db = SessionLocal()
        try:
            row = db.execute(
                select(SystemConfig.config_value, SystemConfig.data_type)
                .where(SystemConfig.config_key == key)
            ).first()
            if not row or row.config_value is None:
                return default
            raw = row.config_value
            dt = row.data_type or data_type
            if dt == "integer":
                return int(raw)
            if dt == "float":
                return float(raw)
            if dt == "boolean":
                return str(raw).lower() in ("1", "true", "yes")
            if dt == "json":
                return json.loads(raw)
            return str(raw)
        finally:
            SessionLocal.remove()
    except Exception:
        return default


def find_existing_problem_by_input(input_text: str) -> Optional[int]:
    """根据题目原文在 parsing_logs 中查找已有 problem_id（最近一次成功解析且 problem_id 非空）。"""
    if not input_text:
        return None
    try:
        db = SessionLocal()
        try:
            input_hash = hashlib.sha256(input_text.encode("utf-8")).hexdigest()
            row = db.execute(
                select(ParsingLog.problem_id)
                .where(
                    ParsingLog.input_hash == input_hash,
                    ParsingLog.problem_id.isnot(None),
                    ParsingLog.parsing_status == "success",
                )
                .order_by(desc(ParsingLog.id))
                .limit(1)
            ).first()
            return row[0] if row and row[0] else None
        finally:
            SessionLocal.remove()
    except Exception:
        return None


def get_latest_parsing_input(problem_id: int) -> Optional[str]:
    """获取某题目最近一次成功解析时的原始题目文本。"""
    try:
        db = SessionLocal()
        try:
            row = db.execute(
                select(ParsingLog.input_text)
                .where(
                    ParsingLog.problem_id == problem_id,
                    ParsingLog.parsing_status == "success",
                )
                .order_by(desc(ParsingLog.id))
                .limit(1)
            ).first()
            return row[0] if row and row[0] else None
        finally:
            SessionLocal.remove()
    except Exception:
        return None


def auto_categorize_and_tag(
    problem_id: int,
    category_name: str,
    tag_names: set,
) -> None:
    """
    根据规则结构为题目补充分类与标签。
    - 分类：按名称查找或创建 category，更新 problems.category_id
    - 标签：按名称查找或创建 tag，写入 problem_tags，并增加 tag.use_count
    """
    if not category_name and not tag_names:
        return
    try:
        db = SessionLocal()
        try:
            category_id = None
            if category_name:
                cat = db.scalars(select(Category).where(Category.name == category_name)).first()
                if not cat:
                    cat = Category(
                        name=category_name,
                        description=f"自动归类：{category_name}",
                        is_active=True,
                    )
                    db.add(cat)
                    db.flush()
                category_id = cat.id
                prob = db.scalars(
                    select(Problem).where(Problem.id == problem_id, Problem.is_active == True)
                ).first()
                if prob:
                    prob.category_id = category_id
            for name in tag_names or []:
                tag = db.scalars(select(Tag).where(Tag.name == name)).first()
                if not tag:
                    tag = Tag(name=name, color="#1890ff", use_count=0)
                    db.add(tag)
                    db.flush()
                existing = db.scalars(
                    select(ProblemTag).where(
                        ProblemTag.problem_id == problem_id,
                        ProblemTag.tag_id == tag.id,
                    )
                ).first()
                if not existing:
                    db.add(ProblemTag(problem_id=problem_id, tag_id=tag.id))
                tag.use_count = (tag.use_count or 0) + 1
            db.commit()
        except Exception as e:
            print(f"_auto_categorize_and_tag 失败（可忽略）: {e}")
            db.rollback()
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"_auto_categorize_and_tag 总体失败（可忽略）: {e}")


def dashboard_statistics() -> Dict[str, Any]:
    """仪表盘统计：含按日、按时间段的校验数据，用于折线图与饼图。"""
    data = {
        "total_problems": 0,
        "problems_by_category": [],
        "top_tags": [],
        "validations_by_status": [],
        "validations_by_type": [],
        "validations_by_date": [],
        "validations_by_period": [],
        "pending_validations": 0,
    }
    try:
        db = SessionLocal()
        try:
            cnt = db.scalar(
                select(func.count(Problem.id)).where(Problem.is_active == True)
            )
            data["total_problems"] = int(cnt or 0)
            cat_rows = db.execute(
                select(
                    func.coalesce(Category.name, "未分类").label("name"),
                    func.count(Problem.id).label("cnt"),
                )
                .select_from(Problem)
                .outerjoin(Category, Problem.category_id == Category.id)
                .where(Problem.is_active == True)
                .group_by(func.coalesce(Category.name, "未分类"))
                .order_by(desc(func.count(Problem.id)))
            ).all()
            data["problems_by_category"] = [{"name": r.name, "cnt": r.cnt} for r in cat_rows]
            top_tags = db.execute(
                select(Tag.name, Tag.use_count.label("cnt"))
                .order_by(desc(Tag.use_count), Tag.id)
                .limit(10)
            ).all()
            data["top_tags"] = [{"name": r.name, "cnt": r.cnt} for r in top_tags]
            v_status = db.execute(
                select(RuleValidation.status, func.count(RuleValidation.id).label("cnt"))
                .group_by(RuleValidation.status)
            ).all()
            data["validations_by_status"] = [{"status": r.status, "cnt": r.cnt} for r in v_status]
            v_type = db.execute(
                select(RuleValidation.validation_type, func.count(RuleValidation.id).label("cnt"))
                .group_by(RuleValidation.validation_type)
            ).all()
            data["validations_by_type"] = [{"validation_type": r.validation_type, "cnt": r.cnt} for r in v_type]

            # 按日统计（最近 30 天）- 折线图
            today = date.today()
            date_rows = db.execute(
                select(
                    func.date(RuleValidation.validated_at).label("d"),
                    func.count(RuleValidation.id).label("cnt"),
                )
                .where(
                    RuleValidation.validated_at.isnot(None),
                    RuleValidation.validated_at >= datetime.combine(today - timedelta(days=30), datetime.min.time()),
                )
                .group_by(func.date(RuleValidation.validated_at))
                .order_by(func.date(RuleValidation.validated_at))
            ).all()

            def to_date(v):
                if v is None:
                    return None
                return v.date() if hasattr(v, "date") and callable(getattr(v, "date")) else v
            day_map = {}
            for r in date_rows:
                if r.d is not None:
                    k = to_date(r.d)
                    if k is not None:
                        day_map[k] = r.cnt
            validations_by_date = []
            for i in range(30, -1, -1):
                d = today - timedelta(days=i)
                validations_by_date.append({"date": d.strftime("%Y-%m-%d"), "cnt": day_map.get(d, 0)})
            data["validations_by_date"] = validations_by_date

            # 按时间段统计（近7日 / 7-30日 / 30日以前）- 饼图
            now = datetime.utcnow()
            t7 = now - timedelta(days=7)
            t30 = now - timedelta(days=30)
            c_7 = (
                db.scalar(
                    select(func.count(RuleValidation.id)).where(RuleValidation.validated_at >= t7)
                ) or 0
            )
            c_30 = (
                db.scalar(
                    select(func.count(RuleValidation.id)).where(
                        RuleValidation.validated_at >= t30,
                        RuleValidation.validated_at < t7,
                    )
                ) or 0
            )
            c_old = (
                db.scalar(
                    select(func.count(RuleValidation.id)).where(RuleValidation.validated_at < t30)
                ) or 0
            )
            data["validations_by_period"] = [
                {"period": "近7日", "cnt": int(c_7)},
                {"period": "7-30日", "cnt": int(c_30)},
                {"period": "30日以前", "cnt": int(c_old)},
            ]

            has_passed = exists(
                select(RuleValidation.id).where(
                    RuleValidation.problem_id == Problem.id,
                    RuleValidation.status == "passed",
                )
            )
            pending = db.scalar(
                select(func.count(Problem.id)).where(Problem.is_active == True, ~has_passed)
            )
            data["pending_validations"] = int(pending or 0)
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"dashboard_statistics: {e}")
    return data


def get_latest_rule_version_id(problem_id: int) -> Optional[int]:
    """取 rule_versions 中该题目最新版本的 id。"""
    try:
        db = SessionLocal()
        try:
            row = db.execute(
                select(RuleVersion.id)
                .where(RuleVersion.problem_id == problem_id)
                .order_by(desc(RuleVersion.version_number), desc(RuleVersion.id))
                .limit(1)
            ).first()
            return row[0] if row else None
        finally:
            SessionLocal.remove()
    except Exception:
        return None


def update_rule_version_validation_status(version_id: int, status: str) -> bool:
    """更新 rule_versions.validation_status。"""
    try:
        db = SessionLocal()
        try:
            rv = db.scalars(select(RuleVersion).where(RuleVersion.id == version_id)).first()
            if rv:
                rv.validation_status = status
                db.commit()
                return True
        except Exception:
            db.rollback()
        finally:
            SessionLocal.remove()
    except Exception:
        pass
    return False


def publish_problem(problem_id: int, user_id: Optional[int]) -> int:
    """将题目发布：status=published, visibility=public, published_at=NOW(), published_by=user_id。返回受影响行数。"""
    try:
        db = SessionLocal()
        try:
            prob = db.scalars(
                select(Problem).where(Problem.id == problem_id, Problem.is_active == True)
            ).first()
            if not prob:
                return 0
            prob.status = "published"
            prob.visibility = "public"
            prob.published_at = datetime.utcnow()
            prob.published_by = user_id
            prob.updated_at = datetime.utcnow()
            db.commit()
            return 1
        except Exception:
            db.rollback()
            return 0
        finally:
            SessionLocal.remove()
    except Exception:
        return 0


def unpublish_problem(problem_id: int) -> int:
    """将题目撤销发布：status=draft, visibility=private, published_at=NULL, published_by=NULL。返回受影响行数。"""
    try:
        db = SessionLocal()
        try:
            prob = db.scalars(
                select(Problem).where(Problem.id == problem_id, Problem.is_active == True)
            ).first()
            if not prob:
                return 0
            prob.status = "draft"
            prob.visibility = "private"
            prob.published_at = None
            prob.published_by = None
            prob.updated_at = datetime.utcnow()
            db.commit()
            return 1
        except Exception:
            db.rollback()
            return 0
        finally:
            SessionLocal.remove()
    except Exception:
        return 0


def get_system_configs_bulk(keys: List[str]) -> Dict[str, Optional[Tuple[Optional[str], Optional[str]]]]:
    """批量获取 system_configs：key -> (config_value, data_type) 或 None。"""
    if not keys:
        return {}
    try:
        db = SessionLocal()
        try:
            rows = db.execute(
                select(SystemConfig.config_key, SystemConfig.config_value, SystemConfig.data_type)
                .where(SystemConfig.config_key.in_(keys))
            ).all()
            return {r.config_key: (r.config_value, r.data_type) for r in rows}
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"get_system_configs_bulk: {e}")
        return {}


def upsert_system_config(
    key: str,
    config_value: str,
    data_type: str,
    description: Optional[str] = None,
    updated_by: Optional[int] = None,
) -> bool:
    """插入或更新一条 system_configs 记录。"""
    try:
        db = SessionLocal()
        try:
            row = db.scalars(select(SystemConfig).where(SystemConfig.config_key == key)).first()
            if row:
                row.config_value = config_value
                row.data_type = data_type
                if description is not None:
                    row.description = description
                row.updated_by = updated_by
            else:
                db.add(SystemConfig(
                    config_key=key,
                    config_value=config_value,
                    data_type=data_type,
                    description=description or "",
                    updated_by=updated_by,
                ))
            db.commit()
            return True
        except Exception:
            db.rollback()
            return False
        finally:
            SessionLocal.remove()
    except Exception:
        return False


def list_my_drafts(user_id: int) -> List[Dict[str, Any]]:
    """当前用户创建的、状态为 draft 的题目列表。"""
    try:
        db = SessionLocal()
        try:
            rows = db.execute(
                select(Problem.id, Problem.title, Problem.description, Problem.created_at, Problem.updated_at)
                .where(
                    Problem.is_active == True,
                    Problem.status == "draft",
                    Problem.created_by == user_id,
                )
                .order_by(desc(Problem.updated_at))
            ).all()
            return [
                {
                    "id": r.id,
                    "title": r.title,
                    "description": r.description,
                    "created_at": serialize_dt(r.created_at),
                    "updated_at": serialize_dt(r.updated_at),
                }
                for r in rows
            ]
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"list_my_drafts: {e}")
        return []
