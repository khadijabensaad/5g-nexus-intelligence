"""Topologie réseau et modèle radio du Digital Twin (Atelier 20)."""
from __future__ import annotations

import copy
import json
import math

DEFAULT_TOPOLOGY = {
    "name": "5G Nexus Lab",
    "frequency_ghz": 3.5,
    "core": {
        "id": "core-5gc",
        "label": "Open5GS 5GC",
        "position": [300.0, 200.0],
        "nfs": ["AMF", "SMF", "UPF", "NRF", "AUSF", "UDM", "PCF", "NSSF"],
        "host": "vm-open5gs",
    },
    "gnbs": [
        {"id": "gnb-1", "label": "gNB-1 (UERANSIM)", "position": [0.0, 0.0], "tx_power_dbm": 43.0,
         "capacity_mbps": 400.0, "host": "vm-ueransim"},
        {"id": "gnb-2", "label": "gNB-2 (UERANSIM)", "position": [650.0, 0.0], "tx_power_dbm": 43.0,
         "capacity_mbps": 400.0, "host": "vm-ueransim"},
        {"id": "gnb-3", "label": "gNB-3 (UERANSIM)", "position": [325.0, 560.0], "tx_power_dbm": 43.0,
         "capacity_mbps": 400.0, "host": "vm-ueransim"},
    ],
    "slices": [
        {"slice_type": "eMBB", "sst": 1, "sd": "000001"},
        {"slice_type": "URLLC", "sst": 2, "sd": "000002"},
        {"slice_type": "mMTC", "sst": 3, "sd": "000003"},
    ],
    "area": {"xmin": -250.0, "xmax": 900.0, "ymin": -250.0, "ymax": 800.0},
}


def load_topology(path: str | None = None) -> dict:
    import os
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return copy.deepcopy(DEFAULT_TOPOLOGY)


def pathloss_db(d_m: float, f_ghz: float = 3.5) -> float:
    """Path loss type 3GPP TR 38.901 UMa LOS simplifié."""
    d = max(d_m, 10.0)
    return 28.0 + 22.0 * math.log10(d) + 20.0 * math.log10(f_ghz)


def rsrp_dbm(tx_power_dbm: float, d_m: float, f_ghz: float = 3.5, shadow_db: float = 0.0) -> float:
    # -30 dB ≈ répartition de la puissance par Resource Element (273 PRB * 12 sous-porteuses ~ 35 dB)
    return tx_power_dbm - 30.0 - pathloss_db(d_m, f_ghz) + shadow_db


def distance(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
