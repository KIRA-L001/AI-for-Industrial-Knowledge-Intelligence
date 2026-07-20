"""Seed 20+ operational equipment items for demo/simulation.

Run once after org creation:
    python samples/seed_equipment.py
    EMAIL=lead@you.com PASSWORD=... python samples/seed_equipment.py
"""

import json
import os
import urllib.request

API = os.environ.get("API", "http://localhost:8000/api/v1")
EMAIL = os.environ.get("EMAIL", "demo@kira.example.com")
PASSWORD = os.environ.get("PASSWORD", "password123")

# 24 equipment items across multiple types (schema field: equipment_type)
EQUIPMENT = [
    {"tag": "P-101", "name": "Primary Feed Pump", "equipment_type": "Centrifugal Pump"},
    {"tag": "P-102", "name": "Backup Feed Pump", "equipment_type": "Centrifugal Pump"},
    {"tag": "P-103", "name": "Transfer Pump", "equipment_type": "Gear Pump"},
    {"tag": "C-200", "name": "Main Compressor", "equipment_type": "Centrifugal Compressor"},
    {"tag": "C-201", "name": "Booster Compressor", "equipment_type": "Reciprocating Compressor"},
    {"tag": "HX-301", "name": "Shell & Tube Heat Exchanger", "equipment_type": "Heat Exchanger"},
    {"tag": "HX-302", "name": "Plate Heat Exchanger", "equipment_type": "Heat Exchanger"},
    {"tag": "V-400", "name": "Pressure Vessel A", "equipment_type": "Pressure Vessel"},
    {"tag": "V-401", "name": "Pressure Vessel B", "equipment_type": "Pressure Vessel"},
    {"tag": "T-500", "name": "Distillation Tower", "equipment_type": "Column"},
    {"tag": "T-501", "name": "Absorption Tower", "equipment_type": "Column"},
    {"tag": "M-600", "name": "Primary Motor 1", "equipment_type": "Induction Motor"},
    {"tag": "M-601", "name": "Primary Motor 2", "equipment_type": "Induction Motor"},
    {"tag": "M-602", "name": "Primary Motor 3", "equipment_type": "Induction Motor"},
    {"tag": "V-700", "name": "Control Valve 1", "equipment_type": "Control Valve"},
    {"tag": "V-701", "name": "Control Valve 2", "equipment_type": "Control Valve"},
    {"tag": "V-702", "name": "Control Valve 3", "equipment_type": "Control Valve"},
    {"tag": "S-800", "name": "Separator Unit", "equipment_type": "Separator"},
    {"tag": "F-900", "name": "Filtration System A", "equipment_type": "Filter"},
    {"tag": "F-901", "name": "Filtration System B", "equipment_type": "Filter"},
    {"tag": "B-1000", "name": "Boiler Unit", "equipment_type": "Boiler"},
    {"tag": "CL-1100", "name": "Cooling Tower", "equipment_type": "Cooling Tower"},
    {"tag": "AG-1200", "name": "Agitator Tank 1", "equipment_type": "Agitator"},
    {"tag": "AG-1201", "name": "Agitator Tank 2", "equipment_type": "Agitator"},
]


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
    token = call("POST", "/auth/login", body={"email": EMAIL, "password": PASSWORD})[
        "tokens"]["access_token"]
    print(f"[OK] logged in as {EMAIL}")

    existing = call("GET", "/equipment?limit=200", token)["items"]
    by_tag = {e["tag"]: e for e in existing}
    created = fixed = 0

    for eq in EQUIPMENT:
        found = by_tag.get(eq["tag"])
        if found is None:
            call("POST", "/equipment", token, eq)
            created += 1
        elif found["equipment_type"] != eq["equipment_type"] or found["status"] != "operational":
            # Backfill type + reset to operational (start-state for simulation).
            call("PATCH", f"/equipment/{found['id']}", token,
                 {"equipment_type": eq["equipment_type"], "status": "operational"})
            fixed += 1

    print(f"[OK] created {created}, updated {fixed} (all operational, typed)")


if __name__ == "__main__":
    main()
