# CnAddressParser

纯 C# 的中文收件地址解析库，支持 **.NET Core 3.1、.NET 6、.NET 8 和 .NET 10**。字符级 CRF 模型、行政区划表和词表内嵌在程序集中，无第三方运行时依赖。解析只用 CPU，无需安装 Python、原生扩展或模型服务。

## 使用

在应用的项目目录中安装 [NuGet 包](https://www.nuget.org/packages/CnAddressParser)。

```bash
dotnet add package CnAddressParser --version 0.3.0
```

从 0.2.1 起，同一个包提供 `netcoreapp3.1`、`net6.0`、`net8.0` 和 `net10.0` 程序集。NuGet 会按应用的目标框架自动选择。已有的 .NET Core 3.1 和 .NET 6 应用可以继续用原来的 SDK，无需修改 `TargetFramework`。这两个运行时均已[结束微软官方支持](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)，新项目建议使用 .NET 10。

0.3.0 新增 [`GetRegionCodes(year)`](#按年份查询行政区划代码)，支持按 1981 至 2025 年的年末区划表查询省、市、区县三级代码。历史索引在首次查表时加载，原有解析结果保持不变。

0.2.3 减少了区划匹配的内存分配，解析结果与 0.2.2 一致。

0.2.2 更新了内嵌 CRF 权重和联系人筛选规则。模型结合相邻地名的隶属关系识别简称，解析器改进了无电话姓名、签收标记和商户名称的处理。

首次调用会加载内嵌数据，后续调用共享只读索引和权重，支持并发。下面的控制台示例兼容 C# 8。

```csharp
using System;
using CnAddressParser;

class Program
{
    static void Main()
    {
        AddressResult result = AddressParser.Parse(
            "王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室");
        Console.WriteLine($"{result.Province} {result.City} {result.District} {result.AdCode}");
        // 广东省 深圳市 南山区 440305
        Console.WriteLine($"{result.Detail} {result.Name} {result.Mobile}");
        // 粤海街道科苑路15号A栋302室 王小明 13800138000

        var records = new[] { "上海浦东新区世纪大道100号", "海淀区上地十街10号" };
        foreach (var item in AddressParser.ParseMany(records))
            Console.WriteLine($"{item.City} {item.District} {item.Detail}");
    }
}
```

`Parse` 接受单条文本或一份多行表单。`ParseMany` 可直接接收 `File.ReadLines("addresses.txt")`，按输入顺序惰性返回结果，空行也对应一条结果。传入 `null` 会抛出 `ArgumentNullException`。九个字段均为字符串，缺失值为空字符串，号码和代码保留前导零。

| C# 属性 | JSON 字段 | 说明 |
| --- | --- | --- |
| `Province` | `province` | 省、自治区、直辖市或特别行政区 |
| `City` | `city` | 市、地区、盟或自治州。直辖市与省同名 |
| `District` | `district` | 区县、旗、县级市或配送功能区 |
| `Detail` | `detail` | 乡镇、街道、门牌、楼栋和房号等 |
| `Name` | `name` | 一位联系人，保留常见称谓 |
| `Mobile` | `mobile` | 手机号码，可含掩码 |
| `Landline` | `landline` | 带区号和可选分机的座机 |
| `Postcode` | `postcode` | 六位邮编 |
| `AdCode` | `adcode` | 可唯一定位的最深一级区划代码 |

“朝阳区建国路1号”只能确定区名，省、市和代码留空。“朝阳区望京街道”能根据街道补出北京市。配送功能区和补充地名不分配代码。繁体输入只做常用字映射，姓名和详细地址尽量保留原字形。请先把多笔订单拆成独立记录，解析结果不能用于验证地址存在或号码有效。

## 按年份查询行政区划代码

调用 `result.GetRegionCodes(year)` 或 `AddressParser.GetRegionCodes(result, year)` 查询 1981 至 2025 年的年末区划表。省略年份时查 2025 年，超出范围抛出 `ArgumentOutOfRangeException`。

```csharp
var result = AddressParser.Parse("江苏南通崇川区幸福路1号");
RegionCodes codes = result.GetRegionCodes(2019);
Console.WriteLine($"{codes.ProvinceCode} {codes.CityCode} {codes.DistrictCode}");
// 320000 320600 320602
Console.WriteLine(result.GetRegionCodes().DistrictCode); // 320613

// 也可以直接提供当年的规范全名。
var former = new AddressResult("海南省", "", "通什市");
Console.WriteLine(former.GetRegionCodes(1988).DistrictCode); // 460001
```

查询只按省、市、区县的全名和当年隶属关系匹配，不修改 `AdCode`，也不重新解析详细地址。直辖市的省、市同名时复用省级代码，省直辖县级单位的市代码留空。未匹配的层级返回空字符串，已匹配的上级仍会返回。JSON 字段为 `province_code`、`city_code` 和 `district_code`。

## 从源码构建

以下命令在仓库的 `dotnet/` 目录执行。从源码构建使用 .NET 10 SDK，运行解决方案测试还需 .NET 8 运行时。首次还原构建和测试工具需要可用的 NuGet 源或本地缓存。

```bash
dotnet build -c Release
dotnet test -c Release
DOTNET_EnableHWIntrinsic=0 dotnet test -c Release --no-build
dotnet pack src/CnAddressParser -c Release -o artifacts/packages
```

使用 .NET 10 SDK 的应用可以直接引用源码项目。使用较早 SDK 的应用请从上一步生成的目录安装 NuGet 包。将下面的路径换成本地仓库的绝对路径，在应用项目目录任选一条运行。

```bash
dotnet add reference /path/to/address-parser/dotnet/src/CnAddressParser/CnAddressParser.csproj
dotnet add package CnAddressParser --version 0.3.0 --source /path/to/address-parser/dotnet/artifacts/packages
```

### 兼容性测试

安装 .NET Core 3.1 和 .NET 6 运行时后，在仓库的 `dotnet/` 目录执行。这个项目通过 NuGet 引用上一步的包，复用解决方案中的解析和模型测试。旧框架使用 VSTest 单独运行。

```bash
project=tests/CnAddressParser.CompatibilityTests
dotnet build "$project" -c Release
for tfm in netcoreapp3.1 net6.0; do
  tests="$project/bin/Release/$tfm/CnAddressParser.Tests.dll"
  dotnet vstest "$tests" -- RunConfiguration.TreatNoTestsAsError=true
  COMPlus_EnableHWIntrinsic=0 COMPlus_ReadyToRun=0 dotnet vstest "$tests" -- RunConfiguration.TreatNoTestsAsError=true
done
```

## 命令行和 NativeAOT

示例程序面向 .NET 10，每个地址参数输出一行 JSON。省略地址时逐行读取标准输入，`--multiline` 将全部标准输入合并成一条记录，`--zh` 切换到中文字段名。`--show-backend` 输出 `managed`。从文件或管道读取时会缓冲输出以提高批量速度，需要逐条实时输出时加 `--line-buffered`。

```bash
dotnet run -c Release --project samples/CnAddressParser.Cli -- --zh '李娜 13800138000 深圳市南山区科苑路8号'
dotnet run -c Release --no-build --project samples/CnAddressParser.Cli < addresses.txt > results.jsonl

dotnet run -c Release --no-build --project samples/CnAddressParser.Cli -- --multiline --zh <<'END'
收件人：欧阳小雨
联系电话：+86 138-0013-8000
所在地区：浙江省 / 杭州市 / 西湖区
详细地址：文三路90号
END
```

安装目标平台的 NativeAOT 编译工具后，可以发布独立可执行文件。以下为 Linux x64 示例，部署时只需复制 `artifacts/linux-x64/cn-address`，目标机器无需安装 .NET 运行时。

```bash
dotnet publish samples/CnAddressParser.Cli -c Release -r linux-x64 -p:PublishAot=true -o artifacts/linux-x64
./artifacts/linux-x64/cn-address --zh '上海浦东新区世纪大道100号 张三 13800138000'
```

## 实现与数据

解析器先识别字段标签、号码和邮编，再查找完整地名与简称。CRF 使用八个标签。.NET 8 和 10 使用 `Vector256<int>` 并行累加特征并执行 Viterbi 解码。.NET Core 3.1 和 .NET 6 在支持 AVX2 的 CPU 上加速特征累加，使用标量解码。各版本每步扣除所有路径共有的基准分，同分保留最早的候选。最后结合行政隶属关系、乡镇线索和联系人边界输出结果。

构建时从仓库的 `python/address_parser/data/` 读取共用资源，无需执行 Python。更新词表、区划或重新训练后，请重新构建并在仓库根目录运行 `python3 -S tools/check_parity.py`。数据和模型出处见包中的 `SOURCES.md` 及[仓库说明](https://github.com/whynpc9/address-parser/blob/main/python/address_parser/data/SOURCES.md)。
