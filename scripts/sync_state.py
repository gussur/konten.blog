"""Status sinkronisasi Threads -> Instagram/WordPress, dan hosting gambar slide di repo ini.

Instagram dan WordPress dicatat terpisah: bila salah satu gagal, hanya itu yang dicoba
lagi pada run berikutnya, paling banyak MAX_ATTEMPTS kali per utas.
"""
import json
import os
import shutil
import subprocess
import time

import requests

STATE_FILE = "sync_state.json"
TASKS = ("ig", "wp")
MAX_ATTEMPTS = 3
IMAGE_DIR = "ig"
KEEP_HOSTED = 5


def load(path=STATE_FILE):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


def save(state, path=STATE_FILE):
    with open(path, "w") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def plan(state, root_id, legacy_last_id=""):
    """Kembalikan (state, daftar tugas yang masih perlu dikerjakan untuk utas root_id)."""
    if state.get("thread_id") != root_id:
        if not state and legacy_last_id == root_id:
            # Sudah diproses oleh versi lama (last_thread_id.txt).
            return {"thread_id": root_id, "done": list(TASKS), "attempts": 1,
                    "hosted": []}, []
        state = {"thread_id": root_id, "done": [], "attempts": 0,
                 "hosted": state.get("hosted", [])}
    if state.get("attempts", 0) >= MAX_ATTEMPTS:
        return state, []
    return state, [t for t in TASKS if t not in state.get("done", [])]


def record(state, results):
    state = dict(state)
    state["done"] = [t for t in TASKS if t in state.get("done", []) or results.get(t)]
    state["attempts"] = state.get("attempts", 0) + 1
    return state


def raw_url(repo, sha, path):
    return f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"


def prune(hosted, keep=KEEP_HOSTED):
    return hosted[-keep:], hosted[:-keep]


def _git(*args):
    subprocess.run(["git", *args], check=True)


def host_images(files, root_id, state):
    """Salin slide ke ig/<root_id>/, commit, push, dan kembalikan URL raw GitHub-nya."""
    repo = os.environ["GITHUB_REPOSITORY"]
    folder = f"{IMAGE_DIR}/{root_id}"
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name in files:
        dest = f"{folder}/{os.path.basename(name)}"
        shutil.copyfile(name, dest)
        paths.append(dest)

    hosted = [h for h in state.get("hosted", []) if h != root_id] + [root_id]
    keep, drop = prune(hosted)
    for old in drop:
        if os.path.isdir(f"{IMAGE_DIR}/{old}"):
            _git("rm", "-r", "-q", f"{IMAGE_DIR}/{old}")
    state["hosted"] = keep

    _git("add", "-f", folder)  # slide_*.jpg ada di .gitignore
    _git("commit", "-q", "-m", f"chore: slide Instagram utas {root_id}")
    _git("pull", "--rebase", "-q")
    _git("push", "-q")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                         capture_output=True, text=True).stdout.strip()
    urls = [raw_url(repo, sha, p) for p in paths]
    _wait_public(urls[0])
    return urls


def _wait_public(url, tries=10):
    for _ in range(tries):
        try:
            r = requests.head(url, timeout=30)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(3)
    raise RuntimeError(f"Gambar slide belum bisa diakses publik: {url}")
