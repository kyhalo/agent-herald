"""命令逻辑测试：用假的 Toast 后端，不弹通知，也不改注册表。"""

import json
import threading
from datetime import datetime, timedelta

import pytest

from agent_herald import cli, icons, identity, state, toast
from agent_herald.errors import NotifyError


@pytest.fixture
def calls(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(identity, "is_registered", lambda source: source != "unknown")
    for name in ("show", "update", "schedule", "clear"):
        monkeypatch.setattr(toast, name, lambda *a, _n=name, **k: calls.append((_n, a, k)))
    monkeypatch.setattr(toast, "unschedule", lambda source, id: id == "meeting")
    monkeypatch.setattr(toast, "scheduled", lambda source: [])
    monkeypatch.setattr(toast, "contents", lambda source: "")
    return calls


@pytest.fixture
def run(capsys):
    def run(*argv):
        code = cli.main(list(argv))
        out = capsys.readouterr().out
        assert out.count("\n") == 1 and out.isascii()
        return code, json.loads(out)

    return run


def test_send_without_state_writes_no_files(calls, run, tmp_path):
    code, out = run("send", "--id", "Build-1", "--title", "构建", "--progress", "0.1")
    assert (code, out["result"], out["id"]) == (0, "sent", "build-1")
    run("update", "build-1", "--progress", "0.6")
    assert [c[0] for c in calls] == ["show", "update"]
    assert list(tmp_path.rglob("*")) == []


def test_generates_id(calls, run):
    assert run("send", "--title", "a")[1]["id"] != run("send", "--title", "a")[1]["id"]


def test_unregistered_source_is_reported(calls, run):
    code, out = run("send", "--source", "unknown", "--title", "a")
    assert (code, out["error"], calls) == (1, "source_not_registered", [])


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["send"],
        ["send", "--title", " "],
        ["send", "--title", "a", "--status", "b"],
        ["send", "--title", "a", "--progress", "1.1"],
        ["send", "--title", "a", "--progress", "nan"],
        ["send", "--title", "a", "--progress", "0", "--state"],
        ["send", "--title", "a", "--progress", "0", "--in", "10m"],
        ["send", "--title", "a", "--in", "0s"],
        ["send", "--title", "a", "--in", "10m", "--at", "2099-01-01T00:00"],
        ["send", "--title", "a", "--at", "2000-01-01T00:00"],
        ["send", "--title", "a", "--id", "../x"],
        ["send", "--title", "a", "--id", "a."],
        ["send", "--title", "a", "--id", "a" * 64],
        ["update", "a"],
        ["reschedule", "a"],
        ["remove"],
    ],
)
def test_invalid_usage(calls, run, argv):
    code, out = run(*argv)
    assert (code, out["error"], calls) == (2, "usage", [])


def test_stale_update_is_skipped(calls, run, monkeypatch):
    clock = {"now": 100}
    monkeypatch.setattr(state, "process_started", lambda: clock["now"])
    run("send", "--id", "b", "--title", "a", "--progress", "0", "--state")
    clock["now"] = 300
    assert run("update", "b", "--progress", "0.6")[1]["result"] == "updated"
    clock["now"] = 200  # 较早发起，较晚到达
    code, out = run("update", "b", "--progress", "0.3")
    assert (code, out["result"]) == (0, "stale")
    clock["now"] = 400
    run("update", "b", "--progress", "0.9")
    assert [c[1][2]["progress"] for c in calls if c[0] == "update"] == ["0.6", "0.9"]


def test_final_send_deletes_state(calls, run):
    run("send", "--id", "b", "--title", "a", "--progress", "0", "--state")
    assert state.exists("agent", "b")
    run("send", "--id", "b", "--title", "完成")
    assert not state.exists("agent", "b")


def test_missing_toast_deletes_state(calls, run, monkeypatch):
    run("send", "--id", "b", "--title", "a", "--progress", "0", "--state")

    def missing(*args):
        raise NotifyError("not_found", "")

    monkeypatch.setattr(toast, "update", missing)
    assert run("update", "b", "--progress", "1")[1]["error"] == "not_found"
    assert not state.exists("agent", "b")


def test_expired_state_is_deleted(calls, run, monkeypatch):
    run("send", "--id", "old", "--title", "a", "--progress", "0", "--state")
    monkeypatch.setattr(state, "MAX_AGE_SECONDS", -1)
    run("send", "--id", "new", "--title", "a", "--progress", "0", "--state")
    assert not state.exists("agent", "old") and state.exists("agent", "new")


