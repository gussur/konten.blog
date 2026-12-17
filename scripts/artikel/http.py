"""Pembungkus HTTP bersama: setiap kegagalan API menjadi ApiError yang jelas."""
import requests

TIMEOUT = 60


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


def get(url, service, **kw):
    return check(requests.get(url, timeout=TIMEOUT, **kw), service)


def post(url, service, **kw):
    return check(requests.post(url, timeout=TIMEOUT, **kw), service)
