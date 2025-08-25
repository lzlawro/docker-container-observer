# monitor/collector.py
from __future__ import annotations
from typing import List, Dict, Any
from datetime import datetime, timezone
import time

import docker
from docker.errors import DockerException


class CollectorError(Exception):
    pass


def _client() -> docker.DockerClient:
    try:
        c = docker.from_env()
        c.ping()
        return c
    except DockerException as e:
        raise CollectorError(
            "Cannot access Docker daemon. Make sure Docker is running and "
            "that you mounted /var/run/docker.sock if inside a container."
        ) from e


def _image_name(container: docker.models.containers.Container) -> str:
    try:
        return container.image.tags[0] if container.image.tags else container.image.short_id
    except Exception:
        return "<unknown_image>"


def _health(container) -> str:
    try:
        health = container.attrs.get("State", {}).get("Health", {})
        return health.get("Status") if health and isinstance(health.get("Status"), str) else "unknown"
    except Exception:
        return "unknown"


def _cpu_percent(stats: Dict[str, Any]) -> float:
    try:
        cpu_stats = stats.get("cpu_stats", {}) or {}
        precpu = stats.get("precpu_stats", {}) or {}

        cpu_total = int((cpu_stats.get("cpu_usage", {}) or {}).get("total_usage", 0))
        precpu_total = int((precpu.get("cpu_usage", {}) or {}).get("total_usage", 0))
        cpu_delta = max(0, cpu_total - precpu_total)

        sys_cpu = int(cpu_stats.get("system_cpu_usage", 0) or 0)
        pre_sys = int(precpu.get("system_cpu_usage", 0) or 0)
        system_delta = max(0, sys_cpu - pre_sys)
        if system_delta <= 0:
            return 0.0

        online_cpus = cpu_stats.get("online_cpus")
        if not online_cpus:
            per = (cpu_stats.get("cpu_usage", {}) or {}).get("percpu_usage") or []
            online_cpus = len(per) if per else 1

        return round((cpu_delta / system_delta) * online_cpus * 100.0, 2)
    except Exception:
        return 0.0


def _memory_mb(stats: Dict[str, Any]) -> float:
    try:
        usage = int((stats.get("memory_stats", {}) or {}).get("usage", 0))
        return round(usage / (1024 ** 2), 1)
    except Exception:
        return 0.0


def _uptime_seconds(container, status: str) -> int:
    if status != "running":
        return 0
    try:
        started_at = container.attrs.get("State", {}).get("StartedAt")
        if not started_at:
            return 0

        s = started_at.rstrip("Z")
        if "." in s:
            head, frac = s.split(".", 1)
            frac = "".join(ch for ch in frac if ch.isdigit())[:6]
            s = f"{head}.{frac}+00:00"
        else:
            s += "+00:00"
        started_dt = datetime.fromisoformat(s)
        return max(0, int((datetime.now(timezone.utc) - started_dt).total_seconds()))
    except Exception:
        return 0


def _one_snapshot(container) -> Dict[str, Any]:
    """Single non-streaming stats snapshot (may be empty for non-running)."""
    try:
        return container.stats(stream=False)
    except Exception:
        return {}


def get_container_stats(
    include_non_running: bool = True,
    retry_on_zero_mem: bool = True,
    retry_delay_seconds: float = 0.2,
) -> List[Dict[str, Any]]:
    """
    Returns a list of dicts with:
      container, image, status, health, cpu_percent, memory_mb, uptime_seconds
    """
    client = _client()
    containers = client.containers.list(all=True)
    out: List[Dict[str, Any]] = []

    for c in containers:
        try:
            status = getattr(c, "status", "unknown")
            if not include_non_running and status != "running":
                continue

            stats = _one_snapshot(c) if status == "running" else {}
            mem_mb = _memory_mb(stats) if status == "running" else 0.0

            # First-seconds smoothing: sometimes the first snapshot returns zeros.
            if status == "running" and retry_on_zero_mem and mem_mb == 0.0:
                time.sleep(retry_delay_seconds)
                stats = _one_snapshot(c)
                mem_mb = _memory_mb(stats)

            cpu_pct = _cpu_percent(stats) if status == "running" else 0.0

            out.append({
                "container": c.name,
                "image": _image_name(c),
                "status": status,
                "health": _health(c),
                "cpu_percent": cpu_pct,
                "memory_mb": mem_mb,
                "uptime_seconds": _uptime_seconds(c, status),
            })
        except Exception:
            # Skip misbehaving container, continue with next one
            continue

    return out
