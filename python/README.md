<img src="assets/icon.svg" width="64" height="64" alt="">

# 中文收件地址解析 · Python

以下命令均在本目录执行。从仓库根目录进入时，先运行 `cd python`。

从一条中文收件信息中提取省、市、区县、详细地址、联系人和手机号，同时识别座机、邮编和行政区划代码。运行时只需要 **Python 3.10+ 和 CPU**，无需安装第三方包、联网或配置显卡。模型权重和区划表已放在 `address_parser/data/`，可以直接使用。

## 立即使用

运行以下命令即可输出一行 JSON。加上 `--zh` 使用中文字段名。

```bash
python3 -m address_parser --zh '王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室'
```

```json
{
  "省": "广东省",
  "市": "深圳市",
  "区县": "南山区",
  "详细地址": "粤海街道科苑路15号A栋302室",
  "联系人": "王小明",
  "手机": "13800138000",
  "座机": "",
  "邮编": "",
  "行政区划代码": "440305"
}
```

**单文件部署**时，运行一次打包命令，然后只需将 `dist/address-parser.pyz` 复制到目标机器。已有该文件可以跳过打包。

```bash
python3 -m training.package
python3 dist/address-parser.pyz --zh '张三 13800138000 上海浦东新区世纪大道100号'
```

批量处理时，默认从标准输入逐行读入，每条输入对应一行 JSON，包括空行。跨多行的单条表单使用 `--multiline`。处理真实收件信息时，推荐用标准输入或 Python 接口，避免把个人信息留在命令历史中。

```bash
python3 dist/address-parser.pyz < addresses.txt > results.jsonl

python3 dist/address-parser.pyz --multiline --zh <<'END'
收件人：欧阳小雨
联系电话：+86 138-0013-8000
所在地区：浙江省 / 杭州市 / 西湖区
详细地址：文三路90号
END
```

## x86 和 ARM 可选加速

默认安装只需 Python 标准库。在批量解析或常驻服务中，可以额外安装 C++ 扩展。扩展负责地名候选查找、字符特征生成、权重累加和 Viterbi 解码。模型权重、区划表、`parse` 和 `parse_many` 接口都与纯 Python 版共用。

源码构建需要 CPython 3.10+、Python 开发头文件和支持 C++17 的编译器。

```bash
python3 -m pip install . ./native
python3 -m address_parser --show-backend
python3 -m address_parser --zh '张三 13800138000 上海浦东新区世纪大道100号'
```

离线安装时，把主包和与当前操作系统、CPU 架构、CPython 版本匹配的扩展 wheel 放到同一个目录，再执行以下命令。使用预编译包时不需要安装编译器或 pybind11。

```bash
python3 -m pip install --no-index --only-binary=:all: --find-links=dist \
  cn-address-parser==0.2.1 cn-address-parser-native==0.2.1
```

| 后端 | 自动选择条件 |
| --- | --- |
| `avx2` | 使用 GCC 或 Clang 构建的 x86 扩展，且 CPU 和操作系统支持 AVX2 |
| `neon` | ARM 扩展的编译目标支持 NEON，已在 Apple M4 上实测 |
| `generic` | 已安装兼容的扩展，专用指令集路径不可用 |
| `python` | 没有安装兼容扩展，或在禁用站点包的环境运行单文件版 |

可调用 `address_parser.get_backend()` 查询当前后端，`address_parser.available_backends()` 列出本机可用后端。默认值为 `auto`，也可以在启动进程前设置 `CN_ADDRESS_BACKEND` 固定后端。指定不可用的后端会明确报错。超出当前模型安全整数范围的长输入自动交给 Python 完整解析。详见[原生扩展说明](native/README.md)。

```bash
CN_ADDRESS_BACKEND=python python3 -m address_parser --show-backend
python3 -m unittest discover -v
python3 -m training.benchmark --compare --regions --count 10707
```

## Python 接口

可以从源码目录直接导入，也可以用 `python3 -m pip install .` 安装。离线环境可从构建好的 wheel 安装，命令为 `python3 -m pip install --no-index dist/cn_address_parser-0.2.1-py3-none-any.whl`。安装后提供 `cn-address` 命令。

```python
from address_parser import parse, parse_many

result = parse("收件人：林小雨 手机：13800138000 地址：海淀区上地十街10号")
print(result["city"], result["district"], result["detail"])  # 北京市 海淀区 上地十街10号

# parse_many 按原顺序返回迭代器，可以直接传入逐行读取的文件对象。
for item in parse_many(["北京朝阳区建国路1号", "朝阳区建国路1号"]):
    print(item["province"], item["district"])
```

结果为固定的九个字符串字段。缺失值用空字符串表示，数字字段也使用字符串，保留开头的零。

