"""操作日志写入与查询（operation_logs 表）"""
import json
from typing import Any, Dict, List, Optional

from sqlalchemy import select, desc

from db.session import SessionLocal
from db.models import OperationLog, User


def add_log(
    action: str,
    target_type: str,
    target_id: Optional[int] = None,
    user_id: Optional[int] = None,
    method: Optional[str] = None,
    url: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    request_data: Optional[Dict[str, Any]] = None,
    status_code: Optional[int] = None,
    execution_time: Optional[int] = None,
) -> bool:
    try:
        db = SessionLocal()
        try:
            req_data = None
            if request_data is not None:
                if isinstance(request_data, (dict, list)):
                    req_data = request_data
                elif isinstance(request_data, str):
                    try:
                        req_data = json.loads(request_data)
                    except Exception:
                        req_data = {"raw": request_data}
                else:
                    req_data = {"raw": str(request_data)}
            log = OperationLog(
                user_id=user_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                method=method,
                url=url[:500] if url else None,
                ip_address=ip_address,
                user_agent=user_agent[:500] if user_agent else None,
                request_data=req_data,
                status_code=status_code,
                execution_time=execution_time,
            )
            db.add(log)
            db.commit()
            return True
        except Exception as e:
            print(f"写入操作日志失败: {e}")
            db.rollback()
            return False
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"写入操作日志失败: {e}")
        return False


def row_to_dict(row: OperationLog) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for col in row.__table__.columns:
        key = col.name
        v = getattr(row, key)
        if hasattr(v, "strftime"):
            out[key] = v.strftime("%Y-%m-%d %H:%M:%S")
        else:
            out[key] = v
    return out


def list_logs(
    limit: int = 50,
    offset: int = 0,
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    user_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    try:
        db = SessionLocal()
        try:
            stmt = select(OperationLog)
            if action:
                stmt = stmt.where(OperationLog.action == action)
            if target_type:
                stmt = stmt.where(OperationLog.target_type == target_type)
            if user_id is not None:
                stmt = stmt.where(OperationLog.user_id == user_id)
            stmt = stmt.order_by(desc(OperationLog.id)).limit(limit).offset(offset)
            rows = db.scalars(stmt).all()
            return [row_to_dict(r) for r in rows]
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"查询操作日志失败: {e}")
        return []


def list_exports(limit: int = 100) -> List[Dict[str, Any]]:
    """
    导出记录列表：从 operation_logs 里筛选 action 为 export_rule 或 export，
    并联表 users 取出用户名。
    """
    try:
        db = SessionLocal()
        try:
            stmt = (
                select(
                    OperationLog.id,
                    OperationLog.user_id,
                    User.username.label("user_name"),
                    OperationLog.action,
                    OperationLog.target_type,
                    OperationLog.target_id,
                    OperationLog.request_data,
                    OperationLog.created_at,
                )
                .outerjoin(User, OperationLog.user_id == User.id)
                .where(OperationLog.action.in_(["export_rule", "export"]))
                .order_by(desc(OperationLog.id))
                .limit(limit)
            )
            rows = db.execute(stmt).all()
            result: List[Dict[str, Any]] = []
            for r in rows:
                created = r.created_at
                created_str = (
                    created.strftime("%Y-%m-%d %H:%M:%S")
                    if created and hasattr(created, "strftime")
                    else str(created or "")
                )
                problem_id = None
                fmt_from_req: str | None = None
                raw_req = r.request_data
                if raw_req:
                    try:
                        data = (
                            json.loads(raw_req)
                            if isinstance(raw_req, str)
                            else raw_req
                        )
                        pid = data.get("problem_id") or data.get("problemId")
                        if pid is not None:
                            problem_id = str(pid)
                        # 优先读请求里真正记录的 format（json / yaml / xml / zip 等）
                        raw_fmt = (data.get("format") or "").strip().lower()
                        if raw_fmt:
                            fmt_from_req = raw_fmt
                    except Exception:
                        pass
                # 请求里没有 format 字段时，回退按 action 粗略推断
                fmt = fmt_from_req or (
                    "json" if r.action == "export_rule" else "zip"
                )
                result.append(
                    {
                        "id": r.id,
                        "user_id": r.user_id,
                        "user_name": r.user_name,
                        "problem_id": problem_id,
                        "format": fmt,
                        "created_at": created_str,
                    }
                )
            return result
        finally:
            SessionLocal.remove()
    except Exception as e:
        print(f"查询导出记录失败: {e}")
        return []
