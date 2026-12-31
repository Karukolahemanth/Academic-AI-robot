"""Summarize a bounded time window of unprefixed Compose logs without echoing inputs."""
import json
import math
import sys


def summarize(lines):
    counts = dict(requests=0, denied=0, throttled=0, client_errors=0, server_errors=0,
                  database_errors=0, slow_requests=0, gateway_5xx=0)
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        status = event.get("status")
        if type(status) is not int or not 100 <= status <= 599:
            continue
        if event.get("event") == "gateway" and status >= 500:
            # An upstream 5xx may occur in both streams. Keep them separate.
            counts["gateway_5xx"] += 1
            continue
        duration = event.get("duration_ms")
        if (event.get("event") != "http" or type(duration) not in (float, int)
                or duration < 0 or not math.isfinite(duration)):
            continue
        counts["requests"] += 1
        counts["denied"] += status in (401, 403)
        counts["throttled"] += status == 429
        counts["client_errors"] += 400 <= status < 500
        counts["server_errors"] += status >= 500
        counts["database_errors"] += status >= 500 and event.get("failure") == "database"
        counts["slow_requests"] += duration >= 1000
    return counts


if __name__ == "__main__":
    result = summarize(sys.stdin)
    print(json.dumps(result))
    if result["server_errors"] or result["gateway_5xx"]:
        sys.exit(1)
    if not result["requests"]:
        sys.exit(2)
