"""Minimal client for the Rowenta X-plorer (Series 75 & 95) Tuya OEM cloud API.

Python port of the login / device-list part of robottino-rs (MIT,
https://github.com/bennesp/robottino-rs). Standard library only.

Used to fetch the device ID and local key (setup) and the map files (image entity).
All requests go to Tuya's EU endpoint; the password is sent RSA-encrypted
(MD5 of the password, textbook RSA with the server-supplied public key),
exactly as the official app does.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass

ENDPOINT = "https://a1.tuyaeu.com/api.json"

# OEM constants of the "Rowenta X-plorer Series 75&95" Android app
# (com.groupeseb.ext.xplorer), as published in robottino-rs.
CLIENT_ID = "staxmyjjd8thqxypvr5v"
APP_SECRET = "q39ksm4c5yps9atn9repakn4gxpja3vh"
BMP_KEY = "4rkkvamwnhedxecyexd9t5cxkchxtqff"
CERT_HASH = (
    "1B:D3:2E:D5:5E:D7:47:E3:81:A1:AF:EC:66:FA:AC:7B:"
    "E4:C8:A6:B2:DD:1F:1A:17:48:5E:1E:D1:1E:37:DB:92"
)
PACKAGE_NAME = "com.groupeseb.ext.xplorer"

SIGN_PARAMS = {
    "a", "v", "lat", "lon", "lang", "deviceId", "appVersion", "ttid", "isH5",
    "h5Token", "os", "clientId", "postData", "time", "requestId", "et",
    "n4h5", "sid", "chKey", "sp",
}


class TuyaApiError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code


@dataclass
class DeviceInfo:
    dev_id: str
    local_key: str
    name: str
    product_id: str
    home: str


# ── signing ────────────────────────────────────────────────

def post_data_hash(post_data: str) -> str:
    """MD5 hex with Tuya's block swap [8:16]+[0:8]+[24:32]+[16:24]."""
    h = hashlib.md5(post_data.encode()).hexdigest()
    return h[8:16] + h[0:8] + h[24:32] + h[16:24]


def build_sign_string(params: dict[str, str]) -> str:
    parts = []
    for k in sorted(params):
        v = params[k]
        if k not in SIGN_PARAMS or not v:
            continue
        if k == "postData":
            v = post_data_hash(v)
        parts.append(f"{k}={v}")
    return "||".join(parts)


def compute_sign(sign_string: str, hmac_key: str) -> str:
    return hmac.new(hmac_key.encode(), sign_string.encode(), hashlib.sha256).hexdigest()


def hmac_key(package_name=PACKAGE_NAME, cert_hash=CERT_HASH, bmp_key=BMP_KEY,
             app_secret=APP_SECRET) -> str:
    return f"{package_name}_{cert_hash}_{bmp_key}_{app_secret}"


def encrypt_password(password: str, modulus: int, exponent: int) -> str:
    """MD5(password) hex → textbook RSA → hex, padded to modulus length."""
    md5_hex = hashlib.md5(password.encode()).hexdigest().encode()
    enc = pow(int.from_bytes(md5_hex, "big"), exponent, modulus)
    byte_len = (modulus.bit_length() + 7) // 8
    return enc.to_bytes(byte_len, "big").hex()


def _json(obj) -> str:
    # serde_json (as used by the Rust original) emits compact JSON with sorted keys
    return json.dumps(obj, separators=(",", ":"), sort_keys=True)


# ── client ─────────────────────────────────────────────────

