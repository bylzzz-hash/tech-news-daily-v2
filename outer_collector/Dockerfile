FROM python:3.10-slim

WORKDIR /app

# 替换为国内源，加速下载 (兼容 Debian 11 和 Debian 12)
RUN sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list || true \
    && sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources || true \
    && apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# Playwright 截图需要系统依赖，外网爬虫需要它
RUN playwright install chromium --with-deps

# 注意：在以挂载形式运行容器时，无需再执行 COPY . .
# COPY . .

# 启动定时任务和 API Server
CMD ["sh", "-c", "uvicorn api_server:app --host 0.0.0.0 --port 8002 & python scheduler.py"]