"""真实环境测试：每条命令都是独立进程，并从通知中心读回结果。

Windows 对未生效的操作也常返回成功，因此不能只看命令的返回值。
"""

import json
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import pytest

from agent_herald import identity, toast

pytestmark = pytest.mark.windows

HERALD = [sys.executable, "-c", "import sys; from agent_herald.cli import main; sys.exit(main())"]


@pytest.fixture
def source():
    source = f"test-{uuid.uuid4().hex[:8]}"
    herald(source, "setup", "--name", "自动测试")
    yield source
    if identity.is_registered(source):
        herald(source, "remove")


def herald(source, command, *argv):
    process = subprocess.run(
        [*HERALD, command, "--source", source, *argv], capture_output=True, text=True, timeout=30
    )
    return json.loads(process.stdout)


def shown(source):
    history = toast.ToastNotificationManager.history.get_history(identity.app_id(source))
    return {item.tag: dict(item.data.values.items()) if item.data else {} for item in history}


def wait_for(condition, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


def progress(source, id):
    return shown(source).get(id, {}).get("progress")


@pytest.mark.parametrize("flags", [[], ["--state"]])
def test_update_takes_effect(source, flags):
    herald(source, "send", "--id", "a", "--title", "更新测试", "--progress", "0", "--status", "开始", *flags)
    for value in ("0.4", "0.8"):
        assert herald(source, "update", "a", "--progress", value)["result"] == "updated"
        assert wait_for(lambda: progress(source, "a") == value)
    assert shown(source)["a"]["status"] == "开始"

    assert herald(source, "send", "--id", "a", "--title", "更新完成")["ok"]
    assert wait_for(lambda: shown(source) == {"a": {}})
    assert herald(source, "update", "a", "--progress", "1")["error"] == "no_progress"
    assert herald(source, "update", "missing", "--progress", "1")["error"] == "not_found"


def test_late_update_is_stale(source):
    herald(source, "send", "--id", "a", "--title", "并发测试", "--progress", "0", "--state")
    # 先启动，但晚于后面的命令执行更新
    code = "import sys, time; time.sleep(3); from agent_herald.cli import main; sys.exit(main())"
    early = subprocess.Popen(
        [sys.executable, "-c", code, "update", "--source", source, "a", "--progress", "0.3"],
        stdout=subprocess.PIPE,
        text=True,
    )
    time.sleep(0.5)
    assert herald(source, "update", "a", "--progress", "0.6")["result"] == "updated"
    assert json.loads(early.communicate(timeout=30)[0])["result"] == "stale"
    time.sleep(1)
    assert progress(source, "a") == "0.6"


def test_first_toast_can_be_scheduled(source):
    herald(source, "send", "--id", "a", "--title", "定时测试", "--in", "4s")
    herald(source, "send", "--id", "b", "--title", "重建测试", "--in", "1h")
    herald(source, "send", "--id", "c", "--title", "不应弹出", "--in", "4s")
    assert herald(source, "reschedule", "b", "--in", "5s")["result"] == "rescheduled"
    assert herald(source, "cancel", "c")["result"] == "cancelled"
    assert [item["id"] for item in herald(source, "list")["scheduled"]] == ["a", "b"]
    assert wait_for(lambda: set(shown(source)) == {"a", "b"}, 12)
    assert herald(source, "list")["scheduled"] == []


def test_remove_leaves_nothing(source):
    herald(source, "send", "--id", "a", "--title", "清理测试", "--progress", "0", "--state")
    herald(source, "send", "--id", "b", "--title", "不应弹出", "--in", "1h")
    assert herald(source, "remove")["result"] == "removed"
    assert not identity.is_registered(source)
    assert not (identity.data_dir() / "icons" / source).exists()
    assert not (identity.data_dir() / "state" / source).exists()
    # 重新登记同一身份后，定时通知仍可用
    herald(source, "setup", "--name", "自动测试")
    assert herald(source, "list")["scheduled"] == []
    herald(source, "send", "--id", "c", "--title", "重新登记后定时", "--in", "4s")
    assert wait_for(lambda: "c" in shown(source), 10)


def test_icons(source):
    first = herald(source, "setup", "--name", "自动测试", "--icon", "success")["icon"]
    assert herald(source, "setup", "--name", "改名")["icon"] == first  # 改名不丢失图标
    assert herald(source, "setup", "--name", "改名", "--icon", "default")["icon"] != first
    assert not Path(first).exists()

    herald(source, "send", "--id", "a", "--title", "图标测试", "--in", "1h", "--icon", "reminder")
    herald(source, "reschedule", "a", "--title", "改标题")
    [item] = toast.scheduled(source)
    assert item.title == "改标题" and item.icon and Path(url2pathname(urlparse(item.icon).path)).is_file()
    herald(source, "remove")
    assert not identity.image_dir(source).exists()