class XplorerCloud:
    def __init__(self, app_device_id: str | None = None, endpoint: str = ENDPOINT,
                 timeout: float = 15.0):
        # The app sends a 44-char hex install ID; any random value works.
        self.app_device_id = app_device_id or secrets.token_hex(22)
        self.endpoint = endpoint
        self.timeout = timeout
        self.sid: str | None = None

    def call(self, action: str, post_data: str = "{}", version: str = "1.0",
             extra: dict[str, str] | None = None) -> dict:
        params = {
            "a": action,
            "v": version,
            "clientId": CLIENT_ID,
            "deviceId": self.app_device_id,
            "os": "Android",
            "lang": "en_US",
            "appVersion": "1.0.10",
            "ttid": f"sdk_thing@{CLIENT_ID}",
            "time": str(int(time.time())),
            "requestId": str(uuid.uuid4()),
            "chKey": "71c35f83",
            "postData": post_data,
        }
        if self.sid:
            params["sid"] = self.sid
        params["sign"] = compute_sign(build_sign_string(params), hmac_key())
        if extra:
            params.update(extra)

        url = self.endpoint + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(
            url, data=b"", method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read().decode())

        if body.get("errorCode"):
            raise TuyaApiError(body["errorCode"], body.get("errorMsg", ""))
        return body

    def login(self, email: str, password: str) -> None:
        tok = self.call("tuya.m.user.email.token.create",
                        _json({"countryCode": "", "email": email}))["result"]
        passwd = encrypt_password(password, int(tok["publicKey"]), int(tok["exponent"]))
        res = self.call("tuya.m.user.email.password.login", _json({
            "countryCode": "",
            "email": email,
            "ifencrypt": 1,
            "options": '{"group": 1}',
            "passwd": passwd,
            "token": tok["token"],
        }))["result"]
        self.sid = res["sid"]
        api_url = (res.get("domain") or {}).get("mobileApiUrl")
        if api_url:
            self.endpoint = api_url.rstrip("/") + "/api.json"

    def list_homes(self) -> list[dict]:
        return self.call("tuya.m.location.list")["result"]

    def list_devices(self, gid: int) -> list[dict]:
        return self.call("tuya.m.my.group.device.list", extra={"gid": str(gid)})["result"]

    def storage_config(self, dev_id: str) -> dict:
        return self.call("thing.m.dev.storage.config.get",
                         _json({"devId": dev_id, "type": "Common"}))["result"]

    def discover(self) -> list[DeviceInfo]:
        out = []
        for home in self.list_homes():
            gid = home.get("groupId", home.get("gid"))
            if gid is None:
                continue
            for d in self.list_devices(int(gid)):
                if not d.get("devId"):
                    continue
                out.append(DeviceInfo(
                    dev_id=d["devId"],
                    local_key=d.get("localKey", ""),
                    name=d.get("name", ""),
                    product_id=d.get("productId", ""),
                    home=home.get("name", ""),
                ))
        return out


# ── AWS4 presigned URLs for map files on Tuya's S3-compatible storage ──

def _hmac256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def _aws_quote(s: str) -> str:
    return urllib.parse.quote(s, safe="-_.~")


def presigned_url(path: str, ak: str, sk: str, token: str, bucket: str, region: str,
                  amz_date: str | None = None, expires: int = 86400) -> str:
    """Port of tuya-rs generate_presigned_url (AWS SigV4, UNSIGNED-PAYLOAD)."""
    amz_date = amz_date or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    date_stamp = amz_date[:8]
    host = f"{bucket}.{region}"
    scope = f"{date_stamp}/{region}/s3/aws4_request"
    q = sorted({
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{ak}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(expires),
        "X-Amz-Security-Token": token,
        "X-Amz-SignedHeaders": "host",
    }.items())
    cqs = "&".join(f"{_aws_quote(k)}={_aws_quote(v)}" for k, v in q)
    creq = f"GET\n{path}\n{cqs}\nhost:{host}\n\nhost\nUNSIGNED-PAYLOAD"
    sts = f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(creq.encode()).hexdigest()}"
    k = _hmac256(f"AWS4{sk}".encode(), date_stamp)
    for part in (region, "s3", "aws4_request"):
        k = _hmac256(k, part)
    sig = hmac.new(k, sts.encode(), hashlib.sha256).hexdigest()
    return f"https://{host}{path}?{cqs}&X-Amz-Signature={sig}"
