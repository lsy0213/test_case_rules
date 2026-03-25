"""与「题目主表 problems / 规则 JSON」之外的扩展表相关的数据库访问。
供后台 API、仪表盘、规则工作台等调用：

- **rule_templates**：可复用的规则模板（名称、分类、template_json、评分、使用次数等）。
- **rule_validations**：某次规则校验的结果（类型、分数、摘要、详情、建议等）。
- **rule_versions**：题目规则的历史快照（版本号、rule_json、哈希、变更说明等）。
- **rule_similarities**：题目两两之间的相似度（结构/语义等），用于推荐或去重。

与 sibling 模块的区别
---------------------
- rule_db：只管 ``problems`` 表里的 ``rule_json``（当前生效规则）。
- query_helpers：分类/标签/解析日志/系统配置/仪表盘聚合等通用查询。
- extra_queries：模板库、校验记录、版本线、相似度等「规则生态」扩展数据。

"""

from typing import List, Dict, Any, Optional
import json
import hashlib
from datetime import datetime

from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session

from db.session import SessionLocal
from db.models import RuleTemplate, RuleValidation, RuleVersion, RuleSimilarity, Problem


# ---------------------------------------------------------------------------
# 序列化
# ---------------------------------------------------------------------------


def serialize_model(obj) -> Dict[str, Any]:
    """
    将 SQLAlchemy 模型对象序列化为 dict，并格式化 datetime。
    """
    if obj is None:
        return {}
    out: Dict[str, Any] = {}
    for col in obj.__table__.columns:
        key = col.name
        v = getattr(obj, key)
        if hasattr(v, "strftime"):
            out[key] = v.strftime("%Y-%m-%d %H:%M:%S")
        else:
            out[key] = v
    return out


# ---------------------------------------------------------------------------
# rule_templates：模板列表、推荐、增删改、使用次数与评分
# ---------------------------------------------------------------------------


