---
name: herald
description: 通过 herald 命令向用户发布 Windows 桌面通知（Toast），支持立即发布、定时提醒和实时更新进度条。当用户要求通知、提醒、完成后告诉我、定时提醒、显示进度时使用；不要自行编写 Toast 代码。
---

# herald

用 `herald` 命令发布通知。`hrd` 是它的缩写，两者用法相同。每条命令输出一行 JSON：`ok` 为 `true` 表示成功；失败时看 `error` 和 `message`。

## 何时使用

- 用户要求通知或提醒。
- 用户要求在长任务期间显示进度，或在完成后告知。

不要为普通的中间步骤发通知。通知里不要包含密码、令牌等敏感信息。

## 立即发布

```
herald send --title "构建完成" --body "用时 3 分钟" --icon success
```

标题写结果，正文写一两句关键信息。

## 实时进度

```
herald send --id build-1 --title "正在构建" --progress 0 --status "准备中" --icon progress
herald update build-1 --progress 0.6 --status "正在编译"
herald send --id build-1 --title "构建完成" --body "用时 3 分钟" --icon success
```

- `--progress` 取 0 到 1；无法估计时用 `indeterminate`。
- 右侧默认显示百分比，可用 `--progress-text "15/26"` 替换。
- `update` 静默更新，不会再次弹出；只需提交有变化的字段。
- 任务结束时，无论成功还是失败，都用同一 ID 再次 `send`，替换掉进度条并提醒用户。
- 多个进程会更新同一条通知时，在第一次 `send` 时加 `--state`。之后较早发起的更新会返回 `stale`，不用重试。

## 定时提醒

```
herald send --id meeting --title "开会" --in 10m --icon reminder
herald send --id report --title "交周报" --at 2030-01-31T17:00
herald reschedule meeting --in 20m
herald list
herald cancel meeting
```

- `--in` 支持 `s`、`m`、`h`、`d`；`--at` 默认使用本地时区。
- 定时通知不能带进度条。到点时若关机超过 5 分钟，通知会丢失。
- 已弹出的通知不能 `reschedule`，用同一 ID 重新 `send`。

## 图标

`send` 和 `reschedule` 用 `--icon` 设置正文左侧的大图标，优先使用内置图标：

| 名称 | 用于 |
|---|---|
| `info` | 一般信息 |
| `success` | 任务成功 |
| `warning` | 需要注意，但任务未失败 |
| `error` | 任务失败 |
| `progress` | 正在进行 |
| `reminder` | 定时提醒 |

`update` 不能更换图标，任务结束时在 `send` 中指定新图标。

### 自定义图标

内置图标都不合适时，可以传图片路径，支持 `.svg`、`.png`、`.jpg`、`.ico`。

- **形状**：使用正方形图片，长方形会被裁切。
- **尺寸**：位图建议 256×256，背景透明。

需要自己绘制时用 SVG，并与内置图标保持同一风格：纯色实心圆，加一个白色的简单符号。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
  <circle cx="12" cy="12" r="11" fill="#2563EB"/>
  <path d="M12 16.5V7.5M8 11.5L12 7.5L16 11.5" fill="none" stroke="#fff"
        stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
```

- 保留画布和圆形，只替换颜色和符号。
- 符号画在 7 到 17 的范围内，线宽 2，圆角端点。
- 只用一种底色，选中等偏深的颜色，保证白色符号清晰。
- 不用文字、渐变、阴影和外部图片，缩小后会看不清或无法显示。

### 应用名和顶部小图标

它们属于通知身份，图片要求同上，优先用 SVG，小尺寸下更清晰。只在用户要求时修改：

```
herald setup --source build --name "构建助手" --icon D:/icons/build.svg
herald send --source build --title "构建完成" --icon success
```

`setup` 省略 `--icon` 会保留已有图标，`--icon default` 恢复默认图标。

## 失败处理

| `error` | 处理 |
|---|---|
| `source_not_registered` | 运行 `herald setup --source agent --name "AI Agent"`，然后重试一次 |
| `not_found` | 通知已被关闭或已弹出。中途的进度更新可忽略；最终结果用 `send` 发布 |
| `no_progress` | 该通知没有进度条，改用 `send` |
| `icon_not_found`、`icon_unsupported` | 改用内置图标 |
| `disabled` | 用户关闭了通知，告诉用户，不要重试 |
| `usage` | 按 `message` 修正参数，或查看 `herald <命令> --help` |

找不到 `herald` 命令时，告诉用户需要先安装本工具，不要改用自己编写的通知代码。通知失败不应中断主要任务。
