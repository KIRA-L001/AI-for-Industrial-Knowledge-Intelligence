"""Live plant simulator — drives KIRA through its public API only.

Each tick, every equipment item does a health random-walk:
  health drops → status degrades (operational → degraded → offline),
  a corrective work order is auto-created, later "repaired" (WO completed,
  status restored), and the compliance engine is re-evaluated.

Run from the repo root (stdlib only, no pip installs):
    python samples/simulate.py                     # 10s ticks, forever (Ctrl+C to stop)
    python samples/simulate.py --ticks 5 --interval 2
    EMAIL=lead@you.com PASSWORD=... python samples/simulate.py

Watch Equipment / Maintenance / Compliance / Analytics update live.
"""

import argparse
import json
import os
import random
import time
import urllib.request

API = os.environ.get("API", "http://localhost:8000/api/v1")
EMAIL = os.environ.get("EMAIL", "demo@kira.example.com")
PASSWORD = os.environ.get("PASSWORD", "password123")

# ponytail: tune drift/repair rates here — real plants degrade slower than demos.
DEGRADE_CHANCE = 0.10   # per tick, per healthy asset
FAIL_CHANCE = 0.03      # per tick, per degraded asset (offline = failure)
REPAIR_TICKS = 3        # ticks until an open repair WO completes
PM_CHANCE = 0.08        # per tick, per operational asset (preventive/predictive/inspection)

MAINTENANCE_TYPES = ["corrective", "preventive", "predictive", "inspection"]
PRIORITIES = ["low", "medium", "high", "critical"]
FAILURE_CAUSES = ["seal leak", "bearing wear", "rotor imbalance", "overpressure trip",
                  "vibration", "corrosion", "lubrication loss", "sensor drift"]


def call(method: str, path: str, token: str | None = None, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        f"{API}{path}",
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    with urllib.request.urlopen(req) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticks", type=int, default=0, help="stop after N ticks (0 = forever)")
    ap.add_argument("--interval", type=float, default=10.0, help="seconds between ticks")
    args = ap.parse_args()

    token = call("POST", "/auth/login", body={"email": EMAIL, "password": PASSWORD})[
        "tokens"]["access_token"]
    print(f"[OK] logged in as {EMAIL}")

    # Fetch engineers once for round-robin assignment
    users = call("GET", "/admin/users", token)
    engineers = [u for u in users if u["role"] == "engineer" and u["is_active"]]
    assigned_wos: dict[str, set[str]] = {e["id"]: set() for e in engineers}  # engineer_id -> {wo_id}

    repairs: dict[str, dict] = {}  # equipment_id -> {"wo": id, "ticks": n}
    tick = 0
    while True:
        tick += 1
        equipment = call("GET", "/equipment?limit=200", token)["items"]
        events: list[str] = []

        for eq in equipment:
            eid, tag, status = eq["id"], eq["tag"], eq["status"]

            if eid in repairs:  # under repair — count down, then restore
                repairs[eid]["ticks"] -= 1
                if repairs[eid]["ticks"] <= 0:
                    wo_id = repairs[eid]['wo']
                    call("POST", f"/maintenance/work-orders/{wo_id}/transition",
                         token, {"to_status": "completed",
                                 "actual_minutes": random.randint(60, 480),
                                 "final_cost": random.randint(5, 90) * 1000})
                    call("PATCH", f"/equipment/{eid}", token, {"status": "operational"})
                    # Remove from assigned tracking
                    for eng_id, wos in assigned_wos.items():
                        wos.discard(wo_id)
                    events.append(f"[REPAIR] {tag} repaired -> operational")
                    del repairs[eid]
                continue

            if status == "operational" and random.random() < DEGRADE_CHANCE:
                call("PATCH", f"/equipment/{eid}", token, {"status": "degraded"})
                events.append(f"[WARN] {tag} degraded")
            elif status == "degraded" and random.random() < FAIL_CHANCE:
                call("PATCH", f"/equipment/{eid}", token, {"status": "offline"})
                wo = call("POST", "/maintenance/work-orders", token, {
                    "title": f"Emergency repair {tag}: {random.choice(FAILURE_CAUSES)}",
                    "maintenance_type": "corrective", "priority": "critical",
                    "equipment_id": eid,
                })
                # draft → assigned (round-robin to least-loaded engineer) → in_progress
                for s in ("pending_approval", "approved", "assigned", "in_progress"):
                    if s == "assigned" and engineers:
                        # assign to engineer with fewest active WOs
                        assignee = min(engineers, key=lambda e: len(assigned_wos[e["id"]]))
                        call("POST", f"/maintenance/work-orders/{wo['id']}/assign",
                             token, {"assigned_to": assignee["id"]})
                        assigned_wos[assignee["id"]].add(wo["id"])
                    call("POST", f"/maintenance/work-orders/{wo['id']}/transition",
                         token, {"to_status": s})
                repairs[eid] = {"wo": wo["id"], "ticks": REPAIR_TICKS}
                events.append(f"[FAIL] {tag} FAILED -> {wo['code']} dispatched")
            elif status == "operational" and random.random() < PM_CHANCE:
                # Preventive/predictive/inspection work on healthy equipment
                mtype = random.choice(["preventive", "predictive", "inspection"])
                priority = random.choices(PRIORITIES, weights=[40, 35, 20, 5])[0]
                wo = call("POST", "/maintenance/work-orders", token, {
                    "title": f"{mtype.capitalize()} {tag}: {random.choice(['quarterly inspection', 'vibration analysis', 'oil sample', 'thermal scan', 'calibration check'])}",
                    "maintenance_type": mtype, "priority": priority,
                    "equipment_id": eid,
                })
                for s in ("pending_approval", "approved", "scheduled"):
                    call("POST", f"/maintenance/work-orders/{wo['id']}/transition",
                         token, {"to_status": s})
                events.append(f"[PM] {tag} {mtype} scheduled ({priority})")
                # Don't track PM in repairs — they complete silently in later ticks

        result = call("POST", "/compliance/evaluate", token)
        print(f"tick {tick}: " + ("; ".join(events) if events else "all quiet")
              + f" | open violations: {result['open_total']}")

        if args.ticks and tick >= args.ticks:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
