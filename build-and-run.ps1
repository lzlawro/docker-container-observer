# Build the image
docker build -t container-monitor:latest .

# Run it against the host Docker daemon
docker run --rm `
  -e INTERVAL_SECONDS=10 `
  -e INCLUDE_NON_RUNNING=true `
  -v /var/run/docker.sock:/var/run/docker.sock `
  container-monitor:latest
