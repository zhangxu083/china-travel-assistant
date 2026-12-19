# China Travel Assistant

中国旅行助手。告诉助手你要去哪儿、有几天、和谁同行，它会按同一区域安排景点，给出交通、休息、预算和约满或下雨时的备选。

目前收录 125 张路线卡，涵盖城市周末游、景区游览和多城旅行。欢迎提交最新攻略、补充目的地或分享更顺路的安排。

```bash
npx skills add zhangxu083/china-travel-assistant --skill china-travel-assistant
```

[查看目的地索引](skills/china-travel-assistant/references/index.md) · [查官方信息入口](skills/china-travel-assistant/references/official-sources.md) · [试读杭州三天两晚](examples/hangzhou-three-days.md) · [参与共创](CONTRIBUTING.md)

## 怎么用

安装时选择你使用的助手。在新对话里直接提出旅游问题，也可以在 Codex 中用 `$china-travel-assistant` 指定技能。

- 杭州三天两晚，两人同行，人均 900 元，不含往返高铁。第一天下午到，第三天下午走，想逛西湖和运河。
- 周五到西安，周日傍晚走。带两位长辈，想少走路，帮我选住宿区域和每天的重点。
- 我已经排好了行程。第二天原定坐船，如果停航，附近有哪些可替换的安排？

可在提示词里加 `culture=cn` 或 `culture=international`。省略或留空时默认用 `cn`，英文提问也一样。直接说“国际游客模式”也可以。按需写明同行者的语言、证件类型、支付、餐饮或无障碍需求。

- `culture=cn 杭州三天两晚，带父母，想少走路。`
- `culture=international 杭州三天两晚，没有中国大陆手机号，需要英文沟通提示。`

两种模式都按出行日期联网查公开的官方信息，标注适用日期、来源和本次核验日期。需要预约时，打开回复提供的官方入口自行办理。假期公告未发布或现有公告未覆盖到访日时，把对应安排标为“待核验”，并给出复查时机和备选。

想手动安装时，克隆仓库或下载源码，把整个 [`skills/china-travel-assistant`](skills/china-travel-assistant) 目录复制到助手的技能目录。在 Codex 中，当前项目用 `.agents/skills/`，个人全局用 `~/.agents/skills/`。保留目录内的 `references/` 和 `agents/`，然后开启新对话。

## 一起更新攻略

一条最新的预约规则、一段更顺路的走法，或一个雨天还能去的地方，都可以让下一位旅行者少走弯路。

- [报告攻略过期](https://github.com/zhangxu083/china-travel-assistant/issues/new?template=guide-update.yml)，附适用日期和可公开查看的来源。
- [建议更好的路线](https://github.com/zhangxu083/china-travel-assistant/issues/new?template=route-improvement.yml)，说明适合谁、怎么走和原路线哪里费时。
- [提交 Pull Request](https://github.com/zhangxu083/china-travel-assistant/compare)，直接修改路线卡或补充目的地。[查看贡献指南](CONTRIBUTING.md)

本地检查命令和入口维护方法见[贡献指南](CONTRIBUTING.md#运行离线检查)。

## v0.3.0

- 增加官方信息入口目录，按到访日核对临时调整和假期公告。
- 在推送和 Pull Request 时运行离线仓库检查与回归测试。

路线卡以 2025 年 4 月收录的资料为起点重新整理。预约、票价、班次和准入规则需要按出行日期核验。仓库内容采用 [MIT-0](LICENSE)。
