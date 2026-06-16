from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, JSON
from sqlalchemy.orm import declarative_base, sessionmaker
import datetime
import os
from dotenv import load_dotenv

# 加载 .env.local 环境变量
env_path = os.path.join(os.path.dirname(__file__), '.env.local')
load_dotenv(env_path)

# 从环境变量中获取 MySQL 数据库连接信息，默认回退到本地 docker-compose 部署的配置
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "admin123")
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "my_database")

# 构建 MySQL 连接 URL
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"
)

# 创建引擎 (MySQL 不需要 check_same_thread)
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), index=True)
    url = Column(String(1000))
    source_name = Column(String(255))
    content_text = Column(Text)
    
    # AI 分析结果
    summary = Column(Text)
    key_points = Column(JSON)  # 存储列表
    tags = Column(String(500))
    category_l1 = Column(String(255), index=True)
    category_l2 = Column(String(255))
    publish_time = Column(String(100))
    
    # 状态标记
    is_used_for_report = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    category_l1 = Column(String(255), index=True)
    title = Column(String(500))
    content = Column(Text)
    
    # 记录这篇报告是由哪些文章生成的 (存入文章的ID列表或其他元数据)
    source_meta = Column(JSON)
    contact_name = Column(String(255))  # 聚合文章的来源名称
    tags = Column(String(500))
    image_path = Column(String(1000), nullable=True)  # 原有的封面配图路径字段
    infographic_path = Column(String(1000), nullable=True) # 新增的结构化信息图路径字段
    
    # 推送状态
    is_pushed_to_oa = Column(Boolean, default=False)
    status = Column(String(50), default="pending")  # pending, approved, rejected
    llm_review_result = Column(String(50), default=None)  # "pass" or "fail"
    llm_review_reason = Column(Text, default=None)     # 审核不通过时的原因
    generated_time = Column(DateTime, default=datetime.datetime.utcnow)


class HotKeyword(Base):
    __tablename__ = "hot_keywords"

    id = Column(Integer, primary_key=True, index=True)
    keyword = Column(String(255), index=True)
    heat = Column(Integer, default=0)
    rank = Column(Integer, default=0)
    source = Column(String(100), default="llm_web_search")
    snapshot_time = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    is_pushed_to_oa = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class TagHeat(Base):
    __tablename__ = "tag_heat"

    id = Column(Integer, primary_key=True, index=True)
    category_l1_name = Column(String(255), index=True)
    category_l1_id = Column(String(50))
    category_l1_desc = Column(Text)
    hot_value = Column(String(50))
    hot_trend = Column(String(20))
    second_cate_list = Column(JSON)
    window_days = Column(Integer, default=7)
    snapshot_time = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    is_pushed_to_oa = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


# 自动建表
Base.metadata.create_all(bind=engine)
