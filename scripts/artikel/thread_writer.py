"""Utas -> riset -> sudut -> tulis -> periksa -> (maks. satu) revisi."""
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


def _article(data):
    data = _object(data)
    if not str(data.get("markdown") or "").strip():
        raise ApiError("Gemini mengembalikan artikel kosong.")
    return data


def _valid_additions(items, n_sources):
    return [
        a for a in items or []
        if isinstance(a, dict) and str(a.get("fakta") or "").strip()
        and str(a.get("sumber")).isdigit() and 1 <= int(a["sumber"]) <= n_sources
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
    return {**angle, "tambahan": additions, "perbedaan": angle.get("perbedaan") or []}


def _finding_text(finding):
    return f"Tidak ditemukan di sumber: \"{finding['kutipan']}\" ({finding['alasan']})"


def mark_unverified(markdown, findings):
    """Beri penanda [CEK: ...] setelah kutipan yang tidak didukung sumber."""
    issues = []
    for f in findings:
        quote = f["kutipan"]
        issues.append(_finding_text(f))
        if quote and quote in markdown:
            reason = f["alasan"].replace("[", "(").replace("]", ")")
            markdown = markdown.replace(quote, f"{quote} [CEK: {reason}]", 1)
    return markdown, issues


def _check(api_key, model, markdown, thread, notes, sources):
    """Kembalikan (masalah mutu, temuan fakta, gangguan pemeriksaan)."""
    issues = quality.check_thread_article(markdown, thread)
    try:
        data = _object(gemini.generate_json(
            api_key, model, thread_prompts.fact_check(markdown, thread, notes, sources), temperature=0.0))
    except (ApiError, requests.RequestException) as e:
        return issues, [], [f"Pemeriksaan fakta gagal ({e}); periksa sendiri semua fakta."]
    findings = [
        {"kutipan": str(f.get("kutipan") or ""), "alasan": " ".join(str(f.get("alasan") or "tidak didukung").split())}
        for f in data.get("tidak_ditemukan") or [] if isinstance(f, dict)
    ]
    return issues, findings, []


def produce(api_key, model, thread, catatan):
    notes, sources = writer.research_prompted(api_key, model, thread_prompts.research(thread, catatan))
    angle = find_angle(api_key, model, thread, catatan, notes, sources)
    article = _article(gemini.generate_json(
        api_key, model, thread_prompts.write(thread, catatan, angle, notes, sources)))
    issues, findings, trouble = _check(api_key, model, article["markdown"], thread, notes, sources)
    if issues or findings:
        problems = issues + [_finding_text(f) for f in findings]
        try:
            article = _article(gemini.generate_json(
                api_key, model, thread_prompts.revise(article, problems, thread, notes), temperature=0.4))
            issues, findings, trouble = _check(api_key, model, article["markdown"], thread, notes, sources)
        except (ApiError, requests.RequestException) as e:
            trouble = trouble + [f"Revisi otomatis gagal ({e}); ini draf pertama."]
    markdown, unverified = mark_unverified(article["markdown"], findings)
    return {**article, "markdown": markdown}, angle, sources, issues + unverified + trouble
