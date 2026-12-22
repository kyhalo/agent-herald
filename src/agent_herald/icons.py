"""读取图标：内置名称或图片路径。SVG 会转成 PNG，因为 Windows 通知不能正确显示 SVG。"""

import hashlib
import struct
import time
from importlib.resources import files
from pathlib import Path

from .errors import NotifyError

BUILTIN = ("info", "success", "warning", "error", "progress", "reminder")
DEFAULT = "default"
SUFFIXES = (".png", ".jpg", ".jpeg", ".ico", ".svg")
SIZE = 256
SMALL_SIZE = 64  # 顶部小图标在 400% 缩放下的像素尺寸
UNUSED_SECONDS = 24 * 3600


def load(value: str, size: int = SIZE) -> tuple[bytes, str]:
    """返回图片内容和扩展名。size 是 SVG 转成 PNG 的边长。"""
    assets = files("agent_herald") / "assets"
    if value == DEFAULT:
        return (assets / "default.ico").read_bytes(), ".ico"
    if value in BUILTIN:
        return _render((assets / "icons" / f"{value}.svg").read_text(encoding="utf-8"), size), ".png"

    path = Path(value)
    suffix = path.suffix.lower()
    if not path.is_file():
        raise NotifyError("icon_not_found", f"图标不存在：{value}。内置图标：{'、'.join(BUILTIN)}")
    if suffix not in SUFFIXES:
        raise NotifyError("icon_unsupported", f"图标只支持 {'、'.join(SUFFIXES)}")
    if suffix != ".svg":
        return path.read_bytes(), suffix
    try:
        return _render(path.read_text(encoding="utf-8-sig"), size), ".png"
    except ValueError as error:
        raise NotifyError("icon_unsupported", f"无法读取 SVG：{error}") from error


def save(value: str, directory: Path, small: bool = False) -> Path:
    """保存一份副本，避免原文件移动后图标丢失。文件名取自内容，避免 Windows 显示旧缓存。

    small 表示用作通知顶部的小图标。
    """
    if small:
        try:
            content, suffix = _single_size_ico(*load(value, SMALL_SIZE))
        except (struct.error, IndexError) as error:
            raise NotifyError("icon_unsupported", f"图标文件已损坏：{value}") from error
    else:
        content, suffix = load(value)
    path = directory / f"{hashlib.sha256(content).hexdigest()[:16]}{suffix}"
    if path.exists():
        path.touch()
    else:
        directory.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return path


def delete_unused(directory: Path, used: str) -> None:
    """删除不再被任何通知引用的图片；保留一天内的，避免误删正在发布的通知所用的图片。"""
    for path in directory.glob("*"):
        if path.name not in used and time.time() - path.stat().st_mtime > UNUSED_SECONDS:
            path.unlink(missing_ok=True)


def _single_size_ico(content: bytes, suffix: str) -> tuple[bytes, str]:
    """转成只含一种尺寸的 ICO；不适用的图片原样返回。

    顶部小图标遇到多尺寸 ICO 时，Windows 会放大 16 像素的版本，导致模糊；图片过大则可能有锯齿。
    """
    header, entry = "<HHH", "<BBBBHHII"
    if suffix == ".png" and content[12:16] == b"IHDR":
        width, height = struct.unpack(">II", content[16:24])
        if max(width, height) > 256:
            return content, suffix
        fields, image = (width % 256, height % 256, 0, 0, 1, 32), content
    elif suffix == ".ico" and content[:4] == bytes([0, 0, 1, 0]):
        count = struct.unpack_from(header, content)[2]
        entries = [struct.unpack_from(entry, content, 6 + 16 * i) for i in range(count)]
        entries.sort(key=lambda item: (item[0] or 256, item[5]))  # 宽度为 0 表示 256
        *fields, size, offset = next(
            (item for item in entries if (item[0] or 256) >= SMALL_SIZE), entries[-1]
        )
        image = content[offset : offset + size]
    else:
        return content, suffix
    return struct.pack(header, 0, 1, 1) + struct.pack(entry, *fields, len(image), 22) + image, ".ico"


def _render(svg: str, size: int) -> bytes:
    import resvg_py  # 只在需要时加载

    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size))
