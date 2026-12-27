FROM python:3.13-slim

WORKDIR /app
COPY uptime.py .
USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=3s --retries=3 \
    CMD ["python", "-c", "import http.client as h, sys; c = h.HTTPConnection('127.0.0.1', 8000, timeout=2); c.request('GET', '/healthz'); sys.exit(c.getresponse().status != 200)"]

CMD ["python", "-B", "uptime.py", "--bind", "0.0.0.0", "--target-port", "9000"]
