# Otomatisasi Draf Artikel gussur.com — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dua kali seminggu, GitHub Actions memilih ide artikel berskor tertinggi, merisetnya dengan sumber nyata, menulis draf ±1.000 kata bergaya gussur.com, dan menyimpannya sebagai draft WordPress.

**Architecture:** Paket Python `scripts/artikel/` (satu file per tanggung jawab: HTTP, Gemini, sumber ide, WordPress, prompt, pemeriksa mutu) dirangkai oleh `scripts/make_article.py`. Gemini dipanggil lewat REST memakai `requests` (tanpa SDK). Semua kegagalan inti membuat run merah; sumber ide opsional yang gagal hanya memberi `::warning::`.

**Tech Stack:** Python 3.10, `requests`, `pytest` (uji dengan respons tiruan, tanpa jaringan), GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-17-artikel-otomatis-design.md`

## Global Constraints

- Draf selalu `status: draft`; tidak pernah `publish`.
- Jadwal: Senin & Kamis pagi WIB → cron `13 0 * * 1,4` (UTC) + `workflow_dispatch`.
- Panjang draf: 800–1.300 kata (target ±1.000).
- Minimal 3 "hal yang bisa langsung dipakai pembaca", minimal 2 sumber web nyata.
- Bahasa Indonesia, orang pertama, santai; daftar larangan gaya puitis (lihat Task 5).
- Tidak mengarang pengalaman pribadi: pakai penanda `[PENGALAMAN AGUS: ...]`.
- Secret baru hanya `GEMINI_API_KEY`; variabel opsional `GEMINI_MODEL`. Secret lain dipakai ulang: `WP_URL`, `WP_USERNAME`, `WP_APP_PASSWORD`, `THREADS_ACCESS_TOKEN`.
- Pesan log/error dalam Bahasa Indonesia, dengan prefiks `::error::` / `::warning::`.
- Tidak menambah dependensi selain `requests` dan `pytest`.

## Review Focus

1. Gemini mengembalikan JSON rusak/terpotong → coba ulang sekali, lalu run merah dengan potongan respons di pesan (Task 2).
2. Riset menghasilkan < 2 sumber → run merah "riset kurang sumber", draf tidak dikirim (Task 6).
3. Token Threads tak punya izin insights / Google Suggest diblokir → warning, lanjut dengan sumber lain; run merah hanya jika total calon ide = 0 (Task 3).
4. Semua calon ide mirip judul yang sudah ada → run merah dengan daftar judul yang bentrok (Task 5).
5. Draf masih puitis/terlalu pendek setelah satu kali revisi → tetap disimpan sebagai draft, tapi kotak catatan memuat daftar masalah mutu dan run memberi warning (Task 6).

---

### Task 1: Modul HTTP bersama + kerangka uji

**Files:**
- Create: `scripts/artikel/__init__.py` (kosong), `scripts/artikel/http.py`, `tests/conftest.py`, `tests/test_http.py`, `requirements-dev.txt` (`pytest`)
- Modify: `scripts/sync_threads.py` (impor `ApiError, check, get, post` dari `artikel.http`, hapus salinannya; perilaku tetap)

**Interfaces:**
- Produces: `class ApiError(RuntimeError)`; `check(resp, service: str) -> dict`; `get(url, service, **kw) -> dict`; `post(url, service, **kw) -> dict`; `TIMEOUT = 60`. Petunjuk khusus Meta (190 → token kedaluwarsa, "checkpoint" → verifikasi akun) tetap di `check`.
- `tests/conftest.py` menambahkan `scripts/` ke `sys.path` dan menyediakan fixture `fake_response(status, data)`.

- [ ] Step 1: tulis `test_check_returns_dict_on_200`, `test_check_raises_with_token_hint_on_190`, `test_check_raises_checkpoint_hint`, `test_check_handles_non_json_body` (`ApiError` memuat "HTTP 502").
- [ ] Step 2: `pytest tests/test_http.py -v` → FAIL (modul belum ada).
- [ ] Step 3: pindahkan kode dari `sync_threads.py` ke `artikel/http.py`; `sync_threads.py` mengimpornya.
- [ ] Step 4: `pytest -v` → PASS; `python -m py_compile scripts/*.py` → OK.
- [ ] Step 5: commit "Extract shared HTTP helpers".

### Task 2: Klien Gemini

**Files:** Create `scripts/artikel/gemini.py`, `tests/test_gemini.py`

**Interfaces:**
- Consumes: `artikel.http.get/post/ApiError`.
- Produces:
  - `resolve_model(api_key: str, preferred: str = "") -> str` — kalau `preferred` diisi dan ada di `GET https://generativelanguage.googleapis.com/v1beta/models?key=...` (dengan halaman `pageToken`), pakai itu; kalau `preferred` tak ada → `ApiError` berisi daftar nama model berawalan `gemini-` yang mendukung `generateContent`. Kalau kosong: pilih model `gemini-*-flash` terbaru yang namanya tidak memuat `preview`, `exp`, `lite`, `tts`, `image`, `live`, `audio`, `embedding` (urut versi numerik menurun).
  - `generate_json(api_key, model, prompt: str, temperature=0.7) -> dict` — `generationConfig.responseMimeType = "application/json"`; parse `candidates[0].content.parts[*].text`; JSON rusak → kirim ulang sekali; gagal lagi → `ApiError("Gemini mengembalikan JSON tidak valid: <200 karakter pertama>")`.
  - `research(api_key, model, prompt: str) -> tuple[str, list[dict]]` — `tools: [{"google_search": {}}]`; kembalikan teks dan sumber dari `candidates[0].groundingMetadata.groundingChunks[*].web` sebagai `{"title", "uri"}`, unik per `uri`.
  - HTTP 429 → `ApiError` berisi "kuota Gemini habis".

- [ ] Step 1: uji `test_resolve_model_picks_newest_stable_flash` (daftar: `models/gemini-2.5-flash`, `models/gemini-3-flash-preview`, `models/gemini-3-flash`, `models/gemini-3-flash-lite` → `"gemini-3-flash"`), `test_resolve_model_unknown_preferred_lists_options`, `test_generate_json_retries_once_then_raises`, `test_generate_json_parses_object`, `test_research_returns_unique_sources`, `test_429_message`.
- [ ] Step 2: jalankan → FAIL.
- [ ] Step 3: implementasi.
- [ ] Step 4: `pytest tests/test_gemini.py -v` → PASS.
- [ ] Step 5: commit "Add Gemini REST client".

### Task 3: Sumber calon ide

**Files:** Create `scripts/artikel/ideas.py`, `tests/test_ideas.py`

**Interfaces:**
- Produces:
  - `PILLARS = ["lari", "sepeda touring", "bikepacking", "merakit sepeda", "perjalanan murah", "naik gunung", "jalan kaki keliling kota"]`
  - `threads_top_posts(token: str, limit: int = 50, top: int = 8) -> list[dict]` — `/me/threads` lalu `/{id}/insights?metric=likes,replies,reposts,quotes`; skor = jumlah metrik; hasil `{"source": "threads", "text": <teks ≤ 300 karakter>, "score": int}`.
  - `search_suggestions(pillars: list[str]) -> list[dict]` — `GET https://suggestqueries.google.com/complete/search?client=firefox&hl=id&q=<pilar>` untuk tiap pilar dan pilar + " cara"/" tips"; hasil `{"source": "google", "text": <saran>}`, unik.
  - `collect_candidates(threads_token: str) -> list[dict]` — gabungkan keduanya; sumber yang melempar `ApiError`/`requests.RequestException` → `print("::warning::...")` dan lanjut; total 0 → `ApiError("Tidak ada calon ide dari sumber mana pun")`.

- [ ] Step 1: uji `test_threads_top_posts_ranks_by_engagement`, `test_search_suggestions_dedupes`, `test_collect_warns_and_continues_when_threads_fails` (cek output memuat `::warning::`), `test_collect_raises_when_all_sources_empty`.
- [ ] Step 2: jalankan → FAIL. Step 3: implementasi. Step 4: PASS. Step 5: commit "Collect article idea candidates".

### Task 4: WordPress — judul lama & simpan draft

**Files:** Create `scripts/artikel/wordpress.py`, `tests/test_wordpress.py`

**Interfaces:**
- Produces:
  - `existing_titles(wp_url, user, password) -> list[str]` — `GET /wp-json/wp/v2/posts?status=publish,draft&per_page=100&page=N&_fields=title` sampai halaman kosong/400; teks judul tanpa tag HTML/entitas.
  - `create_draft(wp_url, user, password, title: str, html: str, excerpt: str) -> int` — `POST /wp-json/wp/v2/posts` dengan `status: "draft"`; kembalikan `id`.

- [ ] Step 1: uji `test_existing_titles_paginates_and_unescapes` (`"Merakit Sepeda Turing &#8211; Bagian 1"` → `"Merakit Sepeda Turing – Bagian 1"`), `test_create_draft_always_draft` (payload `status == "draft"`).
- [ ] Step 2–5: FAIL → implementasi → PASS → commit "Add WordPress draft helpers".

### Task 5: Prompt, penilaian, dan pemilihan ide

**Files:** Create `scripts/artikel/prompts.py`, `scripts/artikel/select.py`, `tests/test_select.py`

**Interfaces:**
- Produces:
  - `prompts.STYLE_GUIDE: str` — gaya gussur.com (ringkas dari profil di my-blog-ai: santai, orang pertama, kalimat pendek menohok diselingi kalimat naratif, humor ringan, sesekali bahasa Jawa/Sunda), plus aturan: tidak puitis, maksimal satu kiasan per bagian.
  - `prompts.BANNED_PHRASES: list[str]` — minimal: "sejatinya", "hakikatnya", "dalam diam", "menyapa jiwa", "bisikan", "sang waktu", "relung", "syahdu", "merajut", "menyusuri lorong", "semesta", "senja yang".
  - `prompts.scoring_prompt(candidates: list[dict], titles: list[str]) -> str` — minta JSON `{"ideas": [{"title", "angle", "keyword", "fit", "shareable", "useful", "reason"}]}` (skor 1–5), maksimal 5 ide, dilarang mirip `titles`. Contoh patokan: "merakit sepeda turing" = artikel terlaris (praktis, evergreen, dicari).
  - `select.too_similar(a: str, b: str) -> bool` — Jaccard token (huruf kecil, buang kata umum "dan", "di", "ke", "yang", "untuk", "cara", "tips") ≥ 0.5.
  - `select.choose_idea(ideas: list[dict], titles: list[str]) -> tuple[dict, list[dict]]` — total = fit + shareable + useful; buang yang `too_similar` dengan judul mana pun; kembalikan (terpilih, sisanya urut skor); kosong → `ApiError` berisi judul yang bentrok.

- [ ] Step 1: uji `test_choose_idea_highest_total`, `test_choose_idea_skips_similar_existing_title` (ide "Cara Merakit Sepeda Turing" vs judul "Merakit Sepeda Turing Sendiri" → dilewati), `test_choose_idea_raises_when_all_similar`, `test_scoring_prompt_mentions_existing_titles`.
- [ ] Step 2–5: FAIL → implementasi → PASS → commit "Score and select article ideas".

### Task 6: Riset, tulis, periksa mutu

**Files:** Create `scripts/artikel/writer.py`, `scripts/artikel/quality.py`, `tests/test_writer.py`, `tests/test_quality.py`

**Interfaces:**
- Consumes: `gemini.generate_json`, `gemini.research`, `prompts.*`.
- Produces:
  - `quality.check_draft(markdown: str) -> list[str]` — masalah dalam Bahasa Indonesia: jumlah kata di luar 800–1.300; frasa terlarang (sebut frasanya); bagian "takeaway" < 3 butir (butir = baris diawali `- ` atau `1.` di bawah judul bagian yang memuat "Yang bisa langsung"); rata-rata kalimat > 22 kata.
  - `writer.research_idea(api_key, model, idea) -> tuple[str, list[dict]]` — < 2 sumber → `ApiError("Riset kurang sumber (n sumber) untuk ide: ...")`.
  - `writer.write_article(api_key, model, idea, notes: str, sources: list[dict]) -> dict` — JSON `{"titles": [3 judul], "meta_description": str ≤ 155 karakter, "markdown": str}`; wajib ada bagian "## Yang bisa langsung kamu pakai"; penanda `[PENGALAMAN AGUS: ...]`; hanya fakta dari `notes`.
  - `writer.revise_article(api_key, model, article: dict, issues: list[str]) -> dict` — satu kali revisi dengan daftar masalah.
  - `writer.produce(api_key, model, idea) -> tuple[dict, list[dict], list[str]]` — riset → tulis → periksa → (jika ada masalah) revisi sekali → periksa lagi; kembalikan (artikel, sumber, masalah_tersisa).

- [ ] Step 1: uji `test_check_draft_flags_banned_phrase`, `test_check_draft_flags_short_and_few_takeaways`, `test_check_draft_clean_passes` (fixture draf 1.000 kata bersih → `[]`), `test_research_idea_requires_two_sources`, `test_produce_revises_once_then_returns_remaining_issues`.
- [ ] Step 2–5: FAIL → implementasi → PASS → commit "Research, write and quality-check drafts".

### Task 7: Perangkai, workflow, dokumentasi

**Files:** Create `scripts/make_article.py`, `scripts/artikel/render.py`, `tests/test_make_article.py`, `.github/workflows/article-draft.yml`; Modify `README.md`

**Interfaces:**
- Produces:
  - `render.to_html(markdown: str) -> str` — konversi minimal tanpa dependensi: `##`/`###` → `<h2>`/`<h3>`, daftar `- `/`1.` → `<ul>`/`<ol>`, `**tebal**`, paragraf `<p>`, tautan `[t](u)`.
  - `render.note_box(idea, others: list[dict], sources, titles: list[str], meta: str, issues: list[str]) -> str` — `<div>` berlatar kuning muda berjudul "Catatan otomatis (hapus sebelum terbit)": alasan + skor ide, 3 ide lain yang kalah, 3 usulan judul, meta description, daftar sumber bertautan, dan masalah mutu tersisa (jika ada).
  - `make_article.main()` — baca env, `resolve_model`, `existing_titles`, `collect_candidates`, `generate_json(scoring_prompt)`, `choose_idea`, `produce`, `create_draft(title=titles[0], html=note_box + to_html(markdown), excerpt=meta)`; cetak "Draf dibuat (ID: n): <judul>"; `ApiError` → `::error::` + exit 1; masalah mutu tersisa → `::warning::`.
  - Workflow: cron `13 0 * * 1,4` + `workflow_dispatch`, `actions/checkout@v5`, `actions/setup-python@v6` (3.10), `pip install requests`, langkah `python scripts/make_article.py` dengan env `GEMINI_API_KEY`, `GEMINI_MODEL: ${{ vars.GEMINI_MODEL }}`, `WP_URL`, `WP_USERNAME`, `WP_APP_PASSWORD`, `THREADS_ACCESS_TOKEN`. Tambah job uji di workflow yang sama? Tidak — tambahkan langkah `pip install pytest && pytest -q` sebelum langkah utama supaya kode rusak tidak menulis draf.
  - README: bagian singkat "Draf artikel otomatis": jadwal, secret `GEMINI_API_KEY`, variabel `GEMINI_MODEL` opsional, cara menjalankan manual.

- [ ] Step 1: uji `test_to_html_basic_blocks`, `test_note_box_contains_sources_and_issues`, `test_main_happy_path_creates_draft` (semua fungsi luar di-monkeypatch; payload WordPress `status == "draft"`, judul = `titles[0]`), `test_main_exits_1_on_api_error`.
- [ ] Step 2–5: FAIL → implementasi → `pytest -q` semua PASS; `python -c "import yaml; yaml.safe_load(open('.github/workflows/article-draft.yml'))"` OK → commit "Wire article draft pipeline and workflow".
