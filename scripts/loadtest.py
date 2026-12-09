"""Load test of the CRM: N team members log in and use the home screen at the same time, like browsers.

    .venv/Scripts/python -m scripts.loadtest https://localhost:8443 --password charge2026 --users 10 25 50 --insecure

Each virtual member logs in with the first account of the list (the password is really checked), then
reloads the home screen (/api/today) every 2 to 4 seconds: a busy user, who acts far more often than a
real one. Measured: the time from the request until the answer is complete.
Run it only on a copy of the data (the deploy/ volume, or a copy of storage/demo): it logs in for real.
"""
import argparse
import asyncio
import random
import statistics
import time

import httpx

TIMEOUT = 60          # seconds for one screen before it counts as an error


async def timed(client: httpx.AsyncClient, method: str, path: str, **kwargs) -> float:
    start = time.perf_counter()
    answer = await client.request(method, path, **kwargs)
    answer.raise_for_status()
    return time.perf_counter() - start


async def member(url: str, password: str, verify: bool, stop_at: float, out: dict) -> None:
    try:
        async with httpx.AsyncClient(base_url=url, verify=verify, timeout=TIMEOUT) as client:
            first = await client.get("/api/session")          # also the Nginx cookie: which copy this browser keeps
            account = first.json()["accounts"][0]["id"]
            out["login"].append(await timed(client, "POST", "/api/login",
                                            json={"member_id": account, "password": password}))
            while time.monotonic() < stop_at:
                await asyncio.sleep(random.uniform(2, 4))
                out["screen"].append(await timed(client, "GET", "/api/today"))
    except Exception as exc:                                  # counted, the test goes on with the others
        out["errors"] += 1
        out["why"].add(f"{type(exc).__name__}: {exc}"[:120])


async def level(url: str, password: str, users: int, seconds: int, verify: bool) -> dict:
    out = {"login": [], "screen": [], "errors": 0, "why": set()}
    stop_at = time.monotonic() + seconds
    tasks = []
    for _ in range(users):                                    # arrivals spread over 5 seconds
        tasks.append(asyncio.create_task(member(url, password, verify, stop_at, out)))
        await asyncio.sleep(5 / users)
    await asyncio.gather(*tasks)
    return out


def pct(values: list[float], p: int) -> float:
    return statistics.quantiles(values, n=100)[p - 1] if len(values) >= 2 else (values[0] if values else 0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--password", required=True)
    parser.add_argument("--users", type=int, nargs="+", default=[10, 25, 50])
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--insecure", action="store_true", help="accept a self-signed test certificate")
    args = parser.parse_args()
    print("membres | écrans | écran médian | écran p95 | connexion médiane | connexion p95 | erreurs")
    for users in args.users:
        r = asyncio.run(level(args.url.rstrip("/"), args.password, users, args.seconds, not args.insecure))
        s, lg = r["screen"], r["login"]
        print(f"{users:7} | {len(s):6} | {statistics.median(s) if s else 0:10.2f} s | {pct(s, 95):7.2f} s | "
              f"{statistics.median(lg) if lg else 0:15.2f} s | {pct(lg, 95):11.2f} s | {r['errors']}"
              + (f"  ({'; '.join(sorted(r['why']))})" if r["why"] else ""), flush=True)
        time.sleep(3)


if __name__ == "__main__":
    main()
