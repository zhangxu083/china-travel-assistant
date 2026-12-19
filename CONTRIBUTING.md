# 为 China Travel Assistant 贡献攻略

## 更新一处信息

[提交攻略更新](https://github.com/zhangxu083/china-travel-assistant/issues/new?template=guide-update.yml)，填城市、地点、原内容和建议改法。涉及开放、票价、预约、班次、交通管制或证件要求时，附运营方、管理方或主管部门的公开链接，注明信息适用日期和你查到它的日期。亲历经验可以补充现场情况，写明到访日期和时段。

如果暂时找不到官方依据，可以把该项标成“待核验”，并留下要查询的官方入口。这样其他人可以接着查。

## 改善一条路线

[提交路线建议](https://github.com/zhangxu083/china-travel-assistant/issues/new?template=route-improvement.yml)。写出适合的天数和人群、进出站或住宿区域、调整前后的顺序，以及省下的折返或等待。有渡轮、末班车、预约或长距离步行时，也写出受影响时能换成什么。

## 直接修改文件

1. 在[目的地索引](skills/china-travel-assistant/references/index.md)找到对应路线卡。先修改现有卡片。新目的地需要加卡时，也更新索引。
2. 用自己的话写路线和体验，标注来源、适用日期和核验日期。区分报价与估算，注明按人还是按房、按车计价。
3. [运行离线检查](#运行离线检查)，核对元数据、链接、索引、路线卡、官方入口和常见隐私内容。
4. 核对行程顺序。修改技能行为后，按[行为检查用例](examples/behavior-checks.md)复核，再[提交 Pull Request](https://github.com/zhangxu083/china-travel-assistant/compare)。在描述里写清修改地点、适用人群和核验结果。

只提交你有权按 [MIT-0](LICENSE) 发布的文字。第三方攻略、PDF、照片、地图和截图可以用公开来源链接指向原处。发布前移除身份证件、联系方式、订单号、二维码和其他个人信息。

## 维护官方信息入口

修改[官方信息入口](skills/china-travel-assistant/references/official-sources.md)时，每项放一条 HTTPS 链接。先打开页面，核对发布机构和适用范围，再以北京时间填入 `YYYY-MM-DD` 格式的入口检查日。若新入口替代旧入口，改原行，并检查路线卡和示例是否仍指向目录。

## 运行离线检查

在仓库根目录执行。用 Python 3.9 或更新版本，在仓库外建虚拟环境。安装依赖后，检查和测试离线运行。

```bash
python3 -m venv ../china-travel-check-env
source ../china-travel-check-env/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 tools/check.py
python3 -B -m unittest discover -s tests -v
```

仓库检查列出 Markdown、索引内的路线卡和官方入口数量。发现问题时，命令以非零状态退出。测试结尾应有运行用例数和 `OK`。这些命令检查仓库文件。助手实际怎样联网和答复，用[行为检查用例](examples/behavior-checks.md)复核。

用 `python3 tools/check.py --as-of 2026-12-19` 查看入口维护报告。把日期换成你要检查的基准日。超过 90 天的入口检查日会列为逾期，晚于基准日的记录会单独列出。GitHub Actions 在推送和 Pull Request 时以北京时间当天为基准输出同一份报告。逾期和未来日期提示本身不会使检查以非零状态退出。