def list_templates(name: Optional[str] = None, category: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    """规则模板列表；可按名称模糊、分类精确筛选。"""
    try:
        db: Session = SessionLocal()
        stmt = select(RuleTemplate)
        if name:
            like = f"%{name}%"
            stmt = stmt.where(RuleTemplate.name.like(like))
        if category:
            stmt = stmt.where(RuleTemplate.category == category)
        stmt = stmt.order_by(desc(RuleTemplate.use_count), desc(RuleTemplate.rating), desc(RuleTemplate.id)).limit(limit)
        items = db.scalars(stmt).all()
        return [serialize_model(t) for t in items]
    except Exception as e:
        print(f"list_templates: {e}")
        return []
    finally:
        SessionLocal.remove()


def recommend_templates_by_problem(problem_id: Optional[int] = None, limit: int = 3) -> List[Dict[str, Any]]:
    """
    根据题目的分类、标签或输入变量结构推荐模板：
    - 优先按 problems.category_id 与 rule_templates.category 匹配
    - 若无匹配，则退化为按 use_count 排序的 TopN 模板
    """
    try:
        db: Session = SessionLocal()
        category_code: Optional[str] = None
        if problem_id is not None:
            try:
                pid = int(problem_id)
                prob = db.scalars(select(Problem).where(Problem.id == pid)).first()
                # 由于 categories.code 未在 ORM 中建模，这里暂不按 code 精确匹配，仅按 category_id 是否存在做简单区分
                if prob and prob.category_id:
                    category_code = str(prob.category_id)
            except ValueError:
                pass

        stmt = select(RuleTemplate).where(RuleTemplate.is_active == True)  # noqa: E712
        if category_code:
            # 目前 category 存储为字符串，如 array/matrix/number；此处简单匹配
            stmt = stmt.where(
                (RuleTemplate.category == category_code) | (RuleTemplate.category.is_(None))
            )
        stmt = stmt.order_by(desc(RuleTemplate.use_count), desc(RuleTemplate.id)).limit(limit)
        items = db.scalars(stmt).all()
        return [serialize_model(t) for t in items]
    except Exception as e:
        print(f"recommend_templates_by_problem: {e}")
        return []
    finally:
        SessionLocal.remove()


def get_template(tid: int) -> Optional[Dict[str, Any]]:
    """按主键读取单条规则模板。"""
    try:
        db: Session = SessionLocal()
        tpl = db.scalars(select(RuleTemplate).where(RuleTemplate.id == tid)).first()
        if not tpl:
            return None
        out = serialize_model(tpl)
        return out
    except Exception as e:
        print(f"get_template: {e}")
        return None
    finally:
        SessionLocal.remove()


# ---------------------------------------------------------------------------
# rule_validations：校验记录列表、单条查询、插入
# ---------------------------------------------------------------------------


def list_validations(
    validation_type: Optional[str] = None,
    status: Optional[str] = None,
    problem_id: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """分页/筛选查询 rule_validations 记录。"""
    try:
        db: Session = SessionLocal()
        stmt = select(RuleValidation)
        if problem_id:
            try:
                pid = int(problem_id)
                stmt = stmt.where(RuleValidation.problem_id == pid)
            except ValueError:
                pass
        if validation_type:
            stmt = stmt.where(RuleValidation.validation_type == validation_type)
        if status:
            stmt = stmt.where(RuleValidation.status == status)
        stmt = stmt.order_by(desc(RuleValidation.id)).limit(limit)
        items = db.scalars(stmt).all()
        return [serialize_model(v) for v in items]
    except Exception as e:
        print(f"list_validations: {e}")
        return []
    finally:
        SessionLocal.remove()


def get_validation(vid: int) -> Optional[Dict[str, Any]]:
    try:
        db: Session = SessionLocal()
        v = db.scalars(select(RuleValidation).where(RuleValidation.id == vid)).first()
        return serialize_model(v) if v else None
    except Exception as e:
        print(f"get_validation: {e}")
        return None
    finally:
        SessionLocal.remove()


def create_validation(
    problem_id: int,
    rule_version_id: Optional[int],
    validation_type: str,
    status: str,
    score: float,
    result_summary: str,
    result_details: Optional[Any] = None,
    suggestions: Optional[Any] = None,
    validated_by: Optional[int] = None,
) -> Optional[int]:
    """
    在 rule_validations 中插入一条规则校验记录，返回新纪录的 ID。
    """
    try:
        db: Session = SessionLocal()
        details_json = None
        if result_details is not None:
            try:
                details_json = json.dumps(result_details, ensure_ascii=False)
            except Exception:
                details_json = None
        suggestions_json = None
        if suggestions is not None:
            try:
                suggestions_json = json.dumps(suggestions, ensure_ascii=False)
            except Exception:
                suggestions_json = None

        v = RuleValidation(
            problem_id=problem_id,
            rule_version_id=rule_version_id,
            validation_type=validation_type,
            status=status,
            score=score,
            result_summary=result_summary,
            result_details=details_json,
            suggestions=suggestions_json,
            validated_by=validated_by,
        )
        db.add(v)
        db.commit()
        db.refresh(v)
        return v.id
    except Exception as e:
        print(f"create_validation: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return None
    finally:
        SessionLocal.remove()


def create_template(
    name: str,
    template_json: Any,
    category: Optional[str] = None,
    description: Optional[str] = None,
    created_by_user_id: Optional[int] = None,
    parameters: Optional[Any] = None,
    usage_example: Optional[str] = None,
    rating: Optional[float] = None,
    is_builtin: Optional[bool] = None,
) -> Optional[int]:
    """插入一条规则模板，返回新 id。"""
    try:
        db: Session = SessionLocal()
        tj = template_json
        if not isinstance(template_json, str):
            tj = json.dumps(template_json, ensure_ascii=False)
        cby = created_by_user_id if created_by_user_id is not None else 1
        params_val = None
        if parameters is not None:
            if isinstance(parameters, str):
                try:
                    params_val = json.loads(parameters) if parameters.strip() else None
                except json.JSONDecodeError:
                    params_val = None
            else:
                params_val = parameters
        tpl = RuleTemplate(
            name=name,
            category=category or None,
            description=description or None,
            template_json=tj,
            created_by=cby,
            parameters=params_val,
            usage_example=usage_example or None,
            rating=float(rating) if rating is not None else 0.00,
            is_builtin=bool(is_builtin) if is_builtin is not None else False,
        )
        db.add(tpl)
        db.commit()
        db.refresh(tpl)
        return tpl.id
    except Exception as e:
        print(f"create_template: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return None
    finally:
        SessionLocal.remove()


def update_template(
    tid: int,
    name: Optional[str] = None,
    template_json: Optional[Any] = None,
    category: Optional[str] = None,
    description: Optional[str] = None,
    is_active: Optional[bool] = None,
    parameters: Optional[Any] = None,
    usage_example: Optional[str] = None,
    rating: Optional[float] = None,
    is_builtin: Optional[bool] = None,
) -> bool:
    """更新一条规则模板记录。"""
    try:
        db: Session = SessionLocal()
        tpl = db.scalars(select(RuleTemplate).where(RuleTemplate.id == tid)).first()
        if not tpl:
            return False
        if name is not None:
            tpl.name = name
        if category is not None:
            tpl.category = category or None
        if description is not None:
            tpl.description = description or None
        if template_json is not None:
            tj = template_json
            if not isinstance(template_json, str):
                tj = json.dumps(template_json, ensure_ascii=False)
            tpl.template_json = tj
        if is_active is not None:
            tpl.is_active = bool(is_active)
        if parameters is not None:
            if isinstance(parameters, str):
                try:
                    tpl.parameters = json.loads(parameters) if parameters.strip() else None
                except json.JSONDecodeError:
                    pass
            else:
                tpl.parameters = parameters
        if usage_example is not None:
            tpl.usage_example = usage_example or None
        if rating is not None:
            tpl.rating = float(rating)
        if is_builtin is not None:
            tpl.is_builtin = bool(is_builtin)
        db.commit()
        return True
    except Exception as e:
        print(f"update_template: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return False
    finally:
        SessionLocal.remove()


def soft_delete_template(tid: int) -> bool:
    """逻辑删除模板：将 is_active 置为 False。"""
    try:
        db: Session = SessionLocal()
        tpl = db.scalars(select(RuleTemplate).where(RuleTemplate.id == tid)).first()
        if not tpl:
            return False
        tpl.is_active = False
        db.commit()
        return True
    except Exception as e:
        print(f"soft_delete_template: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return False
    finally:
        SessionLocal.remove()


def increment_template_use_count(tid: int) -> bool:
    """模板被应用时使用次数 +1。"""
    try:
        db: Session = SessionLocal()
        tpl = db.scalars(select(RuleTemplate).where(RuleTemplate.id == tid)).first()
        if not tpl:
            return False
        tpl.use_count = (tpl.use_count or 0) + 1
        db.commit()
        return True
    except Exception as e:
        print(f"increment_template_use_count: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return False
    finally:
        SessionLocal.remove()


def update_template_rating(tid: int, rating: float) -> bool:
    """更新模板用户评分（0-5，支持一位小数）。"""
    try:
        r = max(0.0, min(5.0, float(rating)))
        db: Session = SessionLocal()
        tpl = db.scalars(select(RuleTemplate).where(RuleTemplate.id == tid)).first()
        if not tpl:
            return False
        tpl.rating = round(r, 2)
        db.commit()
        return True
    except Exception as e:
        print(f"update_template_rating: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return False
    finally:
        SessionLocal.remove()


# ---------------------------------------------------------------------------
# rule_similarities：题目间规则相似度（查询、写入/更新）
# ---------------------------------------------------------------------------


def list_similarities_for_problem(problem_id: int, limit: int = 50) -> List[Dict[str, Any]]:
    """
    查询与指定题目有关的所有相似度记录，返回时带上另一题目的 title。
    problem_id_1 < problem_id_2 存储，故当前题目可能是 p1 或 p2。
    """
    try:
        db: Session = SessionLocal()
        pid = int(problem_id)
        stmt = (
            select(RuleSimilarity)
            .where(
                (RuleSimilarity.problem_id_1 == pid) | (RuleSimilarity.problem_id_2 == pid)
            )
            .order_by(desc(RuleSimilarity.similarity_score))
            .limit(limit)
        )
        rows = db.scalars(stmt).all()
        out = []
        for r in rows:
            other_id = r.problem_id_2 if r.problem_id_1 == pid else r.problem_id_1
            other = db.scalars(select(Problem).where(Problem.id == other_id)).first()
            out.append({
                'id': r.id,
                'problem_id_1': r.problem_id_1,
                'problem_id_2': r.problem_id_2,
                'other_problem_id': other_id,
                'other_title': other.title if other else f'题目 #{other_id}',
                'similarity_type': r.similarity_type,
                'similarity_score': float(r.similarity_score) if r.similarity_score is not None else 0,
                'comparison_details': r.comparison_details,
                'computed_at': r.computed_at.strftime("%Y-%m-%d %H:%M:%S") if r.computed_at and hasattr(r.computed_at, 'strftime') else str(r.computed_at or ''),
            })
        return out
    except Exception as e:
        print(f"list_similarities_for_problem: {e}")
        return []
    finally:
        SessionLocal.remove()


def add_or_update_similarity(
    problem_id_1: int,
    problem_id_2: int,
    similarity_type: str,
    similarity_score: float,
    comparison_details: Optional[Any] = None,
) -> bool:
    """插入或更新一条相似度记录（保证 problem_id_1 < problem_id_2）。"""
    try:
        p1, p2 = min(problem_id_1, problem_id_2), max(problem_id_1, problem_id_2)
        if p1 == p2:
            return False
        db: Session = SessionLocal()
        existing = db.scalars(
            select(RuleSimilarity).where(
                RuleSimilarity.problem_id_1 == p1,
                RuleSimilarity.problem_id_2 == p2,
                RuleSimilarity.similarity_type == similarity_type,
            )
        ).first()
        details_json = comparison_details
        if details_json is not None and not isinstance(details_json, str):
            try:
                details_json = json.dumps(details_json, ensure_ascii=False)
            except Exception:
                details_json = None
        score = max(0.0, min(1.0, float(similarity_score)))
        if existing:
            existing.similarity_score = score
            existing.comparison_details = details_json
            existing.computed_at = datetime.utcnow()
        else:
            rec = RuleSimilarity(
                problem_id_1=p1,
                problem_id_2=p2,
                similarity_type=similarity_type,
                similarity_score=score,
                comparison_details=details_json,
            )
            db.add(rec)
        db.commit()
        return True
    except Exception as e:
        print(f"add_or_update_similarity: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return False
    finally:
        SessionLocal.remove()


# ---------------------------------------------------------------------------
# rule_versions：规则历史快照（列表、新建版本、按版本 id 读取）
# ---------------------------------------------------------------------------


def list_versions(problem_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    """列出规则版本；可传 problem_id 只查某一题。"""
    try:
        db: Session = SessionLocal()
        stmt = select(RuleVersion)
        if problem_id:
            try:
                pid = int(problem_id)
                stmt = stmt.where(RuleVersion.problem_id == pid)
            except ValueError:
                pass
        stmt = stmt.order_by(desc(RuleVersion.id)).limit(limit)
        items = db.scalars(stmt).all()
        return [serialize_model(v) for v in items]
    except Exception as e:
        print(f"list_versions: {e}")
        return []
    finally:
        SessionLocal.remove()


def create_version(
    problem_id: int,
    rule_json: Any,
    created_by_user_id: int,
    change_type: str = 'minor',
    change_summary: Optional[str] = None,
    version_name: Optional[str] = None,
) -> Optional[int]:
    """为指定题目创建一条规则版本快照。"""
    try:
        db: Session = SessionLocal()
        # 计算下一个版本号
        max_ver = db.scalar(
            select(func.coalesce(func.max(RuleVersion.version_number), 0)).where(
                RuleVersion.problem_id == problem_id
            )
        )
        next_ver = int(max_ver or 0) + 1

        if isinstance(rule_json, str):
            payload = rule_json
        else:
            payload = json.dumps(rule_json, ensure_ascii=False)
        rule_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        vname = version_name or f"v{next_ver}"
        ctype = change_type or "minor"

        rv = RuleVersion(
            problem_id=problem_id,
            version_number=next_ver,
            version_name=vname,
            rule_json=payload,
            rule_hash=rule_hash,
            change_summary=change_summary or "",
            change_type=ctype,
            created_by=created_by_user_id or 1,
        )
        db.add(rv)
        db.commit()
        db.refresh(rv)
        return rv.id
    except Exception as e:
        print(f"create_version: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return None
    finally:
        SessionLocal.remove()


def get_version(vid: int) -> Optional[Dict[str, Any]]:
    """根据版本 ID 获取版本详情（含 rule_json 快照）。"""
    try:
        db: Session = SessionLocal()
        rv = db.scalars(select(RuleVersion).where(RuleVersion.id == vid)).first()
        if not rv:
            return None
        out = serialize_model(rv)
        # rule_json 列存的是 JSON 或字符串，根据类型做解析
        val = out.get("rule_json")
        if isinstance(val, str):
            try:
                out["rule_json"] = json.loads(val)
            except Exception:
                pass
        return out
    except Exception as e:
        print(f"get_version: {e}")
        return None
    finally:
        SessionLocal.remove()
