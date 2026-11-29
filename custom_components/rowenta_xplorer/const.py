"""Constants for the Rowenta X-plorer integration.

DP map taken from the device's own Tuya schema (product i7su4oixgmuxz2cc,
category "sd"), fetched via tuya.m.device.ref.info.my.list.
"""

from __future__ import annotations

import base64
import json

DOMAIN = "rowenta_xplorer"

CONF_DEVICE_ID = "device_id"
CONF_LOCAL_KEY = "local_key"
CONF_PRODUCT_ID = "product_id"
CONF_PROTOCOL_VERSION = "protocol_version"

DEFAULT_PROTOCOL_VERSION = 3.3
SCAN_INTERVAL_SECONDS = 15

# ── Data points ─────────────────────────────────────────────
DP_SEEK = "13"               # bool, beep to locate (verified)
DP_CLEAN = "101"             # bool, clean_switch
DP_PAUSE = "102"             # bool, pause_switch
DP_CHARGE = "103"            # bool, charge_switch (return to dock)
DP_CLEAN_MODE = "104"        # enum
DP_STATE = "105"             # enum robot_state
DP_BATTERY = "106"           # 0..100 %
DP_CUR_TIME = "107"          # seconds
DP_CUR_AREA = "108"          # m²
DP_FAN = "109"               # enum fan_mode
DP_WATER = "110"             # enum water_mode
DP_REMOTE = "111"            # enum remote_ctrl
DP_DND = "113"               # bool disturb_switch
DP_VOLUME = "114"            # 0..10
DP_MATERIAL_RESET = "115"    # enum (write only)
DP_TOTAL_TIME = "116"        # seconds (assumed)
DP_TOTAL_AREA = "117"        # m²
DP_TOTAL_COUNT = "118"
DP_SIDE_BRUSH = "119"        # max 270000
DP_MAIN_BRUSH = "120"        # max 1080000
DP_FILTER = "121"            # max 270000
DP_FAULT = "122"             # bitmap, 30 bits
DP_PATH = "123"              # raw base64 JSON, live path increments (infoType 21011)
DP_CMD = "124"               # raw base64 JSON, commands to the robot (verified: room clean)
DP_COMM_RAW = "127"          # raw base64 JSON, robot echoes the last command here
DP_AUTO_BOOST = "137"        # bool
DP_MOP_INSTALLED = "138"     # bool
DP_Y_MOP = "139"             # bool
DP_ROOM_MODE = "144"         # bool

CLEAN_MODES = ["smart", "pose", "zone", "backcharge", "curpointing", "selectroom"]
FAN_MODES = ["mop", "quiet", "auto", "strong", "max"]
WATER_MODES = ["dry", "low", "mid", "high"]
ROBOT_STATES = [
    "idle", "pointing", "areaing", "totaling", "sweep", "mop", "fault", "pause",
    "chargring", "tocharge", "fullcharge", "remotectl", "dormant", "curpointing",
    "selectroom",
]

CONSUMABLE_MAX = {
    DP_SIDE_BRUSH: 270000,
    DP_MAIN_BRUSH: 1080000,
    DP_FILTER: 270000,
}
CONSUMABLE_RESET = {
    DP_SIDE_BRUSH: "resetsidebrush",
    DP_MAIN_BRUSH: "resetmainbrush",
    DP_FILTER: "resetfilter",
}


def fault_codes(value: int | None) -> list[int]:
    """Decode the fault bitmap into 1-based fault numbers."""
    if not value:
        return []
    return [bit + 1 for bit in range(30) if value & (1 << bit)]


def room_clean_command(map_id: int, room_ids: list[int], ts_ms: int) -> str:
    """Base64 payload for DP 124, as sent by the app (captured on a Serie 95)."""
    payload = {
        "dInfo": {"ts": str(ts_ms), "userId": "0"},
        "data": {
            "cmds": [
                {"data": {"cleanId": [-3], "extraAreas": [], "mapId": map_id,
                          "segmentId": room_ids}, "infoType": 21023},
                {"data": {"mode": "reAppointClean"}, "infoType": 21005},
            ],
            "mainCmds": [21005],
        },
        "infoType": 30000,
        "message": "ok",
    }
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
