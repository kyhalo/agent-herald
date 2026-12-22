"""Windows Toast 接口的薄封装。"""

import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta

import winrt.windows.foundation  # noqa: F401  winrt 按需加载类型时需要
import winrt.windows.foundation.collections  # noqa: F401
from winrt.windows.data.xml.dom import XmlDocument
from winrt.windows.ui.notifications import (
    NotificationData,
    NotificationSetting,
    NotificationUpdateResult,
    ScheduledToastNotification,
    ToastNotification,
    ToastNotificationManager,
)

from .errors import NotifyError
from .identity import app_id

INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class Scheduled:
    id: str
    title: str
    body: str | None
    icon: str | None  # 图片 URI
    time: datetime


def build_xml(
    title: str, body: str | None = None, icon: str | None = None, progress: bool = False
) -> str:
    toast = ET.Element("toast")
    binding = ET.SubElement(ET.SubElement(toast, "visual"), "binding", template="ToastGeneric")
    ET.SubElement(binding, "text").text = title
    if body:
        ET.SubElement(binding, "text").text = body
    if icon:
        ET.SubElement(binding, "image", placement="appLogoOverride", src=icon)
    if progress:
        ET.SubElement(
            binding,
            "progress",
            value="{progress}",
            valueStringOverride="{progressText}",
            status="{status}",
        )
    return ET.tostring(toast, encoding="unicode")


def progress_values(
    progress: float | str | None, status: str | None, text: str | None = None
) -> dict[str, str]:
    """只返回有变化的字段；Windows 会保留未提交的字段。"""
    values = {}
    if progress is not None:
        values["progress"] = str(progress)
        values["progressText"] = "" if progress == INDETERMINATE else f"{round(progress * 100)}%"
    if text is not None:
        values["progressText"] = text
    if status is not None:
        values["status"] = status
    return values


def show(source: str, id: str, xml: str, values: dict[str, str]) -> None:
    notifier = _notifier(source)
    _check_enabled(notifier)
    toast = ToastNotification(_document(xml))
    toast.tag = toast.group = id
    if values:
        toast.data = _data(values)
    notifier.show(toast)


def update(source: str, id: str, values: dict[str, str]) -> None:
    # 对没有进度条的通知，Windows 也会返回成功，需要自己检查
    for item in ToastNotificationManager.history.get_history(app_id(source)):
        if item.tag == id and "<progress" not in item.content.get_xml():
            raise NotifyError("no_progress", f"通知 {id} 没有进度条；可用 send 重新发布")

    result = _notifier(source).update_with_tag_and_group(_data(values), id, id)
    if result == NotificationUpdateResult.NOTIFICATION_NOT_FOUND:
        raise NotifyError("not_found", f"找不到通知 {id}，可能已被用户关闭；可用 send 重新发布")
    if result != NotificationUpdateResult.SUCCEEDED:
        raise NotifyError("update_failed", f"Windows 未能更新通知 {id}")


def schedule(source: str, id: str, xml: str, when: datetime) -> None:
    """加入计划；同一 ID 已有的计划会被替换。先加后删，失败时保留旧计划。"""
    notifier = _notifier(source)
    if not _check_enabled(notifier):
        _activate(notifier, source)
    old = _pending(notifier, id)
    toast = ScheduledToastNotification(_document(xml), when)
    toast.tag = toast.group = id
    notifier.add_to_schedule(toast)
    for item in old:
        notifier.remove_from_schedule(item)


def unschedule(source: str, id: str) -> bool:
    notifier = _notifier(source)
    pending = _pending(notifier, id)
    for item in pending:
        notifier.remove_from_schedule(item)
    return bool(pending)


def scheduled(source: str) -> list[Scheduled]:
    items = []
    for item in _notifier(source).get_scheduled_toast_notifications():
        root = ET.fromstring(item.content.get_xml())
        texts = [node.text or "" for node in root.iter("text")]
        image = root.find(".//image")
        items.append(
            Scheduled(
                id=item.tag,
                title=texts[0] if texts else "",
                body=texts[1] if len(texts) > 1 else None,
                icon=None if image is None else image.get("src"),
                time=item.delivery_time.astimezone(),
            )
        )
    return sorted(items, key=lambda item: item.time)


def contents(source: str) -> str:
    """该身份全部通知的 XML，包括尚未弹出的；用于判断图片是否仍在使用。"""
    history = ToastNotificationManager.history.get_history(app_id(source))
    pending = _notifier(source).get_scheduled_toast_notifications()
    return "".join(item.content.get_xml() for item in [*history, *pending])


def clear(source: str) -> None:
    """移除该身份的全部通知，包括尚未弹出的。"""
    notifier = _notifier(source)
    for item in notifier.get_scheduled_toast_notifications():
        notifier.remove_from_schedule(item)
    ToastNotificationManager.history.clear(app_id(source))


def _notifier(source: str):
    return ToastNotificationManager.create_toast_notifier(app_id(source))


def _check_enabled(notifier) -> bool:
    """通知被关闭时报错；新身份从未发布过通知、Windows 还不认识它时返回 False。"""
    try:
        setting = notifier.setting
    except OSError:
        return False
    if setting != NotificationSetting.ENABLED:
        raise NotifyError("disabled", f"Windows 设置中已关闭通知（{setting.name}）")
    return True


def _activate(notifier, source: str) -> None:
    """静默发布并移除一条通知。否则新身份的第一条定时通知会被 Windows 直接丢弃。"""
    toast = ToastNotification(_document(build_xml("初始化")))
    toast.tag = toast.group = "agent-herald-init"
    toast.suppress_popup = True
    toast.expiration_time = datetime.now().astimezone() + timedelta(seconds=10)  # 移除失败时的兜底
    notifier.show(toast)
    # 发布是异步的，要等它进入通知中心后才能移除
    history = ToastNotificationManager.history
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if any(item.tag == toast.tag for item in history.get_history(app_id(source))):
            break
        time.sleep(0.02)
    history.remove(toast.tag, toast.group, app_id(source))


def _pending(notifier, id: str) -> list:
    return [item for item in notifier.get_scheduled_toast_notifications() if item.tag == id]


def _document(xml: str) -> XmlDocument:
    document = XmlDocument()
    document.load_xml(xml)
    return document


def _data(values: dict[str, str]) -> NotificationData:
    data = NotificationData()
    # 0 表示不检查先后。不要自行编号：Windows 会忽略较小的序号，却仍返回成功
    data.sequence_number = 0
    for key, value in values.items():
        data.values[key] = value
    return data
