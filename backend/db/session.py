from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session

from config.settings import DATABASE_CONFIG


def build_db_url() -> str:
  """
  根据 DATABASE_CONFIG 构建 SQLAlchemy 数据库 URL。
  当前项目主要使用 MySQL
  """
  mysql_conf = DATABASE_CONFIG.get("mysql_config")
  user = mysql_conf.get("user")
  password = mysql_conf.get("password")
  host = mysql_conf.get("host")
  port = mysql_conf.get("port")
  database = mysql_conf.get("database")
  # 使用 PyMySQL 驱动
  return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


ENGINE = create_engine(
  build_db_url(),
  echo=False,
  pool_pre_ping=True,
)

SessionLocal = scoped_session(
  sessionmaker(autocommit=False, autoflush=False, bind=ENGINE)
)


def get_db():
  """
  FastAPI 风格的 session 获取函数，便于在需要时统一管理生命周期。
  在 Flask 中可通过 try/finally 手动调用 SessionLocal() 和 close()。
  """
  db = SessionLocal()
  try:
    yield db
  finally:
    db.close()

