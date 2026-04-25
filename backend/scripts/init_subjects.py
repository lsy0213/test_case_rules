"""
初始化示例学科 / 章节 / 课程负责人授权（幂等）

- 写入 3 个示例学科：数据结构 / 算法 / C 语言程序设计；
- 每个学科下写入若干顶级章节（parent_id=NULL, level=0），仅作为 demo；
- 把 lead1 授权为「数据结构」与「算法」两个学科的 course_lead；
- subjects.created_by / chapters.created_by / subject_leads.granted_by 默认指向 admin。

可重复执行：所有写入都先按 (name) 或 (subject_id, name) 查重。
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pymysql.cursors

from db.session import ENGINE


SUBJECTS = [
    {
        "name": "数据结构",
        "code": "DS",
        "description": "线性表、树、图等核心数据结构与基本操作",
        "sort_order": 10,
        "chapters": ["线性表", "栈与队列", "树", "图", "查找", "排序"],
    },
    {
        "name": "算法",
        "code": "ALGO",
        "description": "经典算法设计与分析",
        "sort_order": 20,
        "chapters": ["分治", "动态规划", "贪心", "回溯", "图算法", "字符串算法"],
    },
    {
        "name": "C 语言程序设计",
        "code": "C-LANG",
        "description": "C 语言基础语法与典型程序设计训练",
        "sort_order": 30,
        "chapters": ["基本语法", "数组与字符串", "函数与指针", "结构体与联合", "文件 IO"],
    },
]

LEAD_USERNAME = "lead1"
LEAD_AUTH_SUBJECTS = ["数据结构", "算法"]


def get_user_id(cursor, username: str):
    cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
    row = cursor.fetchone()
    return row["id"] if row else None


def upsert_subject(cursor, sub: dict, admin_id: int) -> int:
    cursor.execute("SELECT id FROM subjects WHERE name = %s", (sub["name"],))
    row = cursor.fetchone()
    if row:
        return row["id"]
    cursor.execute(
        """INSERT INTO subjects (code, name, description, sort_order, is_active, created_by)
           VALUES (%s, %s, %s, %s, 1, %s)""",
        (sub["code"], sub["name"], sub["description"], sub["sort_order"], admin_id),
    )
    print(f"  创建学科 {sub['name']}")
    return cursor.lastrowid


def upsert_chapter(cursor, subject_id: int, name: str, sort_order: int, admin_id: int) -> int:
    cursor.execute(
        "SELECT id FROM chapters WHERE subject_id = %s AND name = %s AND parent_id IS NULL",
        (subject_id, name),
    )
    row = cursor.fetchone()
    if row:
        return row["id"]
    cursor.execute(
        """INSERT INTO chapters (subject_id, name, parent_id, level, sort_order, is_active, created_by)
           VALUES (%s, %s, NULL, 0, %s, 1, %s)""",
        (subject_id, name, sort_order, admin_id),
    )
    chap_id = cursor.lastrowid
    cursor.execute(
        "UPDATE chapters SET path = %s WHERE id = %s",
        (f"/{chap_id}/", chap_id),
    )
    print(f"    新增章节 {name}")
    return chap_id


def grant_lead(cursor, subject_id: int, user_id: int, admin_id: int) -> None:
    cursor.execute(
        "SELECT 1 FROM subject_leads WHERE subject_id = %s AND user_id = %s",
        (subject_id, user_id),
    )
    if cursor.fetchone():
        return
    cursor.execute(
        """INSERT INTO subject_leads (subject_id, user_id, granted_by)
           VALUES (%s, %s, %s)""",
        (subject_id, user_id, admin_id),
    )
    print(f"  授权 user_id={user_id} 为学科 id={subject_id} 的课程负责人")


def init_subjects() -> None:
    print("初始化示例学科 / 章节 / 授权 ...")
    conn = None
    try:
        conn = ENGINE.raw_connection()
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            admin_id = get_user_id(cursor, "admin")
            if not admin_id:
                print("  ! 未找到 admin 账号，请先执行 scripts/init_users.py")
                return
            lead_id = get_user_id(cursor, LEAD_USERNAME)

            name_to_id: dict[str, int] = {}
            for sub in SUBJECTS:
                sid = upsert_subject(cursor, sub, admin_id)
                name_to_id[sub["name"]] = sid
                for idx, chap in enumerate(sub["chapters"], start=1):
                    upsert_chapter(cursor, sid, chap, idx * 10, admin_id)

            if lead_id:
                for sname in LEAD_AUTH_SUBJECTS:
                    sid = name_to_id.get(sname)
                    if sid:
                        grant_lead(cursor, sid, lead_id, admin_id)
            else:
                print(f"  ! 未找到用户 {LEAD_USERNAME}，跳过课程负责人授权")

        conn.commit()
        print("初始化完成。")
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        if conn is not None:
            conn.rollback()
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    init_subjects()
