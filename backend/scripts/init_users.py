"""
初始化用户与角色（与 test_case_db_schema 一致）

- 若 roles 表缺少必要角色，插入 admin / course_lead / teacher 三行。
- 若用户不存在，插入用户并写入 user_roles；若存在则仅将明文密码更新为哈希。
- users 表字段：username, email, password_hash, real_name, status（无 role/is_active）。
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pymysql.cursors

from db.session import ENGINE
from werkzeug.security import generate_password_hash


# 角色名与默认用户（每个用户需有唯一 email）
# 当前架构仅保留三类角色：
#   admin       系统管理员
#   course_lead 课程负责人（学科组织维护、命题与审核）
#   teacher     普通老师（在已有章节下出题）
DEFAULT_ROLES = [
    ('admin', '系统管理员'),
    ('course_lead', '课程负责人'),
    ('teacher', '普通老师'),
]

DEFAULT_USERS = [
    {'username': 'admin', 'password': 'admin123', 'real_name': '系统管理员', 'email': 'admin@test.local', 'role': 'admin'},
    {'username': 'lead1', 'password': 'lead123', 'real_name': '课程负责人1', 'email': 'lead1@test.local', 'role': 'course_lead'},
    {'username': 'teacher1', 'password': 'teacher123', 'real_name': '教师1', 'email': 'teacher1@test.local', 'role': 'teacher'},
    {'username': 'teacher2', 'password': 'teacher123', 'real_name': '教师2', 'email': 'teacher2@test.local', 'role': 'teacher'},
]


def ensure_roles(cursor):
    for name, desc in DEFAULT_ROLES:
        cursor.execute("SELECT id FROM roles WHERE name = %s", (name,))
        if cursor.fetchone():
            continue
        cursor.execute(
            "INSERT INTO roles (name, description) VALUES (%s, %s)",
            (name, desc)
        )


def get_role_id(cursor, role_name: str):
    cursor.execute("SELECT id FROM roles WHERE name = %s", (role_name,))
    row = cursor.fetchone()
    return row['id'] if row else None


def init_users():
    print('初始化用户与角色...')
    conn = None
    try:
        conn = ENGINE.raw_connection()
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            ensure_roles(cursor)
            for u in DEFAULT_USERS:
                username = u['username']
                cursor.execute("SELECT id, password_hash FROM users WHERE username = %s", (username,))
                existing = cursor.fetchone()
                pw_hash = generate_password_hash(u['password'])
                if existing:
                    if existing['password_hash'] == u['password'] or len(existing.get('password_hash') or '') < 50:
                        cursor.execute(
                            "UPDATE users SET password_hash = %s WHERE username = %s",
                            (pw_hash, username)
                        )
                        print(f"  更新用户 {username} 密码为哈希")
                    else:
                        print(f"  用户 {username} 已存在，跳过")
                    user_id = existing['id']
                else:
                    cursor.execute(
                        """INSERT INTO users (username, email, password_hash, real_name, status)
                           VALUES (%s, %s, %s, %s, 'active')""",
                        (username, u['email'], pw_hash, u.get('real_name', ''))
                    )
                    user_id = cursor.lastrowid
                    print(f"  创建用户 {username}")
                role_id = get_role_id(cursor, u['role'])
                if role_id:
                    cursor.execute(
                        "SELECT 1 FROM user_roles WHERE user_id = %s AND role_id = %s",
                        (user_id, role_id)
                    )
                    if not cursor.fetchone():
                        cursor.execute(
                            "INSERT INTO user_roles (user_id, role_id) VALUES (%s, %s)",
                            (user_id, role_id)
                        )
                        print(f"    绑定角色 {u['role']}")
        conn.commit()
        print('初始化完成。')
    except Exception as e:
        print(f'错误: {e}')
        import traceback
        traceback.print_exc()
        if conn is not None:
            conn.rollback()
    finally:
        if conn is not None:
            conn.close()


if __name__ == '__main__':
    init_users()
