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
