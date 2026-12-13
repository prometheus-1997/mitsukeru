# Build context: the curated release root containing app/ and deployment/container/.
# No account creation or paid service is performed by this image definition.
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
    time ca-certificates libgomp1 libstdc++6 libgcc-s1 libglib2.0-0 libxrender1 libxext6 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/mitsukeru
COPY deployment/container/requirements-linux.lock /tmp/requirements-linux.lock
RUN python -m venv /opt/mitsukeru/runtime/python \
    && /opt/mitsukeru/runtime/python/bin/python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements-linux.lock \
    && /opt/mitsukeru/runtime/python/bin/python -m pip check
COPY app/ ./app/
COPY deployment/container/vina_1.2.7_linux_x86_64 ./app/deployment/docking/vina_1.2.7_linux_x86_64
COPY deployment/container/start-engine.sh deployment/container/preflight.py ./deployment/container/
RUN chmod +x ./deployment/container/start-engine.sh ./app/deployment/docking/vina_1.2.7_linux_x86_64 \
    ./app/deployment/docking/gnina/gnina.cuda12.8.static
ENV PATH="/opt/mitsukeru/runtime/python/bin:${PATH}" \
    MITSUKERU_RUNTIME_ROOT=/opt/mitsukeru/runtime \
    MITSUKERU_APP_ROOT=/opt/mitsukeru/app \
    MITSUKERU_BIND_ADDRESS=0.0.0.0 \
    MITSUKERU_PORT=4338 \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONNOUSERSITE=1
EXPOSE 4338
ENTRYPOINT ["/opt/mitsukeru/deployment/container/start-engine.sh"]
