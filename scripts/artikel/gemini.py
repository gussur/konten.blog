"""Klien REST Gemini (tanpa SDK): pilih model, minta JSON, riset dengan Google Search."""
import json
import re
import time

import requests

from artikel.http import TIMEOUT, ApiError, check

API = "https://generativelanguage.googleapis.com/v1beta"
_EXCLUDE = ("preview", "exp", "lite", "tts", "image", "live", "audio", "embedding")


def _headers(api_key):
    return {"x-goog-api-key": api_key, "Content-Type": "application/json"}


def _call(method, url, api_key, **kw):
    for attempt in range(2):
        try:
            resp = getattr(requests, method)(url, headers=_headers(api_key), timeout=TIMEOUT * 3, **kw)
        except requests.Timeout:
            if attempt:
                raise
            time.sleep(20)
            continue
        if resp.status_code >= 500 and not attempt:  # model sibuk/gangguan sesaat: coba sekali lagi
            time.sleep(20)
            continue
        break
    if resp.status_code == 429:
        raise ApiError("Gemini HTTP 429: kuota Gemini habis. " + _quota_details(resp)
                       + " Cek batasnya di AI Studio (Usage & limits), tunggu kuota pulih, atau aktifkan billing.")
    return check(resp, "Gemini")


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


def _list_models(api_key):
    names, token = [], None
    while True:
        params = {"pageSize": 1000}
        if token:
            params["pageToken"] = token
        data = _call("get", f"{API}/models", api_key, params=params)
        for m in data.get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                names.append(m["name"].removeprefix("models/"))
        token = data.get("nextPageToken")
        if not token:
            return names


def _version(name):
    return tuple(int(n) for n in re.findall(r"\d+", name.split("-flash")[0]))


def resolve_model(api_key, preferred=""):
    names = _list_models(api_key)
    if preferred:
        if preferred in names:
            return preferred
        options = ", ".join(sorted(n for n in names if n.startswith("gemini-")))
        raise ApiError(f"Model Gemini '{preferred}' tidak tersedia. Pilihan: {options}")
    stable = [
        n for n in names
        if n.startswith("gemini-") and "-flash" in n and not any(x in n for x in _EXCLUDE)
    ]
    if not stable:
        raise ApiError(f"Tidak ada model Gemini Flash stabil. Tersedia: {', '.join(names)}")
    return max(stable, key=_version)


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
        text = _text(_call("post", f"{API}/models/{model}:generateContent", api_key, json=body))
        try:
            return json.loads(text)
        except ValueError:
            continue
    raise ApiError(f"Gemini mengembalikan JSON tidak valid: {text[:200]}")


def research(api_key, model, prompt):
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
    }
    data = _call("post", f"{API}/models/{model}:generateContent", api_key, json=body)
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
