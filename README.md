<img src="python/assets/icon.svg" width="64" height="64" alt="">

# 中文收件地址解析

从一条中文收件信息中提取省、市、区县、详细地址、联系人、手机、座机、邮编和行政区划代码。Python 和 .NET 共用同一份字符级 CRF 模型、区划数据和词表。浏览器通过 WebAssembly 复用 C# 核心。三种运行环境均可离线解析。

| 实现 | 运行环境 | 接口与部署 |
| --- | --- | --- |
| [Python](python/README.md) | Python 3.10+，标准库即可 | `parse`、`parse_many`、`get_region_codes`，支持 wheel、单文件 pyz 和可选的 [C++ 加速扩展](python/native/README.md) |
| [.NET](dotnet/README.md) | .NET Core 3.1、.NET 6、8、10 | `AddressParser.Parse`、`AddressParser.ParseMany`、`GetRegionCodes`，纯 C#，提供 [NuGet 包](https://www.nuget.org/packages/CnAddressParser)，.NET 8 和 10 支持 NativeAOT |
| [WebAssembly](wasm/README.md) | 支持 WebAssembly 和 ES 模块的浏览器 | `init`、`parse`、`parseMany`、`getRegionCodes`，提供 TypeScript 声明、Web Worker 和 npm 包 |

## 快速开始

以下命令从仓库根目录运行，任选一种即可。构建 .NET 命令行示例需要 .NET 10 SDK。

```bash
(cd python && python3 -m address_parser --zh '王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室')

dotnet run -c Release --project dotnet/samples/CnAddressParser.Cli -- --zh '王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室'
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

默认使用英文字段名 `province`、`city`、`district`、`detail`、`name`、`mobile`、`landline`、`postcode`、`adcode`。所有值均为字符串，缺失或无法确定的字段留空。单独的“朝阳区”不会补出省市，“朝阳区望京街道”可根据街道定位到北京。

两个命令行都支持逐行读取标准输入，每条记录输出一行 JSON，空行也保留。用 `--multiline` 将整份多行表单当作一条记录。真实收件信息建议通过标准输入或库接口传入，避免留在命令历史中。

浏览器示例需要 .NET 10 SDK、`wasm-tools` 工作负载和 npm。构建后打开 [本地示例](http://127.0.0.1:8000/examples/)，可试用多行表单和逐行批量解析。详见 [WebAssembly 接入说明](wasm/README.md)。

```bash
dotnet workload install wasm-tools
npm --prefix wasm run build
python3 -m http.server 8000 --bind 127.0.0.1 --directory wasm
```

## 按年份查询行政区划代码

解析结果中的 `adcode` 仍按 2025 年表给出最深一级编码。需要分别获取省、市、区县的六位编码时，可将解析结果传给查表工具。三端共用 [1981–2025 年的 45 份年末快照](python/address_parser/data/SOURCES.md#区划代码的版本)，默认查 2025 年。

```python
from address_parser import get_region_codes, parse

result = parse("江苏省南通市崇川区幸福路1号")
print(get_region_codes(result, 2019))
# {'province_code': '320000', 'city_code': '320600', 'district_code': '320602'}
print(get_region_codes(result, 2020)["district_code"])  # 320613
print(result["adcode"])  # 320613，原解析结果不变
```

工具按规范全名逐级匹配。重名未消歧、隶属关系不符或当年没有编码的层级留空，已确定的上级仍会返回。直辖市的省、市代码相同，省直辖县级单位的市代码留空。指定年份只影响查表，旧地名未被解析出来时可直接传入当年的省、市、区县全名。示例见 [Python](python/README.md#按年份查询行政区划代码)、[.NET](dotnet/README.md#按年份查询行政区划代码) 和 [WebAssembly](wasm/README.md#按年份查询行政区划代码)。

## 仓库结构

```text
python/
  address_parser/          Python 库和命令行
    data/                  各端共用的模型、区划和词表
  native/                  可选的 CPython 加速扩展
  training/                数据获取、训练、评测和单文件打包
  tests/                   Python 回归测试
dotnet/
  src/CnAddressParser/     .NET Core 3.1 / .NET 6 / 8 / 10 核心库
  samples/CnAddressParser.Cli/
  tests/CnAddressParser.Tests/
  tests/CnAddressParser.CompatibilityTests/
wasm/
  src/                     浏览器端 .NET 导出接口
  js/                      JavaScript、TypeScript 声明和 Web Worker
  examples/                静态示例页
  tests/                   浏览器测试和 Python 对照
tools/
  check_parity.py          Python 和 .NET 的逐字段比较
  build_region_codes.py    从历年区划表重建编码索引
```

原 Python 项目的源码、测试、打包和训练命令现在都在 `python/` 下执行。包名和 Python 导入方式保持不变。从仓库根目录安装可用 `python3 -m pip install ./python`，需要原生加速时追加 `./python/native`。

共用资源在 [python/address_parser/data/](python/address_parser/data/) 中只保存一份，Python 打包时直接收录，.NET 构建时嵌入程序集。更新资源后需重新构建发布包。详见[数据与模型来源](python/address_parser/data/SOURCES.md)和 [Python 训练与评测说明](python/README.md#复现与验证)。

## 测试和跨语言验证

```bash
(cd python && python3 -m unittest discover -v)
dotnet test --solution dotnet/CnAddressParser.slnx -c Release
python3 -S tools/check_parity.py
```

解决方案测试需要 .NET 8 和 10 运行时。[兼容性测试](dotnet/README.md#兼容性测试)使用打包后的 NuGet 包，在 .NET Core 3.1 和 .NET 6 上运行同一套用例。

对照脚本会构建 .NET 命令行，使用纯 Python 结果逐字段检查 3,569 条区划路径的全称和简称、随机生成的收件信息、空行、Unicode 字符及多行表单。默认无需下载评测数据。浏览器端的主线程和 Worker 使用同一组离线样本，运行方法见 [WebAssembly 测试](wasm/README.md#测试)。

如需覆盖额外的五组公开评测样本，在仓库根目录运行以下命令。对照检查衡量两个实现是否一致，字段准确率和评测边界见 [Python 评测说明](python/README.md#测试口径与结果)。

```bash
(cd python && python3 -m training.fetch eval)
python3 -S tools/check_parity.py --eval
```

也可以指定 `--cli /path/to/cn-address` 检查已经发布的独立可执行文件。
