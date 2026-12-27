"""Utas -> riset -> sudut -> tulis -> periksa -> cari ulang fakta meragukan -> revisi (maks. dua)."""
import re

import requests

from artikel import gemini, quality, thread_prompts, writer
from artikel.http import ApiError

MIN_ADDITIONS = 3


class BahanKurang(ApiError):
    """Bahan tidak cukup untuk artikel yang lebih dari sekadar utas."""


def _object(data):
    if not isinstance(data, dict):
        raise ApiError("Gemini mengembalikan JSON dengan bentuk yang salah.")
    return data


def _strings(value):
    """Daftar teks tak kosong; satu teks dianggap daftar berisi satu."""
    items = [value] if isinstance(value, str) else value if isinstance(value, list) else []
    return [i.strip() for i in items if isinstance(i, str) and i.strip()]


def _article(data):
    data = _object(data)
    markdown, meta = data.get("markdown"), data.get("meta_description")
    if not isinstance(markdown, str) or not markdown.strip():
        raise ApiError("Gemini mengembalikan artikel kosong atau bukan teks.")
    return {"titles": _strings(data.get("titles")), "markdown": markdown,
            "meta_description": meta.strip() if isinstance(meta, str) else ""}


def _valid_additions(items, n_sources):
    return [
        a for a in (items if isinstance(items, list) else [])
        if isinstance(a, dict) and str(a.get("fakta") or "").strip()
        and re.fullmatch(r"[0-9]{1,4}", str(a.get("sumber"))) and 1 <= int(a["sumber"]) <= n_sources
    ]


def find_angle(api_key, model, thread, catatan, notes, sources):
    prompt = thread_prompts.angle(thread, catatan, notes, sources)
    angle = _object(gemini.generate_json(api_key, model, prompt, temperature=0.4))
    missing = [k for k in ("dikira", "ternyata", "karena", "bekal") if not str(angle.get(k) or "").strip()]
    additions = _valid_additions(angle.get("tambahan"), len(sources))
    if missing or len(additions) < MIN_ADDITIONS:
        reasons = [f"belum ada: {', '.join(missing)}"] if missing else []
        if len(additions) < MIN_ADDITIONS:
            reasons.append(f"hanya {len(additions)} fakta tambahan bersumber, minimal {MIN_ADDITIONS}")
        if angle.get("kurang"):
            reasons.append(str(angle["kurang"]))
        raise BahanKurang("Bahan belum cukup (" + "; ".join(reasons) + ").")
    return {**angle, "tambahan": additions, "perbedaan": _strings(angle.get("perbedaan"))}


def _finding_text(finding):
    return f"Tidak ditemukan di sumber: \"{finding['kutipan']}\" ({finding['alasan']})"


def _marker_position(markdown, quote):
    """Posisi aman untuk penanda, atau None bila kutipan tidak ada, tidak unik, atau di dalam alamat."""
    if not quote.strip():
        return None
    # Kata/angka utuh saja: "2" tidak cocok dengan "2026", "026" tidak cocok dengan "2.026".
    pattern = r"(?<!\w)(?<!\d[.,:])" + re.escape(quote) + r"(?!\w)(?![.,:]\d)"
    found = list(re.finditer(pattern, markdown))
    if len(found) != 1:
        return None
    start, end = found[0].span()
    for link in re.finditer(r"\[[^\]]*\]\([^)]*\)", markdown):
        if link.start() < end and start < link.end():
            in_url = start >= markdown.index("](", link.start())
            return None if in_url else max(end, link.end())
    return end


def mark_unverified(markdown, findings):
    """Beri penanda [CEK: ...] setelah kutipan yang tidak didukung sumber."""
    issues = []
    for f in findings:
        quote = f["kutipan"]
        issues.append(_finding_text(f))
        at = _marker_position(markdown, quote)
        if at is not None:
            reason = f["alasan"].replace("[", "(").replace("]", ")")
            markdown = f"{markdown[:at]} [CEK: {reason}]{markdown[at:]}"
    return markdown, issues


def _check(api_key, model, markdown, thread, notes, sources):
    """Kembalikan (masalah mutu, temuan fakta, gangguan pemeriksaan)."""
    issues = quality.check_thread_article(markdown, thread)
    try:
        data = _object(gemini.generate_json(
            api_key, model, thread_prompts.fact_check(markdown, thread, notes, sources), temperature=0.0))
        if not isinstance(data.get("tidak_ditemukan"), list):
            raise ApiError("bentuk jawaban salah")
    except (ApiError, requests.RequestException) as e:
        return issues, [], [f"Pemeriksaan fakta gagal ({e}); periksa sendiri semua fakta."]
    findings = [
        {"kutipan": str(f.get("kutipan") or ""), "alasan": " ".join(str(f.get("alasan") or "tidak didukung").split())}
        for f in data["tidak_ditemukan"] if isinstance(f, dict)
    ]
    return issues, findings, []


def _search_again(api_key, model, findings, notes, sources):
    """Cari lagi fakta yang meragukan; tambahkan hasilnya ke catatan riset bila ada sumbernya."""
    try:
        extra, found = gemini.research(api_key, model, thread_prompts.recheck(findings))
    except (ApiError, requests.RequestException):
        return notes, sources
    if not found:  # jawaban tanpa pencarian tidak bisa dipercaya
        return notes, sources
    known = {s["uri"] for s in sources}
    return f"{notes}\n\nHASIL CEK ULANG:\n{extra}", sources + [s for s in found if s["uri"] not in known]


def produce(api_key, model, thread, catatan):
    notes, sources = writer.research_prompted(api_key, model, thread_prompts.research(thread, catatan))
    angle = find_angle(api_key, model, thread, catatan, notes, sources)
    article = _article(gemini.generate_json(
        api_key, model, thread_prompts.write(thread, catatan, angle, notes, sources)))
    issues, findings, trouble = _check(api_key, model, article["markdown"], thread, notes, sources)
    for remove in (False, True):  # revisi kedua hanya untuk membuang fakta yang tetap tidak didukung
        if not findings and (remove or not issues):
            break
        if findings and not remove:
            notes, sources = _search_again(api_key, model, findings, notes, sources)
        problems = issues + [_finding_text(f) for f in findings]
        try:
            revised = _article(gemini.generate_json(
                api_key, model,
                thread_prompts.revise(article, problems, thread, catatan, angle, notes, sources, remove=remove),
                temperature=0.4))
        except (ApiError, requests.RequestException) as e:
            trouble = trouble + [f"Revisi otomatis gagal ({e}); ini versi sebelum revisi itu."]
            break
        article = {**article, **{k: v for k, v in revised.items() if v}}
        issues, findings, trouble = _check(api_key, model, article["markdown"], thread, notes, sources)
    markdown, unverified = mark_unverified(article["markdown"], findings)
    return {**article, "markdown": markdown}, angle, sources, issues + unverified + trouble
