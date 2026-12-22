"""登记通知身份：决定 Toast 顶部显示的应用名和图标。"""

import os
import shutil
import winreg
from pathlib import Path

from . import icons


def data_dir() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "agent-herald"


def image_dir(source: str) -> Path:
    """单条通知所用图片的保存位置。"""
    return data_dir() / "images" / source


def app_id(source: str) -> str:
    return f"AgentHerald.{source}"


def _key_path(source: str) -> str:
    return rf"Software\Classes\AppUserModelId\{app_id(source)}"


def is_registered(source: str) -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, _key_path(source)))
        return True
    except FileNotFoundError:
        return False


def register(source: str, name: str, icon: str | None) -> Path:
    """登记或修改身份。icon 为 None 时保留已有图标，新身份则用默认图标。"""
    stored = None if icon else _current_icon(source)
    if stored is None:
        stored = icons.save(icon or icons.DEFAULT, _icon_dir(source), small=True)
        for path in _icon_dir(source).iterdir():
            if path != stored:
                path.unlink(missing_ok=True)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _key_path(source)) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, name)
        winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(stored))
    return stored


def unregister(source: str) -> None:
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _key_path(source))
    except FileNotFoundError:
        pass
    shutil.rmtree(_icon_dir(source), ignore_errors=True)
    shutil.rmtree(image_dir(source), ignore_errors=True)


def _icon_dir(source: str) -> Path:
    return data_dir() / "icons" / source


def _current_icon(source: str) -> Path | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _key_path(source)) as key:
            path = Path(winreg.QueryValueEx(key, "IconUri")[0])
    except FileNotFoundError:
        return None
    return path if path.is_file() else None
