"""NFR1 Performance: load test against a running QuizApp server.

SRS NFR1: with 50 concurrent students, 95% of HTTP GET/POST responses must
return within 2.0 seconds. The SRS names Apache JMeter; this script runs the
same scenario in Python so it works anywhere the project's requirements are
installed.

Each virtual student signs in through the real /login form, then requests the
given pages over and over. All students start at the same moment.

Start the app first (locally or with Docker), then run, from the repo root:

    python tests/performance/load_nfr1.py --base-url http://127.0.0.1:5050

Useful options:
    --users 50              concurrent students (default 50)
    --rounds 10             times each student requests every page (default 10)
    --path /dashboard       page to request; repeat the option for several pages
    --report out.md         also write the results as a Markdown table

Exit code 0 = NFR1 met, 1 = not met (so CI can use it).
"""
import argparse
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

LIMIT_SECONDS = 2.0
TARGET_SHARE = 0.95


def percentile(values, share):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(share * len(ordered)) - 1))
    return ordered[index]


def run_student(args, start_barrier, results, lock):
    session = requests.Session()
    timings = []

    def timed(method, path, **kwargs):
        started = time.perf_counter()
        try:
            response = session.request(method, args.base_url + path, timeout=30, allow_redirects=False, **kwargs)
            ok = response.status_code < 400
        except requests.RequestException:
            ok = False
        timings.append((method, path, time.perf_counter() - started, ok))

    start_barrier.wait()
    timed("POST", "/login", data={"identifier": args.username, "password": args.password})
    for _ in range(args.rounds):
        for path in args.paths:
            timed("GET", path)
    with lock:
        results.extend(timings)


def main():
    parser = argparse.ArgumentParser(description="NFR1 load test for QuizApp")
    parser.add_argument("--base-url", default="http://127.0.0.1:5050")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--path", dest="paths", action="append")
    parser.add_argument("--username", default="student")
    parser.add_argument("--password", default="pass123")
    parser.add_argument("--report")
    args = parser.parse_args()
    args.base_url = args.base_url.rstrip("/")
    args.paths = args.paths or ["/dashboard", "/profile"]

    try:
        requests.get(args.base_url + "/api/health", timeout=5).raise_for_status()
    except requests.RequestException as error:
        print(f"The app is not reachable at {args.base_url}: {error}")
        return 2

    results, lock = [], threading.Lock()
    barrier = threading.Barrier(args.users)
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        for _ in range(args.users):
            pool.submit(run_student, args, barrier, results, lock)
    wall_time = time.perf_counter() - started

    durations = [seconds for _, _, seconds, _ in results]
    errors = sum(1 for *_, ok in results if not ok)
    within = sum(1 for seconds in durations if seconds <= LIMIT_SECONDS) / len(durations)
    p95 = percentile(durations, 0.95)
    passed = errors == 0 and p95 <= LIMIT_SECONDS

    rows = [
        ("Concurrent students", f"{args.users}"),
        ("Requests sent", f"{len(results)} ({len(results) / wall_time:.0f} per second)"),
        ("Pages", "POST /login, then GET " + ", ".join(args.paths)),
        ("Failed requests", f"{errors}"),
        ("Median response", f"{statistics.median(durations) * 1000:.0f} ms"),
        ("95th percentile", f"{p95 * 1000:.0f} ms"),
        ("Slowest response", f"{max(durations) * 1000:.0f} ms"),
        ("Responses within 2.0 s", f"{within:.1%}"),
        ("NFR1 result", "PASS" if passed else "FAIL"),
    ]
    width = max(len(name) for name, _ in rows)
    print(f"NFR1 load test against {args.base_url}")
    for name, value in rows:
        print(f"  {name.ljust(width)}  {value}")

    if args.report:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = [f"# NFR1 load test ({stamp})", "", f"Target: `{args.base_url}`", "", "| Measure | Result |", "| :--- | :--- |"]
        lines += [f"| {name} | {value} |" for name, value in rows]
        with open(args.report, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        print(f"Report written to {args.report}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
