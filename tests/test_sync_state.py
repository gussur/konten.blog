import sync_state as ss


def test_new_thread_needs_both():
    state, tasks = ss.plan({}, "A", legacy_last_id="")
    assert tasks == ["ig", "wp"]
    assert state["thread_id"] == "A" and state["attempts"] == 0


def test_legacy_marker_means_already_done():
    state, tasks = ss.plan({}, "A", legacy_last_id="A")
    assert tasks == []


def test_only_failed_part_is_retried():
    state = {"thread_id": "A", "done": ["wp"], "attempts": 1}
    state, tasks = ss.plan(state, "A")
    assert tasks == ["ig"]


def test_gives_up_after_max_attempts():
    state = {"thread_id": "A", "done": [], "attempts": 3}
    state, tasks = ss.plan(state, "A")
    assert tasks == []


def test_newer_thread_resets_state():
    state = {"thread_id": "A", "done": [], "attempts": 2}
    state, tasks = ss.plan(state, "B")
    assert tasks == ["ig", "wp"] and state["attempts"] == 0


def test_record_counts_attempt_and_successes():
    state = {"thread_id": "A", "done": [], "attempts": 0}
    state = ss.record(state, {"ig": True, "wp": False})
    assert state == {"thread_id": "A", "done": ["ig"], "attempts": 1}


def test_raw_url():
    assert ss.raw_url("gussur/konten.blog", "abc123", "ig/A/slide_0.jpg") == \
        "https://raw.githubusercontent.com/gussur/konten.blog/abc123/ig/A/slide_0.jpg"


def test_prune_keeps_newest(tmp_path):
    hosted = ["1", "2", "3", "4", "5", "6"]
    keep, drop = ss.prune(hosted, keep=5)
    assert keep == ["2", "3", "4", "5", "6"] and drop == ["1"]