def test_lock_is_exclusive(calls):
    active, overlaps = [], []

    def work():
        with state.lock("agent"):
            overlaps.append(bool(active))
            active.append(1)
            threading.Event().wait(0.02)
            active.pop()

    threads = [threading.Thread(target=work) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert overlaps == [False] * 5


def test_schedule_and_cancel(calls, run):
    code, out = run("send", "--id", "m", "--title", "开会", "--in", "10m")
    delta = datetime.fromisoformat(out["time"]) - datetime.now().astimezone()
    assert out["result"] == "scheduled" and timedelta(minutes=9) < delta <= timedelta(minutes=10)
    assert run("cancel", "meeting")[0] == 0
    assert run("cancel", "other")[1]["error"] == "not_found"


def test_reschedule_keeps_unchanged_content(calls, run, monkeypatch):
    time = datetime.now().astimezone() + timedelta(hours=1)
    monkeypatch.setattr(toast, "scheduled", lambda s: [toast.Scheduled("m", "开会", "三楼", "file:///a.png", time)])
    assert run("reschedule", "m", "--title", "评审")[0] == 0
    _, (_, _, xml, new_time), _ = calls[-1]
    assert "评审" in xml and "三楼" in xml and "file:///a.png" in xml and new_time == time
    run("reschedule", "m", "--in", "2h", "--body", "")
    _, (_, _, xml, new_time), _ = calls[-1]
    assert "开会" in xml and "三楼" not in xml and new_time > time


def test_xml_is_escaped():
    xml = toast.build_xml("<b> & \"引号\"", "{progress}")
    assert "&lt;b&gt; &amp;" in xml and "<b>" not in xml


def test_progress_values():
    assert toast.progress_values(0.6, None) == {"progress": "0.6", "progressText": "60%"}
    assert toast.progress_values(0.6, "编译", "3/5")["progressText"] == "3/5"
    assert toast.progress_values("indeterminate", None)["progressText"] == ""
    assert toast.progress_values(None, "编译") == {"status": "编译"}


SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4"><circle cx="2" cy="2" r="2"/></svg>'


@pytest.mark.parametrize("name", icons.BUILTIN)
def test_builtin_icon_is_png(name):
    content, suffix = icons.load(name)
    assert suffix == ".png" and content.startswith(b"\x89PNG")


def test_send_with_icon_keeps_a_copy(calls, run, tmp_path):
    svg = tmp_path / "图标 1.svg"
    svg.write_text(SVG, encoding="utf-8")
    assert run("send", "--title", "a", "--icon", str(svg))[0] == 0
    saved = list(identity.image_dir("agent").iterdir())
    assert len(saved) == 1 and saved[0].suffix == ".png" and saved[0].name in calls[-1][1][2]


def test_invalid_icon(calls, run, tmp_path):
    (tmp_path / "a.svg").write_text("不是 SVG", encoding="utf-8")
    (tmp_path / "a.txt").write_text("a")
    assert run("send", "--title", "a", "--icon", "nope")[1]["error"] == "icon_not_found"
    for name in ("a.svg", "a.txt"):
        assert run("send", "--title", "a", "--icon", str(tmp_path / name))[1]["error"] == "icon_unsupported"
    assert calls == []


def test_unused_images_are_deleted(tmp_path, monkeypatch):
    used, unused = icons.save("info", tmp_path), icons.save("error", tmp_path)
    icons.delete_unused(tmp_path, used.name)
    assert unused.exists()  # 一天内的保留
    monkeypatch.setattr(icons, "UNUSED_SECONDS", -1)
    icons.delete_unused(tmp_path, used.name)
    assert used.exists() and not unused.exists()


@pytest.mark.parametrize("name", ["default", "success"])
def test_small_icon_has_a_single_size(tmp_path, name):
    path = icons.save(name, tmp_path, small=True)
    content = path.read_bytes()
    assert path.suffix == ".ico"
    assert content[4:8] == bytes([1, 0, 64, 64])  # 只有 1 张 64 像素的图
    assert content[23:26] == b"PNG"


@pytest.mark.parametrize("content", [bytes([0, 0, 1, 0]), bytes([0, 0, 1, 0, 0, 0]), bytes([0, 0, 1, 0, 2, 0])])
def test_corrupted_small_icon(tmp_path, content):
    (tmp_path / "a.ico").write_bytes(content)
    with pytest.raises(NotifyError, match="已损坏"):
        icons.save(str(tmp_path / "a.ico"), tmp_path / "out", small=True)
