import argparse
import json
import re
import sys
import uuid
from datetime import datetime, timedelta
from importlib.metadata import version

from . import icons, identity, state, toast
from .errors import NotifyError

DEFAULT_SOURCE = "agent"
UNITS = {"s": "seconds", "m": "minutes", "h": "hours", "d": "days"}


class Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise NotifyError("usage", f"{message}（用 {self.prog} --help 查看用法）")


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
        _print({"ok": True, **args.run(args)})
        return 0
    except NotifyError as error:
        _print({"ok": False, "error": error.code, "message": error.message})
        return 2 if error.code == "usage" else 1
    except OSError as error:
        _print({"ok": False, "error": "system", "message": str(error)})
        return 1


def build_parser() -> Parser:
    parser = Parser(prog="herald", description="供 AI Agent 使用的统一通知工具")
    parser.add_argument("--version", action="version", version=version("agent-herald"))
    commands = parser.add_subparsers(dest="command", required=True, metavar="命令")

    def add(name: str, run, help: str, source_required: bool = False) -> Parser:
        command = commands.add_parser(name, help=help, description=help)
        command.set_defaults(run=run)
        command.add_argument(
            "--source",
            type=identifier,
            required=source_required,
            default=None if source_required else DEFAULT_SOURCE,
            help="通知身份" + ("" if source_required else f"，默认 {DEFAULT_SOURCE}"),
        )
        return command

    setup = add("setup", run_setup, "登记或修改通知身份", source_required=True)
    setup.add_argument("--name", type=text, required=True, help="通知顶部显示的应用名")
    setup.add_argument(
        "--icon", help=f"通知顶部的小图标：图片路径，或 {icons.DEFAULT}（默认图标）；省略则保留已有图标"
    )

    add("remove", run_remove, "删除通知身份及其全部通知", source_required=True)

    send = add("send", run_send, "发布通知；ID 相同则替换原通知")
    send.add_argument("--id", type=identifier, help="通知 ID，之后用于更新或替换；省略则自动生成")
    send.add_argument("--title", type=text, required=True)
    send.add_argument("--body")
    _add_icon(send)
    _add_time(send)
    _add_progress(send)
    send.add_argument("--state", action="store_true", help="多方更新同一条通知时使用：跳过较早发起的更新")

    update = add("update", run_update, "原位更新进度，不会再次弹出")
    update.add_argument("id", type=identifier)
    _add_progress(update)

    reschedule = add("reschedule", run_reschedule, "修改尚未弹出的定时通知")
    reschedule.add_argument("id", type=identifier)
    _add_time(reschedule)
    reschedule.add_argument("--title", type=text)
    reschedule.add_argument("--body", help="传入空字符串可清除正文")
    _add_icon(reschedule)

    add("list", run_list, "列出尚未弹出的定时通知")

    cancel = add("cancel", run_cancel, "取消尚未弹出的定时通知")
    cancel.add_argument("id", type=identifier)
    return parser


