"""Klien REST Gemini lewat Vertex AI (tanpa SDK): minta JSON, riset dengan Google Search."""
import json
import time

import requests

from artikel.http import TIMEOUT, ApiError, check

API = "https://aiplatform.googleapis.com/v1/publishers/google/models"
DEFAULT_MODEL = "gemini-3.5-flash"  # sama dengan threads-scheduler, sudah terbukti jalan dengan kunci ini
RETRY_WAITS = (20, 40, 60)


def model_name(preferred=""):
    return preferred or DEFAULT_MODEL


def _headers(api_key):
    return {"x-goog-api-key": api_key, "Content-Type": "application/json"}


def _call(api_key, model, body):
    """Kirim satu permintaan; 429, gangguan server, dan waktu habis dicoba lagi dengan jeda."""
    for wait in (*RETRY_WAITS, None):
        try:
            resp = requests.post(f"{API}/{model}:generateContent", headers=_headers(api_key), json=body,
                                 timeout=TIMEOUT * 3)
        except requests.Timeout:
            if wait is None:
                raise
        else:
            if wait is None or not (resp.status_code == 429 or resp.status_code >= 500):
                break
        time.sleep(wait)
    if resp.status_code == 429:
        raise ApiError("Gemini HTTP 429: kuota Vertex habis. " + _quota_details(resp)
                       + " Cek kuota dan billing proyek di Google Cloud Console.")
    return check(resp, "Gemini (Vertex)")


def _quota_details(resp):
    """Ambil pesan & nama kuota dari respons 429 supaya jelas kuota mana yang habis."""
    try:
        err = resp.json().get("error", {})
    except (ValueError, AttributeError):
        return ""
    ids = [
        v.get("quotaId") or v.get("quotaMetric", "")
        for d in err.get("details", [])
        for v in d.get("violations", [])
    ]
    parts = [err.get("message", "")]
    if ids:
        parts.append("Kuota: " + ", ".join(i for i in ids if i) + ".")
    return " ".join(p for p in parts if p)


def _text(data):
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        raise ApiError(f"Gemini tidak mengembalikan teks: {str(data)[:300]}")
    return "".join(p.get("text", "") for p in parts)


def generate_json(api_key, model, prompt, temperature=0.7):
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
    }
    text = ""
    for _ in range(2):
        text = _text(_call(api_key, model, body))
        try:
            return json.loads(text)
        except ValueError:
            continue
    raise ApiError(f"Gemini mengembalikan JSON tidak valid: {text[:200]}")


def research(api_key, model, prompt):
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"googleSearch": {}}],
    }
    data = _call(api_key, model, body)
    text = _text(data)
    chunks = data["candidates"][0].get("groundingMetadata", {}).get("groundingChunks", [])
    sources, seen = [], set()
    for c in chunks:
        web = c.get("web") or {}
        uri = web.get("uri")
        if uri and uri not in seen:
            seen.add(uri)
            sources.append({"title": web.get("title", uri), "uri": _resolve(uri)})
    return text, sources


def _resolve(uri):
    """Tautan grounding Gemini berupa pengalihan; ambil alamat aslinya bila bisa."""
    if "grounding-api-redirect" not in uri:
        return uri
    try:
        r = requests.head(uri, allow_redirects=False, timeout=15)
        return r.headers.get("Location") or uri
    except requests.RequestException:
        return uri
