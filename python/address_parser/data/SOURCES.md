# 数据与模型来源

## 随包区划表

- `areas.txt` 来自 [yescallop/areacodes 的 2025 年数据](https://github.com/yescallop/areacodes/blob/325ae56384fd00cb7debd1889e6118449d11e66b/data/2025.txt)，保留原始六位代码和名称，使用 [CC0 1.0](https://github.com/yescallop/areacodes/blob/325ae56384fd00cb7debd1889e6118449d11e66b/LICENSE)。
- `region_codes.txt.gz` 来自同一项目的 [1981–2025 年末区划表](https://github.com/yescallop/areacodes/tree/325ae56384fd00cb7debd1889e6118449d11e66b/data)，同样使用 CC0 1.0。每行依次保存起始年、结束年（均含）、六位代码、上级代码和名称。省级的上级用 `-` 表示，区县没有对应地级条目时使用省级代码。连续年份中代码、上级和名称都相同的记录合并为一行。只在调用查表工具时加载。
- `extra.txt` 的港澳台地名整理自 [Chen-Yuanmeng/China-Administrative-Divisions](https://github.com/Chen-Yuanmeng/China-Administrative-Divisions/blob/a189d17addb29a568335df46c79f5a6a3c02d4f3/dist/HK-MO-TW.json)，数据使用 [CC0 1.0](https://github.com/Chen-Yuanmeng/China-Administrative-Divisions/blob/a189d17addb29a568335df46c79f5a6a3c02d4f3/LICENSE.md)。地名转为简体，规范了区名和县名，按省级、城市或地域、区的顺序分行排列。仅用于解析收件地址，未给这些补充地名分配行政区划代码。
- `delivery.txt` 从 [modood/Administrative-divisions-of-China 的 2023 年统计用区划数据](https://github.com/modood/Administrative-divisions-of-China/blob/c49d495b40ac73eb1a66f6eeae5f8fd10696f035/dist/areas.csv) 提取。该项目使用 [WTFPL 2.0](https://github.com/modood/Administrative-divisions-of-China/blob/c49d495b40ac73eb1a66f6eeae5f8fd10696f035/LICENSE)。只保留 2025 年代码表以外的六位条目，剔除同名占位，按省市归组。这些功能区和历史区名方便处理存量地址，`adcode` 留空。
- `towns.txt` 提取自 [Chen-Yuanmeng/China-Administrative-Divisions 的乡镇街道表](https://github.com/Chen-Yuanmeng/China-Administrative-Divisions/blob/a189d17addb29a568335df46c79f5a6a3c02d4f3/dist/streets.csv)，数据使用 [CC0 1.0](https://github.com/Chen-Yuanmeng/China-Administrative-Divisions/blob/a189d17addb29a568335df46c79f5a6a3c02d4f3/LICENSE.md)。收录重名区县所属的乡镇街道，以及名称容易与道路或区划后缀混淆的乡镇街道，用于判定边界和消歧。

区划表是离线快照，无法覆盖全部曾用名、功能区和后续调整。乡镇街道辅助表仅用于消歧，输出时仍归入详细地址。

## 区划代码的版本

解析结果的 `adcode` 采用 2025 年末快照。查表工具的年份指[每年 12 月 31 日的区划](https://github.com/yescallop/areacodes/blob/325ae56384fd00cb7debd1889e6118449d11e66b/README.md)。例如[重庆市 2025 年区划调整](https://mzj.cq.gov.cn/zwgk_218/zfxxgkml/tzgg/202512/t20251205_15215632.html)废止了渝北区代码 `500112`。查 2024 年仍能得到该代码，查 2025 年时只保留重庆市的代码。

- **省、地、县级**使用六位数字。GB/T 2260 [于 1980 年首次发布](https://unstats.un.org/UNSD/geoinfo/UNGEGN/docs/25th-gegn-docs/wp%20papers/wp45-item10-china.pdf#page=3)，历经 [1982、1984、1986、1988、1991、1995、1999、2002 年修订](https://www.bzxz.net/en/2b5fd96ca65349185.html)。现行 [GB/T 2260-2007](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=C9C488FD717AFDCD52157F41C3302C6D) 的[第 1 号修改单](https://std.sacinfo.org.cn/gnoc/queryInfo?id=76BED48B4F528D449E37EAB1351E06C2) 于 2017 年生效。
- **乡级**使用九位数字，见[《行政区划代码管理办法》](https://www.gov.cn/gongbao/2025/issue_12226/202508/content_7036972.html)和 [GB/T 10114-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=9B7102FB0564BAF69E77C0D4EDE9D5B3)。
- **统计用区划代码**为[十二位](https://www.stats.gov.cn/sj/tjbz/gjtjbz/202302/t20230213_1902741.html)，乡、村各占三位，还包括部分非行政建制的园区。国家统计局[自 2024 年 10 月起不再公开具体统计用码](https://www.stats.gov.cn/hd/lyzx/zxgk/202509/t20250903_1960996.html)。本工具只返回省、地、县级代码。

相关实现中，[cpca](https://github.com/DQinYuan/chinese_province_city_area_mapper/blob/9bdfd6e8694b44ca3de0730bd9122c6df5916133/cpca/__init__.py#L46-L104) 可用 `umap` 为重名区县指定代码，[lcn](https://github.com/caijf/lcn/blob/caa859cdce009a4afc72fde0141a0edad7ed26dc/src/index.ts#L425-L444) 按区县全名和市码查询，[cnloc](https://github.com/maobin-xu/cnloc) 支持按年份解析并返回三级代码。本项目使用随包数据独立查表，无需安装这些库。

重建索引时，将上述固定提交的 `data/` 目录作为参数，在本仓库根目录运行 `python3 tools/build_region_codes.py /path/to/areacodes/data`。脚本校验全部年表的 SHA-256 和 2025 年表与 `areas.txt` 的一致性。

## 解析词表

`lexicon.json` 从本项目原有的 Python 规则中整理而来，包含单姓、复姓、称谓、地址单位、场所后缀、常用繁简字对照和特殊区划简称。Python 和 .NET 使用同一份词表。`surnames` 的顺序会影响合成训练样本，`traditional` 与 `simplified` 按字符位置一一对应。

## 模型训练

随包的 `crf.json.gz` 是字符级条件随机场的量化权重。训练代码将区划表与随机生成的门牌、楼栋、姓名和字段顺序组合为 100,000 条带标签序列，并从以下来源增加词汇多样性。其中 94,000 条为常规组合，另 6,000 条用于区分商户、楼盘、投递点与联系人，包含省略姓名或电话的输入。电话和邮编在训练期间用占位符表示。相邻地名的上下级关系来自随包区划表，导出权重时对不完整的姓名标签序列施加负分。

- [CheezOne, Synthetic PII dataset](https://huggingface.co/datasets/CheezOne/pii-synthetic-chinese-japanese-korean-english/tree/6aaac27b845637b231b5025b7869d1464aa6ea02)，[Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0)。从 `train_rule_zh.jsonl` 的合成标注中抽取并去重，得到 34,274 个姓名和 160 个街道名。
- [Marouane Yassine 与 David Beauchemin, Structured Multinational Address Data, 2026](https://huggingface.co/datasets/deepparse/worldwide-addresses/tree/aa0c4ad133ae7fcd53e98f86aad8909edd3e6d5f)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。该数据集整理自 [libpostal](https://github.com/openvenues/libpostal)。从 `cn/chunk-0.parquet` 保留标为中文的记录，拼接、筛选并去重 `StreetName` 字段，得到 2,109 个街道名。

## 开发评测

[PandiChang/china-address-divisions](https://huggingface.co/datasets/PandiChang/china-address-divisions)、[wan9yu/pii-bench-zh](https://huggingface.co/datasets/wan9yu/pii-bench-zh) 和 CheezOne 的 `test_rule_zh.jsonl` 用于评测。前两组的错误分析也用于改进解析规则。以上评测样本均未输入 CRF 训练。所有 Hugging Face 原始文件均不随离线包分发，项目中的下载脚本固定了版本和 SHA-256 校验值。
