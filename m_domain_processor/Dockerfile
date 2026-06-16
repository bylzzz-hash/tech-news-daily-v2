FROM python:3.10-slim

WORKDIR /app

# 替换为国内源，加速下载 (兼容 Debian 11 和 Debian 12)
RUN sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list || true \
    && sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources || true \
    && apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 如果有Playwright等依赖可以配置
RUN playwright install chromium --with-deps

# 注意：在以挂载形式运行容器时，无需再执行 COPY . .
# COPY . .

# 默认启动接收服务和监听服务
CMD ["sh", "-c", "uvicorn api_server:app --host 0.0.0.0 --port 8001 --reload & python watcher.py"]