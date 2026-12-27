"""Pembungkus HTTP bersama: setiap kegagalan API menjadi ApiError yang jelas."""
import time

import requests
from urllib3.exceptions import NewConnectionError

TIMEOUT = 60
CONNECT_WAITS = (30, 60)  # jeda (detik) sebelum mencoba menyambung lagi


class ApiError(RuntimeError):
    pass


def check(resp, service):
    """Ubah respons HTTP menjadi dict, atau lempar ApiError yang jelas."""
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:500]}
    err = data.get("error") if isinstance(data, dict) else None
    if resp.status_code >= 400 or err:
        if isinstance(err, dict):
            code = err.get("code")
            sub = err.get("error_subcode")
            message = err.get("message", "")
            hint = ""
            if "checkpoint" in message.lower():
                hint = (
                    " -> AKUN KENA CHECKPOINT KEAMANAN. Login ke threads.com dengan akun ini, "
                    "selesaikan verifikasinya, lalu jalankan ulang workflow (token tidak perlu diganti)."
                )
            elif code == 190 or sub in (463, 467):
                hint = (
                    " -> TOKEN KEDALUWARSA/TIDAK VALID. Buat token baru di Meta for Developers "
                    "(app Thread2Blog) lalu perbarui secret di GitHub."
                )
            raise ApiError(f"{service} error {code}/{sub}: {message}{hint}")
        raise ApiError(f"{service} HTTP {resp.status_code}: {data}")
    return data


def _never_connected(error):
    """True bila sambungan tidak sempat terbentuk, jadi server pasti belum menerima apa pun."""
    reason = getattr(error.args[0], "reason", None) if error.args else None
    return isinstance(error, requests.ConnectTimeout) or isinstance(reason, NewConnectionError)


def send(method, url, **kw):
    """requests.get/post yang mencoba lagi hanya bila sambungan gagal dibuka.

    Permintaan yang mungkin sudah sampai tidak diulang, supaya tidak ada pos ganda.
    """
    kw.setdefault("timeout", TIMEOUT)
    for wait in (*CONNECT_WAITS, None):
        try:
            return getattr(requests, method)(url, **kw)
        except requests.ConnectionError as e:
            if wait is None or not _never_connected(e):
                raise
            print(f"Sambungan gagal dibuka; mencoba lagi dalam {wait} detik.")
            time.sleep(wait)


def get(url, service, **kw):
    return check(send("get", url, **kw), service)


def post(url, service, **kw):
    return check(send("post", url, **kw), service)
