FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1     PYTHONDONTWRITEBYTECODE=1     PIP_NO_CACHE_DIR=1

# Claude Code 헤드리스 모드(claude -p)를 쓰므로 Node.js와 Claude Code CLI가 필요하다.
RUN apt-get update && apt-get install -y --no-install-recommends nodejs npm ca-certificates     && npm install -g @anthropic-ai/claude-code     && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# 소스는 docker-compose에서 볼륨으로 덮어쓰므로, 이미지 단독 실행용으로만 복사한다.
COPY . .

EXPOSE 8001
CMD ["uvicorn", "service.app:app", "--host", "0.0.0.0", "--port", "8001"]
