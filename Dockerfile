FROM astral/uv:0.8-python3.12-trixie-slim AS builder
# 0.8 refers to the UV version
# 3.12 refers to the Python version
# trixie refers to the Debian version
# slim refers to the image variant

ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_PYTHON_DOWNLOADS=0

# Empty for the app; "--group neural" adds the LSTM's libraries (NB05 spec, R13).
ARG EXTRA_LIBRARIES=""

WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-default-groups ${EXTRA_LIBRARIES}

COPY . /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups ${EXTRA_LIBRARIES}

FROM python:3.12-slim-trixie

# LightGBM needs OpenMP, which the slim image does not have.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder --chown=app:app /app /app

ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app

CMD ["python", "-m", "app"]
