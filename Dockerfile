ARG PYTHON=python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ARG UV=ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c

FROM ${UV} AS uv

FROM ${PYTHON} AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/venv
WORKDIR /build
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --no-install-project

FROM dependencies AS build
COPY README.md LICENSE ./
COPY src src
RUN uv sync --locked --no-default-groups --no-editable

FROM ${PYTHON} AS runtime
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin crolab
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

FROM runtime AS program
COPY --from=build /venv /venv
USER 10001
EXPOSE 8941
ENTRYPOINT ["crolab"]
CMD ["serve", "--host", "0.0.0.0"]

# From here on it is about playing Shopify. None of it belongs near a real shop.

FROM dependencies AS pictures
RUN uv sync --locked --no-default-groups --only-group pictures --no-install-project
COPY lab/__init__.py lab/
COPY lab/pictures lab/pictures
RUN /venv/bin/python -m lab.pictures /pictures

FROM build AS lab-build
RUN uv sync --locked --no-default-groups --group lab --no-editable

FROM runtime AS lab
RUN install --directory --owner 10001 /data
COPY --from=pictures /pictures /pictures
COPY --from=lab-build /venv /venv
WORKDIR /lab
COPY lab lab
COPY theme theme
COPY pixel/pixel.js pixel/pixel.js
USER 10001
ENV LAB_PICTURES=/pictures LAB_DATABASE=/data/shop.sqlite
EXPOSE 8940
ENTRYPOINT ["python", "-m", "lab"]
CMD ["shop", "--host", "0.0.0.0"]
