ARG PYTHON_IMAGE=python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f
FROM ${UV_IMAGE} AS uv
FROM ${PYTHON_IMAGE} AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /workspace

FROM base AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-build

FROM dependencies AS lab-dependencies
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --group lab --no-build

FROM base AS runtime
RUN groupadd --gid 10001 analytics \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /bin/bash analytics
ENV HOME=/tmp

FROM runtime AS lab
COPY --from=lab-dependencies /opt/venv /opt/venv
COPY infrastructure/jupyter_config.py infrastructure/jupyter_config.py
RUN install -d -o 10001 -g 10001 /notebooks
USER 10001:10001
CMD ["jupyter", "lab", "--config=/workspace/infrastructure/jupyter_config.py"]

FROM runtime AS app
COPY --from=dependencies /opt/venv /opt/venv
COPY app/main.py app/main.py
COPY infrastructure/smoke.py infrastructure/smoke.py
USER 10001:10001
CMD ["streamlit", "run", "app/main.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