def _add_time(parser: Parser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--in", dest="time", type=after, metavar="时长", help="多久后弹出，如 30s、10m、2h、1d")
    group.add_argument("--at", dest="time", type=at, metavar="时间", help="何时弹出，如 2030-01-31T09:00，默认本地时区")


def _add_icon(parser: Parser) -> None:
    parser.add_argument(
        "--icon",
        metavar="图标",
        help=f"正文左侧的大图标：{'、'.join(icons.BUILTIN)}，或图片路径（{'、'.join(icons.SUFFIXES)}）",
    )


def _add_progress(parser: Parser) -> None:
    parser.add_argument("--progress", type=progress, help=f"0 到 1，或 {toast.INDETERMINATE}（进度未知）")
    parser.add_argument("--progress-text", help="进度条右侧文字，如 15/26；省略则显示百分比")
    parser.add_argument("--status", type=text, help="进度条下方的状态文字")


# ---------- 参数类型 ----------


def identifier(value: str) -> str:
    # 用于注册表键名和文件名，Windows 不区分大小写，因此统一为小写
    value = value.lower()
    if len(value) > 63 or not re.fullmatch(r"[a-z0-9_-]([a-z0-9._-]*[a-z0-9_-])?", value):
        raise argparse.ArgumentTypeError("只能包含字母、数字、.、_、-，不能以 . 开头或结尾，最长 63 个字符")
    return value


def text(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("不能为空")
    return value


def progress(value: str) -> float | str:
    if value == toast.INDETERMINATE:
        return value
    try:
        number = float(value)
    except ValueError:
        number = -1
    if not 0 <= number <= 1:
        raise argparse.ArgumentTypeError(f"必须是 0 到 1 之间的数，或 {toast.INDETERMINATE}")
    return number


def after(value: str) -> datetime:
    match = re.fullmatch(r"([1-9]\d{0,5})([smhd])", value)
    if not match:
        raise argparse.ArgumentTypeError("格式应为 30s、10m、2h 或 1d")
    return datetime.now().astimezone() + timedelta(**{UNITS[match[2]]: int(match[1])})


def at(value: str) -> datetime:
    try:
        time = datetime.fromisoformat(value).astimezone()
    except (ValueError, OSError, OverflowError):
        raise argparse.ArgumentTypeError("格式应为 2030-01-31T09:00") from None
    if time <= datetime.now().astimezone():
        raise argparse.ArgumentTypeError("必须是将来的时间")
    return time


# ---------- 命令 ----------


def run_setup(args) -> dict:
    icon = identity.register(args.source, args.name, args.icon)
    return {"result": "registered", "source": args.source, "name": args.name, "icon": str(icon)}


def run_remove(args) -> dict:
    _require_source(args.source)
    toast.clear(args.source)
    identity.unregister(args.source)
    state.delete_all(args.source)
    return {"result": "removed", "source": args.source}


def run_send(args) -> dict:
    has_progress = args.progress is not None
    if not has_progress and (args.status or args.progress_text is not None or args.state):
        raise NotifyError("usage", "--status、--progress-text 和 --state 需要与 --progress 同用")
    if args.time and has_progress:
        raise NotifyError("usage", "定时通知不能带进度条，因为弹出后无法更新")
    if args.state and not args.id:
        raise NotifyError("usage", "--state 需要指定 --id")
    _require_source(args.source)

    id = args.id or uuid.uuid4().hex[:12]
    xml = toast.build_xml(args.title, args.body, _save_icon(args), has_progress)
    output = {"id": id, "source": args.source}

    if args.time:
        toast.schedule(args.source, id, xml, args.time)
        return {"result": "scheduled", **output, "time": _format(args.time)}

    values = {}
    if has_progress:
        values = toast.progress_values(args.progress, args.status or "进行中", args.progress_text)

    if args.state:
        with state.lock(args.source):
            state.delete_expired(args.source)
            toast.show(args.source, id, xml, values)
            state.save(args.source, id, state.process_started())
    elif state.exists(args.source, id):
        with state.lock(args.source):
            toast.show(args.source, id, xml, values)
            state.delete(args.source, id)
    else:
        toast.show(args.source, id, xml, values)
    toast.unschedule(args.source, id)  # 同一 ID 只保留最新的一条
    return {"result": "sent", **output}


def run_update(args) -> dict:
    values = toast.progress_values(args.progress, args.status, args.progress_text)
    if not values:
        raise NotifyError("usage", "至少需要 --progress、--progress-text 或 --status 之一")
    _require_source(args.source)
    output = {"id": args.id, "source": args.source}

    if not state.exists(args.source, args.id):
        toast.update(args.source, args.id, values)
        return {"result": "updated", **output}

    with state.lock(args.source):
        previous = state.load(args.source, args.id)
        if previous is None:  # 等待锁期间，通知已被最终结果替换
            return {"result": "stale", **output}
        started = state.process_started()
        if started < previous:
            return {"result": "stale", **output}
        try:
            toast.update(args.source, args.id, values)
        except NotifyError as error:
            if error.code == "not_found":
                state.delete(args.source, args.id)
            raise
        state.save(args.source, args.id, started)
    return {"result": "updated", **output}


def run_reschedule(args) -> dict:
    if all(value is None for value in (args.time, args.title, args.body, args.icon)):
        raise NotifyError("usage", "至少需要 --in、--at、--title、--body 或 --icon 之一")
    _require_source(args.source)
    current = next((item for item in toast.scheduled(args.source) if item.id == args.id), None)
    if current is None:
        raise NotifyError("not_found", f"没有尚未弹出的定时通知 {args.id}；若已弹出，可用 send 重新发布")
    title = current.title if args.title is None else args.title
    body = current.body if args.body is None else args.body
    icon = _save_icon(args) or current.icon
    time = args.time or current.time
    toast.schedule(args.source, args.id, toast.build_xml(title, body, icon), time)
    return {"result": "rescheduled", "id": args.id, "source": args.source, "time": _format(time)}


def run_list(args) -> dict:
    _require_source(args.source)
    items = [
        {"id": item.id, "title": item.title, "body": item.body, "time": _format(item.time)}
        for item in toast.scheduled(args.source)
    ]
    return {"result": "listed", "source": args.source, "scheduled": items}


def run_cancel(args) -> dict:
    _require_source(args.source)
    if not toast.unschedule(args.source, args.id):
        raise NotifyError("not_found", f"没有尚未弹出的定时通知 {args.id}")
    return {"result": "cancelled", "id": args.id, "source": args.source}


def _save_icon(args) -> str | None:
    if args.icon is None:
        return None
    directory = identity.image_dir(args.source)
    path = icons.save(args.icon, directory)
    icons.delete_unused(directory, used=toast.contents(args.source))
    return path.as_uri()


def _require_source(source: str) -> None:
    # 身份未登记时，Windows 会直接丢弃通知且不报错
    if not identity.is_registered(source):
        raise NotifyError(
            "source_not_registered",
            f'通知身份 {source} 尚未登记，请先运行：herald setup --source {source} --name "显示名称"',
        )


def _format(time: datetime) -> str:
    return time.isoformat(timespec="seconds")


def _print(output: dict) -> None:
    # 输出被捕获时转义非 ASCII 字符，避免调用方编码不同导致乱码
    print(json.dumps(output, ensure_ascii=not sys.stdout.isatty()))
