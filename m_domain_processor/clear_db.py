import os
from sqlalchemy import text
from database import engine

def clear_db():
    try:
        with engine.begin() as conn:
            # 清空 articles 表
            conn.execute(text("TRUNCATE TABLE articles;"))
            # 清空 reports 表
            conn.execute(text("TRUNCATE TABLE reports;"))
            
        print("成功清空数据库中的 articles 和 reports 表数据！")
        
    except Exception as e:
        print(f"清空数据时出错: {e}")

if __name__ == '__main__':
    clear_db()
