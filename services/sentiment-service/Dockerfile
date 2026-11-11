# syntax=docker/dockerfile:1
FROM python:3.15-slim AS build
ARG REQUIREMENTS=requirements.txt
WORKDIR /build
COPY requirements*.txt ./
RUN pip install --no-cache-dir --prefix=/install -r ${REQUIREMENTS}

FROM python:3.15-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_DISABLE_TELEMETRY=1 HF_HOME=/models
RUN groupadd --system --gid 10002 app && useradd --system --uid 10002 --gid app --no-create-home app \
    && mkdir /models && chown app:app /models
COPY --from=build /install /usr/local
WORKDIR /srv
COPY --chown=root:root app ./app
USER 10002:10002
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8001/health').status==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--no-server-header"]

