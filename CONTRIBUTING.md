# 贡献指南

简体中文 | [English](CONTRIBUTING.en.md)

## 开发

需要 Windows 和 [uv](https://docs.astral.sh/uv/)，Python 由 uv 自动准备。

```powershell
uv run herald --help
uv run pytest               # 单元测试，不弹通知，也不改注册表
uv run pytest -m windows    # 真实环境测试：会弹出通知，并临时登记测试身份
```

Windows 对没有生效的操作也可能返回成功，所以涉及通知的改动，请运行真实环境测试并查看实际弹窗。流水线中只运行单元测试。

## 分支

- `main`：Python 版。
- `rust`：Rust 版。两个分支不互相合并，命令、参数和 JSON 输出保持一致。

## 提交与 PR

- 提交说明和 PR 标题遵循 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/)：`类型(可选范围): 说明`。可用类型：`feat`、`fix`、`docs`、`style`、`refactor`、`perf`、`test`、`build`、`ci`、`chore`、`revert`。
- 说明用中文或英文均可，结尾不加句号，整个标题不超过 72 个字符。
- PR 模板默认为英文；要用中文模板，在创建 PR 的网址末尾加上 `?expand=1&template=zh.md`，网址中已有 `?` 时改为 `&template=zh.md`。
- PR 以 squash 方式合并，标题会成为 `main` 上的提交说明，格式由流水线检查。
- 一个 PR 只做一件事，新行为要有测试。
- 中英文文档（`*.md` 与 `*.en.md`）一起更新。命令或参数变化时，同步更新 `README.md`、`README.en.md`、`skills/herald/SKILL.md` 和 `docs`。
- 不要包含真实令牌、内部地址或个人路径，测试和截图中也不行。示例请用 `example.com`。

## 报告安全问题

请不要为漏洞公开提 issue，改用本仓库的 GitHub 私密漏洞报告功能。

## 发布

由维护者执行：

1. 运行 `uv version x.y.z` 更新版本号，提交标题为 `chore(release): x.y.z` 的 PR 并合并。
2. 给合并后的提交打标签并推送：

   ```powershell
   git tag -s vx.y.z -m "vx.y.z"
   git push origin vx.y.z
   ```

发布流水线会运行测试，检查标签与版本号一致，通过可信发布上传到 PyPI（仓库中不保存令牌），并创建带安装包和自动说明的 GitHub Release。预发布版使用 `v0.2.0rc1` 这样的标签。
