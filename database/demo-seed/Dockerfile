FROM python:3.10-slim
WORKDIR /app
RUN pip install --no-cache-dir psycopg2-binary==2.9.9
COPY seed_ecosystem.py personas.py verify.sql ./
ENTRYPOINT ["python", "-B", "seed_ecosystem.py"]