| 字段 | 含义与约定 |
| --- | --- |
| `province` | 省级名称，包括自治区、直辖市和特别行政区。 |
| `city` | 地级市、地区、盟或自治州。直辖市与省同名。省直辖县级单位没有地级市时留空。 |
| `district` | 区、县、旗、县级市或可识别的配送功能区。东莞等不设区县的城市留空。 |
| `detail` | 保留乡镇、街道、村、道路、楼栋和房号等剩余内容。统一常见全角字符并清理字段标签、分隔符和部分备注。 |
| `name` | 一位联系人，保留“王女士”等称谓，支持常见复姓、部分少数民族姓名和带标签的英文名。 |
| `mobile` | 大陆手机号去掉国家码和分隔符，支持 `138****5678` 和中文数字。兼容部分台湾及带国际区号的港澳号码。 |
| `landline` | 带区号的座机，例如 `010-12345678-601`。 |
| `postcode` | 带邮编标签或独立出现的六位数字。 |
| `adcode` | 已定位的最深一级六位区划代码。无法唯一定位、功能区和补充地名留空。 |

### 按年份查询行政区划代码

`get_region_codes(result, year=2025)` 按[年末区划表](address_parser/data/SOURCES.md#区划代码的版本)返回省、市、区县三级六位编码。可查询 1981 至 2025 年，超出范围抛出 `ValueError`，年份须为整数。

```python
from address_parser import get_region_codes, parse

result = parse("江苏南通崇川区幸福路1号")
print(get_region_codes(result, 2019))
# {'province_code': '320000', 'city_code': '320600', 'district_code': '320602'}
print(get_region_codes(result)["district_code"])  # 320613

# 已有规范全名时可以直接查表，省直辖县级单位可省略 city。
print(get_region_codes({"province": "海南省", "district": "通什市"}, 1988))
# {'province_code': '460000', 'city_code': '', 'district_code': '460001'}
```

查询只读取 `province`、`city`、`district`，不会改写原结果或重新解析详细地址。使用当年的规范全名逐级匹配，直辖市的省、市同名时返回同一个代码。无法确定的层级留空，例如“苏州工业园区”只返回江苏省和苏州市的代码。旧区划拆分或改隶后，需要按目标年份提供相应的地名和隶属关系。

### 适用边界

- 一条输入对应一位收件人、一个地址。多个同类号码优先选择有电话标签的号码，同等条件取首个。批量订单需要先分条。
- 解析器优先使用相互一致的上下级地名和街道线索。例如“海淀区”能补出北京，“朝阳区建国路1号”仅保留朝阳区，“朝阳区望京街道”可结合街道补出北京。
- 以 2025 年六位区划表为主，另收录部分曾用区名、开发区和港澳台地名。繁体输入只做常用字映射，省市区输出简体，联系人和详细地址尽量保留原字形。
- 适合收件文本，不验证地址是否存在、电话是否可用或能否投递。店名与姓名相似、缺少分隔的房号与电话号码、错别字和多地址混排都可能产生误判。无法识别的内容通常会保留在详细地址中。
- 推理过程不发起网络请求，也不记录输入。调用方应按收件信息的敏感程度保护输出和日志。

## 模型与训练数据

字符级线性链条件随机场（CRF）对省、市、区县、详细地址、姓名起止和其他内容进行序列标注。模型使用字形、上下文、姓名、地名及相邻区划的隶属关系。导出时对不完整的姓名标签序列施加负分。推理时用整数权重和 Viterbi 算法解码，再结合行政隶属关系消歧。手机号、座机与邮编由格式规则单独解析。

本次在 RTX 4090 上用 PyTorch 训练 100,000 条随机组合的标注序列，共 10 轮，随机种子为 `20261229`。其中 6,000 条专门覆盖商户、楼盘、投递点与姓名的边界，包含无联系人样本。训练序列以占位符表示电话和邮编。导出物为 gzip 压缩的整数 JSON 权重，约 85 KiB。推理过程无需 PyTorch 或 CUDA。

| Hugging Face 数据 | 用途 |
| --- | --- |
| [CheezOne 合成中文个人信息](https://huggingface.co/datasets/CheezOne/pii-synthetic-chinese-japanese-korean-english) | 从 40,000 条中文训练样本抽取 34,274 个去重合成姓名、160 个街道名。另取独立测试集的标注做无分隔符评测。 |
| [DeepParse 多国结构化地址](https://huggingface.co/datasets/deepparse/worldwide-addresses) | 从中国子集的中文记录抽取 2,109 个去重街道名，随机组合生成训练样本。 |
| [PandiChang 中国行政区划与地址标注](https://huggingface.co/datasets/PandiChang/china-address-divisions) | 只用于评测与分析地址拆分和规范化。 |
| [PII Bench ZH](https://huggingface.co/datasets/wan9yu/pii-bench-zh) | 只用于评测与分析正式文本和聊天文本中的联系人、手机和地址。 |

区划快照、数据作者、版本、许可与加工说明见 [数据与模型来源](address_parser/data/SOURCES.md)。原始数据集单独下载到 `.datasets/`，不会打进运行包。

## 复现与验证

只有重新训练才需要安装训练依赖。下载脚本使用 HTTPS，并校验固定版本文件的 SHA-256，支持通过 `HF_ENDPOINT` 指向可信镜像。

```bash
# 只运行本地测试与性能测试
python3 -S -m unittest discover -v
python3 -S -m training.benchmark --count 10000

# 下载外部评测数据，运行字段级比较
python3 -m training.fetch eval
python3 -m training.evaluate

# 可选，重训会更新 address_parser/data/crf.json.gz
python3 -m pip install '.[train]'
python3 -m training.fetch train
python3 -m training.evaluate_model
python3 -m training.train --device cuda
python3 -m training.package
```

训练也支持 `--device cpu`，用 `--output /path/to/crf.json.gz` 可以另存实验权重。使用 `--synthetic-only` 可跳过 Hugging Face 训练数据，仅用内置词表生成样本。安装 `build` 后，运行 `python3 -m build --wheel` 构建主包，运行 `python3 -m build --wheel native --outdir dist` 单独构建本机的加速包。

### 测试口径与结果

| 任务 | 全部指定字段匹配 | 比较方式 |
| --- | ---: | --- |
| PandiChang 地址拆分 | 2,789 / 2,789 | 省、市、区县、乡镇加详细地址逐字段匹配，姓名和手机应为空 |
| PandiChang 地址规范化 | 2,788 / 2,789 | 省市区及详细地址拼接后与目标字符串精确匹配，直辖市仅拼一次 |
| PII Bench ZH 正式文本 | 841 / 852 | 姓名、手机和重建的原文地址一致 |
| PII Bench ZH 聊天文本 | 255 / 255 | 同上，允许原文只写区名或区名简称和详细地址 |
| CheezOne 拼接测试 | 146 / 147 | 用测试集标注依次拼接市区、街道门牌、姓名、电话，检查市、区县、详细地址、姓名、手机、座机 |

逐条核对后，规范化组的 1 条差异来自全角与半角括号。正式文本的 11 条差异和拼接测试的 1 条差异均来自地名简称，解析器输出“管城回族区”，参考文本使用简称。表中保留了严格字符串比较的结果。

这些是模板和合成数据上的开发评测。区划和联系人评测的错误分析用于改进规则，评测样本未用于拟合 CRF。PII Bench ZH 只取恰好各含一个姓名、一个电话和一个地址的样本，未提供的上级区划不计分。CheezOne 的输入由测试标注重组，未直接解析原始信件。结果不能当作真实订单准确率。

本地回归还逐一检查 3,569 条规范区划路径、无第三方包的单文件运行方式和解码结果。安装扩展后，额外比较各可用后端的地名候选、标签、同分决策与超长记录回退。

### 模型和后处理的分项评测

运行 `python3 -m training.evaluate_model` 需要训练词库和 PyArrow。它使用固定种子 `20270102` 和原有生成器构造 50,000 条开发样本，不加入新增的 6% 困难样本。下表按出错的记录条数计，同一条可能在多列计错。

| 权重和解析规则 | 整串标签 | 区划标签 | 姓名范围 | 后处理后姓名或区划范围 |
| --- | ---: | ---: | ---: | ---: |
| 旧版（247e9de） | 784 | 750 | 43 | 2,787 |
| 本版 | 214 | 195 | 29 | 836 |

前三列直接检查模型解码输出，姓名范围按完整的 `BI*E` 片段计算。末列检查区划消歧与联系人筛选后的字符范围。这些样本与训练共用生成器和词库，使用电话、邮编和字段占位符，不检查原文预处理、区划补全和号码提取。不能据此推算真实订单准确率。

### CPU 性能（0.2.0 历史数据）

使用 `python3 -m training.benchmark --compare --regions --count 10707`，按 3,569 条区划路径生成带姓名、手机、门牌的合成地址，每轮遍历三次。每个后端在独立进程中运行，表中各项取五轮中位数。热调用按完整的 `parse()` 计时，不含导入、磁盘读写或 JSON 序列化。首次调用包含后端选择、加载模型和构建索引。

| 测试环境 | 后端 | 首次调用 | 热调用 P50 | 热调用 P95 | 条/秒 |
| --- | --- | ---: | ---: | ---: | ---: |
| i9-14900KF · Linux x86-64 | Python | 16.33 ms | 0.325 ms | 0.465 ms | 2,877 |
| 同上 | 通用 C++ | 24.00 ms | 0.067 ms | 0.106 ms | 13,399 |
| 同上 | AVX2 | 23.92 ms | 0.067 ms | 0.109 ms | 13,620 |
| Mac mini M4 · macOS ARM64 | Python | 9.39 ms | 0.174 ms | 0.232 ms | 5,494 |
| 同上 | 通用 C++ | 14.15 ms | 0.038 ms | 0.048 ms | 25,520 |
| 同上 | NEON | 14.10 ms | 0.038 ms | 0.048 ms | 25,389 |

两台机器均为单进程、单线程。x86 使用 CPython 3.11.5，绑定一个逻辑核。M4 使用原生 ARM64 的 CPython 3.11.15。提速主要来自原生匹配、特征提取与解码。专用指令集与通用 C++ 的端到端差异很小，未见稳定额外提升。首次加载有额外开销，批量解析时应复用进程。性能会受输入长度、系统负载和编译器影响。
