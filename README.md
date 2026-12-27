# uptime-api

Check a local HTTP service with Python 3.9 or newer. No dependencies.

Start a test service in one terminal:

```sh
python3 -m http.server 9000 --bind 127.0.0.1
```

In another terminal, run:

```sh
python3 uptime.py --target-port 9000 --timeout 2
```

Open [http://127.0.0.1:8000/check](http://127.0.0.1:8000/check).
A successful check returns HTTP 200 and `{"up": true, "status": 200}`.
Stop the test service and refresh to see HTTP 503.

The checker requests `/` on the configured loopback port. Only 2xx responses
count as up. It ignores the response body, rejects query strings and never
follows redirects. The socket timeout is in seconds.

Run the tests with `python3 -m unittest`.

## Docker

`/healthz` checks the API itself. If the target stops, `/check` returns 503
but `/healthz` still returns 200. Docker uses the latter for its health check.

```sh
docker build -t uptime-api .
docker run -d --name checker -p 127.0.0.1:8000:8000 uptime-api
curl http://127.0.0.1:8000/check
```

Expect 503 at first. The checker looks for port 9000 on its own loopback
interface. To share that interface, run the test server like this:

```sh
docker run -d --name sample --network container:checker uptime-api \
  python -m http.server 9000 --bind 127.0.0.1
curl http://127.0.0.1:8000/check
docker stop sample
curl http://127.0.0.1:8000/check
curl http://127.0.0.1:8000/healthz
docker rm sample
docker rm -f checker
```

The image runs as UID 10001. The API listens on all interfaces inside
the container, while the port mapping limits host access to loopback.
Run `bash test_container.sh` to check the UID, both endpoints and Docker
health status using a temporary host port.
