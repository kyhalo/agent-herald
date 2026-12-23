<!-- 标题须符合 Conventional Commits，例如：fix(icons): 修复小图标模糊 -->

## 改了什么，为什么

<!-- 说明改动和要解决的问题；有相关 issue 请附上链接。 -->

## 如何验证

<!-- 新增或修改的测试，以及手动检查的内容（Windows 版本、显示缩放比例）。 -->

## 检查清单

- [ ] `uv run pytest` 通过
- [ ] 涉及通知效果时，已在本机运行 `uv run pytest -m windows` 并查看实际弹窗
- [ ] 新行为有测试覆盖
- [ ] 命令或参数变化时，已同步更新 `README.md`、`README.en.md`、`skills/herald/SKILL.md` 和 `docs`
- [ ] 代码、测试、日志和截图中没有令牌、内部地址或个人路径
