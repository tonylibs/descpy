FROM ghcr.io/astral-sh/uv:python3.13-trixie-slim

# Official static scrcpy Linux release, checksum-verified.
ADD --checksum=sha256:f052ad9eb981879e8c5f066c5ef122b39b6c9853b383d6497219030e6549baed \
    https://github.com/Genymobile/scrcpy/releases/download/v5.0/scrcpy-linux-x86_64-v5.0.tar.gz \
    /tmp/scrcpy.tar.gz
RUN mkdir /opt/scrcpy \
    && tar -xzf /tmp/scrcpy.tar.gz -C /opt/scrcpy --strip-components=1 \
    && rm /tmp/scrcpy.tar.gz

WORKDIR /app
COPY . .
RUN uv sync --locked --no-dev

ENV PATH="/opt/scrcpy:/app/.venv/bin:${PATH}"
CMD ["fastapi", "run", "src/descpy_api/main.py", "--host", "0.0.0.0", "--port", "8000"]
