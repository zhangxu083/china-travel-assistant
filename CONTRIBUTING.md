# 为 China Travel Assistant 贡献攻略

## 更新一处信息

[提交攻略更新](https://github.com/zhangxu083/china-travel-assistant/issues/new?template=guide-update.yml)，填城市、地点、原内容和建议改法。涉及开放、票价、预约、班次、交通管制或证件要求时，附运营方、管理方或主管部门的公开链接，注明信息适用日期和你查到它的日期。亲历经验可以补充现场情况，写明到访日期和时段。

如果暂时找不到官方依据，可以把该项标成“待核验”，并留下要查询的官方入口。这样其他人可以接着查。

## 改善一条路线

[提交路线建议](https://github.com/zhangxu083/china-travel-assistant/issues/new?template=route-improvement.yml)。写出适合的天数和人群、进出站或住宿区域、调整前后的顺序，以及省下的折返或等待。有渡轮、末班车、预约或长距离步行时，也写出受影响时能换成什么。

## 直接修改文件

1. 在[目的地索引](skills/china-travel-assistant/references/index.md)找到对应路线卡。先修改现有卡片。新目的地需要加卡时，也更新索引。
2. 用自己的话写路线和体验，标注来源、适用日期和核验日期。区分报价与估算，注明按人还是按房、按车计价。
3. 在仓库根目录运行 `python3 tools/check.py`，核对链接、索引和常见隐私内容。发现问题时，命令会列出位置并以非零状态退出。
4. 核对行程顺序。修改技能行为后，按[行为检查用例](examples/behavior-checks.md)复核，再[提交 Pull Request](https://github.com/zhangxu083/china-travel-assistant/compare)。在描述里写清修改地点、适用人群和核验结果。

只提交你有权按 [MIT-0](LICENSE) 发布的文字。第三方攻略、PDF、照片、地图和截图可以用公开来源链接指向原处。发布前移除身份证件、联系方式、订单号、二维码和其他个人信息。
