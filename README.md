# Container Workload Observer and Health Extractor

A tiny service that periodically scans Docker containers on the local
host and emits structured **JSON Lines** (JSONL) with runtime metadata
and stats.

## What it does

Every `INTERVAL_SECONDS` (default **10**), for each container it
outputs: - `timestamp` (UTC, e.g., `2025-08-19T16:00:03Z`) - `container`
(name) - `image` (tag or short id) - `status` (`running`, `exited`,
`paused`, ...) - `health` (`healthy`, `unhealthy`, `starting`, or
`unknown` if no healthcheck) - `cpu_percent` (non-streaming snapshot;
may exceed 100% on multi-core) - `memory_mb` - `uptime_seconds` (0 if
not running)

Example JSONL line:

``` json
{"timestamp": "2025-08-25T07:22:42Z", "container": "xenodochial_mirzakhani", "image": "openzipkin/zipkin:latest", "status": "running", "health": "healthy", "cpu_percent": 0.19, "memory_mb": 274.9, "uptime_seconds": 46}
```

## Run with Docker (recommended)

### Build

``` bash
docker build -t container-monitor:latest .
```

### Run (bind-mount the Docker socket)

``` bash
docker run --rm \
  -e INTERVAL_SECONDS=10 \
  -e INCLUDE_NON_RUNNING=true \
  -v /var/run/docker.sock:/var/run/docker.sock \
  container-monitor:latest
```

### Capture a sample log file

``` bash
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  container-monitor:latest > out.jsonl
```

### PowerShell helper (Windows)

``` powershell
./build-and-run.ps1
```

## Run locally (Python 3.13)

``` bash
pip install -r requirements.txt
python -m monitor.main
```

### Environment knobs

-   `INTERVAL_SECONDS` --- seconds between scans (default `10`)
-   `INCLUDE_NON_RUNNING` --- `true`/`false` (default `true`)

## Exception handling

-   **No running containers** → emits a heartbeat line\
    `{"timestamp":"…","containers":0}`\
    *(If you prefer silence on empty hosts, remove that branch or set
    `INCLUDE_NON_RUNNING=false`.)*

-   **No healthcheck** → `"health":"unknown"`

-   **Socket/permission issues** (e.g., missing
    `-v /var/run/docker.sock:/var/run/docker.sock`) → a single JSON
    error to stderr, then the process exits non‑zero:\

``` json
{"timestamp":"…","level":"error","message":"Cannot access Docker daemon. Make sure Docker is running and that you mounted /var/run/docker.sock if inside a container."}
```

## Quick manual tests

``` bash
# No healthcheck
docker run -d --name r1 nginx

# With healthcheck
docker run -d --name r2 openzipkin/zipkin:latest

# Pause / resume
docker pause r1 && sleep 3 && docker unpause r1

# Stop / exit
docker stop r1 r2
```

Observe `status`, `health`, `cpu_percent`, `memory_mb`, and
`uptime_seconds` in the JSONL output.

## Project structure

    .
    ├─ Dockerfile
    ├─ requirements.txt
    ├─ .dockerignore
    ├─ build-and-run.ps1
    ├─ out.jsonl                 # small sample (optional)
    └─ monitor/
       ├─ __init__.py
       ├─ main.py                # JSONL loop, interval, timestamp
       └─ collector.py           # Docker SDK calls + parsing

### requirements.txt

    docker>=7,<8

### .dockerignore

    __pycache__/
    *.pyc
    .venv/
    .env
    out.jsonl
