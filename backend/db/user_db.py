"""
用户数据库操作模块，用户查询、验证、注册、更新等功能。
"""

from datetime import datetime
from typing import Optional, Dict, Any

from werkzeug.security import check_password_hash, generate_password_hash
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.session import SessionLocal
from db.models import User, Role, UserRole


class UserDB:
    """用户数据库操作类（SQLAlchemy 实现）"""

    def get_user_primary_role(self, db: Session, user_id: int) -> str:
        """从 user_roles 和 roles 取用户第一个角色名，若无则返回 teacher"""
        try:
            stmt = (
                select(Role.name)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == user_id)
                .order_by(UserRole.id)
                .limit(1)
            )
            row = db.execute(stmt).first()
            return row[0] if row else "teacher"
        except Exception:
            return "teacher"

    def user_to_dict(self, user: User, db: Session) -> Dict[str, Any]:
        """将 User 模型转为字典，并附加 role、格式化时间。"""
        if not user:
            return {}
        role = self.get_user_primary_role(db, user.id)
        d = {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "password_hash": user.password_hash,
            "real_name": user.real_name,
            "status": user.status,
            "avatar_url": user.avatar_url,
            "role": role,
        }
        if user.last_login_at and hasattr(user.last_login_at, "strftime"):
            d["last_login_at"] = user.last_login_at.strftime("%Y-%m-%d %H:%M:%S")
        else:
            d["last_login_at"] = user.last_login_at
        return d

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """
        根据用户名查询用户（仅 status='active'）。
        返回的 user 会包含 role：来自 user_roles + roles 的第一个角色，若无则为 'teacher'。
        """
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            user = db.scalars(
                select(User).where(User.username == username, User.status == "active")
            ).first()
            if not user:
                return None
            return self.user_to_dict(user, db)
        except Exception as e:
            print(f"查询用户失败: {e}")
            return None
        finally:
            if db:
                SessionLocal.remove()

    def verify_password(
        self, username: str, password: str
    ) -> Optional[Dict[str, Any]]:
        """
        验证用户名和密码。
        成功返回用户信息字典，否则返回 None。
        """
        user = self.get_user_by_username(username)
        if not user:
            return None
        password_hash = user.get("password_hash", "")
        if password_hash == password:
            return user
        if check_password_hash(password_hash, password):
            return user
        return None

    def update_last_login(self, username: str) -> None:
        """更新用户最后登录时间（字段 last_login_at）"""
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            user = db.scalars(select(User).where(User.username == username)).first()
            if user:
                user.last_login_at = datetime.now()
                db.commit()
        except Exception as e:
            print(f"更新最后登录时间失败: {e}")
            if db:
                try:
                    db.rollback()
                except Exception:
                    pass
        finally:
            if db:
                SessionLocal.remove()

    def update_password_hash(self, username: str, password: str) -> None:
        """更新用户密码哈希（用于将明文密码转换为哈希值）"""
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            user = db.scalars(select(User).where(User.username == username)).first()
            if user:
                user.password_hash = generate_password_hash(password)
                db.commit()
                print(f"用户 {username} 的密码已更新为哈希值")
        except Exception as e:
            print(f"更新密码哈希失败: {e}")
            if db:
                try:
                    db.rollback()
                except Exception:
                    pass
        finally:
            if db:
                SessionLocal.remove()

    def update_avatar_url(self, user_id: int, avatar_url: str) -> bool:
        """更新用户头像 URL（users.avatar_url）"""
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            user = db.scalars(select(User).where(User.id == user_id)).first()
            if not user:
                return False
            user.avatar_url = (avatar_url[:500] if avatar_url else None)
            db.commit()
            return True
        except Exception as e:
            print(f"更新头像失败: {e}")
            if db:
                try:
                    db.rollback()
                except Exception:
                    pass
            return False
        finally:
            if db:
                SessionLocal.remove()

    def register_user(
        self,
        username: str,
        email: str,
        password_hash: str,
        default_role: str = "student",
    ) -> Optional[int]:
        """
        注册新用户并绑定默认角色。
        若用户名或邮箱已存在返回 None；成功返回新用户 id。
        """
        db: Optional[Session] = None
        try:
            db = SessionLocal()
            if db.scalars(select(User).where(User.username == username)).first():
                return None
            if email and db.scalars(select(User).where(User.email == email)).first():
                return None
            user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                status="active",
            )
            db.add(user)
            db.flush()
            user_id = user.id
            role = db.scalars(select(Role).where(Role.name == default_role)).first()
            if role:
                db.add(UserRole(user_id=user_id, role_id=role.id))
            db.commit()
            return user_id
        except Exception as e:
            print(f"注册用户失败: {e}")
            if db:
                try:
                    db.rollback()
                except Exception:
                    pass
            return None
        finally:
            if db:
                SessionLocal.remove()


user_db = UserDB()
