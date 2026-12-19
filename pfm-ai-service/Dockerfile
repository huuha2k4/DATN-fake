FROM python:3.10-slim

WORKDIR /app

# Cài các gói hệ thống cần cho biên dịch C/C++ (Prophet / Scikit-learn)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-voice.txt constraints.txt ./
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt -r requirements-voice.txt \
    && pip check

COPY . .
RUN cd models && sha256sum -c silero-v6.2.2.sha256

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--ws", "websockets", "--ws-max-size", "8192", "--ws-max-queue", "4", "--ws-per-message-deflate", "false"]

