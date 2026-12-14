FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEEPEVAL_TELEMETRY_OPT_OUT=YES

WORKDIR /app

COPY pyproject.toml README.md /app/
COPY cli /app/cli
COPY config /app/config
COPY core /app/core
COPY pipeline /app/pipeline
COPY webapp /app/webapp
COPY examples/hongloumeng_81_120_gpt56_sol_medium /app/examples/hongloumeng_81_120_gpt56_sol_medium
COPY intervention.py orchestrator.py /app/

RUN python -m pip install --upgrade pip \
    && python -m pip install --no-cache-dir .

EXPOSE 7860

CMD ["sh", "-c", "python -m uvicorn webapp.app:create_app --factory --host 0.0.0.0 --port ${PORT:-7860}"]
