ARG QUALITYJPG_BASE=dependencies
FROM python:3.11-slim AS dependencies

# Системные зависимости для OpenCV (исправлено имя пакета)
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Копируем зависимости и устанавливаем
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM ${QUALITYJPG_BASE}
WORKDIR /app
# Only MUSIQ is used. Torch, torchvision, OpenCV, scipy and numpy are already installed.
RUN pip install --no-cache-dir --no-deps pyiqa==0.1.17 huggingface-hub==0.28.1
COPY models/ /app/models/
RUN python models/fetch.py

# Копируем весь проект
COPY . .

# Создаём папки
RUN mkdir -p /app/frontend/uploads
RUN mkdir -p /app/assets
RUN mkdir -p /root/.streamlit
COPY .streamlit/config.toml /root/.streamlit/config.toml

# Переменные окружения
ENV PYTHONUNBUFFERED=1
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV OLLAMA_HOST=http://host.docker.internal:11434

EXPOSE 8501

CMD ["streamlit", "run", "frontend/app.py", "--server.port", "8501", "--server.address", "0.0.0.0"]