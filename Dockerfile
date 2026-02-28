FROM python:3.11-slim

# 1) Системная зависимость для torch
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgomp1 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# 2) Устанавливаем всё, включая CPU-версию torch
RUN pip install --no-cache-dir \
        --extra-index-url https://download.pytorch.org/whl/cpu \
        -r requirements.txt

COPY . .

CMD ["python", "main.py"]
