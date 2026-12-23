# agent-herald

简体中文 | [English](https://github.com/kyhalo/agent-herald/blob/main/README.en.md)

供 AI Agent 使用的统一通知工具。Agent 用一条命令就能发布 Windows 桌面通知、定时提醒和实时进度，不必每次重写通知代码。

- **立即发布**：任务完成、失败或需要注意时通知用户。
- **定时提醒**：由 Windows 按时弹出，命令退出后仍有效，可改期和取消。
- **实时进度**：原位更新进度条，不会反复弹出。
- **自定义外观**：可设置应用名和图标，内置六种状态图标，支持 SVG。
- **附带 Skill**：告诉 Agent 何时通知、如何调用。

目前只支持 Windows，在 Windows 11 上测试。

## 安装

需要 [uv](https://docs.astral.sh/uv/)。

```powershell
# 安装命令
uv tool install agent-herald

# 安装 Skill（需要 Node.js）
npx skills add kyhalo/agent-herald -g

# 登记通知身份：通知顶部显示的应用名和图标
herald setup --source agent --name "AI Agent"
```

## 使用

`hrd` 是 `herald` 的缩写，两者用法相同。

### 立即发布

```powershell
herald send --title "构建完成" --body "用时 3 分钟" --icon success
```

### 实时进度

```powershell
herald send --id build-1 --title "正在构建" --progress 0 --status "准备中" --icon progress
herald update build-1 --progress 0.6 --status "正在编译"
herald send --id build-1 --title "构建完成" --icon success
```

对同一 ID 再次 `send` 会替换原通知并重新弹出，适合显示最终结果。多个进程会更新同一条通知时，在第一次 `send` 时加 `--state`，较早发起的更新就不会覆盖较新的进度。

### 定时提醒

```powershell
herald send --id meeting --title "开会" --in 10m --icon reminder
herald send --id report --title "交周报" --at 2030-01-31T17:00
herald reschedule meeting --in 20m
herald list
herald cancel meeting
```

定时通知不能带进度条。到点时如果电脑已关机超过 5 分钟，通知会丢失。

### 图标

| 位置 | 设置方式 |
|---|---|
| 正文左侧的大图标 | `send --icon`，每条通知可以不同 |
| 顶部的小图标 | `setup --icon`，跟随通知身份 |

内置图标：`info`、`success`、`warning`、`error`、`progress`、`reminder`。也可以传图片路径，支持 `.svg`、`.png`、`.jpg` 和 `.ico`，请使用正方形图片。

### 多个通知身份

不同的 Agent 或用途可以显示各自的名称和图标：

```powershell
herald setup --source build --name "构建助手" --icon D:/icons/build.svg
herald send --source build --title "构建完成"
herald remove --source build
```

省略 `--source` 时使用 `agent`。

## 输出

每条命令输出一行 JSON：

```json
{"ok": true, "result": "sent", "id": "build-1", "source": "agent"}
```

| 退出码 | 含义 |
|---|---|
| `0` | 成功 |
| `1` | 失败，原因见 `error` 和 `message` |
| `2` | 参数错误 |

完整参数见 `herald <命令> --help`。

## 保存的数据

| 位置 | 内容 |
|---|---|
| `HKCU\Software\Classes\AppUserModelId\AgentHerald.*` | 通知身份的名称和图标 |
| `%LOCALAPPDATA%\agent-herald` | 图标副本，以及使用 `--state` 时的更新时间 |

不需要管理员权限，也没有后台进程。`herald remove --source <身份>` 会删除该身份的这些数据和全部通知。

## 参与贡献

开发方式、提交规范和发布流程见 [贡献指南](https://github.com/kyhalo/agent-herald/blob/main/CONTRIBUTING.md)。

## 许可证

[MIT](https://github.com/kyhalo/agent-herald/blob/main/LICENSE)
