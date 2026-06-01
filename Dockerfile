FROM python:3.12-slim AS builder
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir .

FROM python:3.12-slim
WORKDIR /workspace
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin/tokenlens /usr/local/bin/tokenlens
RUN useradd -m appuser
USER appuser
ENTRYPOINT ["tokenlens"]
CMD ["--help"]
