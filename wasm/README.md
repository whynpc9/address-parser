# cn-address-parser

在浏览器中解析中文收件信息。WebAssembly 复用 C# 核心，模型和区划表随包加载。用户设备无需安装 .NET 或 Python。加载完成后，解析过程不需要网络，也不会向服务器发送收件信息。

## 本地运行

以下命令在仓库的 `wasm/` 目录执行。构建需要 .NET 10 SDK、Node.js 20+ 和 npm，首次还原需要 NuGet 源或本地缓存。默认使用 AOT 编译，需先安装一次 `wasm-tools` 工作负载。SDK 装在系统目录时，安装命令可能需要管理员权限。构建无需安装 npm 开发依赖。

```bash
dotnet workload install wasm-tools
npm run build
python3 -m http.server 8000 --bind 127.0.0.1
```

打开 [浏览器示例](http://127.0.0.1:8000/examples/)。也可以用已有静态服务器托管 `dist/` 和 `examples/`。请使用 HTTP 或 HTTPS 加载模块，直接双击 HTML 文件会受到浏览器的本地文件限制。

### AOT 与解释执行

AOT 构建解析更快，下载体积更大，构建时间也更长。下表在 i9-14900KF 的 Chromium 中测得，资源从本机加载，耗时不含网络下载。批量解析使用 8,174 条对照样本。

| 项目 | 解释执行 | AOT |
| --- | ---: | ---: |
| 批量解析，每条 | 约 180 µs | 约 38 µs |
| 加载后首条地址 | 约 250 ms | 约 63 ms |
| `_framework/` 的 gzip 体积 | 2.1 MB | 3.2 MB |

解释执行一列为未安装 `wasm-tools` 时的构建。更看重下载体积时，可关闭 AOT，此时不要求安装 `wasm-tools`。若已安装，构建会进一步裁剪运行时，gzip 体积约为 1.5 MB。

```bash
npm run build -- -p:RunAOTCompilation=false
```

## JavaScript 和 TypeScript

把构建生成的整个 `dist/` 部署在网站的 `/address/` 下，即可在模块脚本中直接导入。

```js
import { init, parse, parseMany } from "/address/index.js";

await init();
const result = parse("王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室");
console.log(result.name, result.district, result.adcode);
// 王小明 南山区 440305

const rows = parseMany(["朝阳区", "", "朝阳区望京街道"]);
console.log(rows.map(row => row.city));
// ["", "", "北京市"]
```

- `init(baseUrl?)` 加载运行时。并发调用共享一次初始化，首次成功后复用该实例。默认从当前模块所在目录加载资源。
- `parse(text)` 同步解析一条字符串，换行符可用于分隔同一份表单的字段。
- `parseMany(records)` 同步解析字符串数组，按原顺序返回结果，保留空记录。大量记录建议分批交给 Worker 处理。
- 同步接口需要先等待 `init()`。传入非字符串或含非字符串元素的数组时会抛出 `TypeError`。

`AddressResult` 包含九个字符串字段。省、市、区县、详细地址分别为 `province`、`city`、`district`、`detail`，联系人、手机、座机、邮编和行政区划代码分别为 `name`、`mobile`、`landline`、`postcode`、`adcode`。缺失值为空字符串。结果用于提取信息，无法验证地址是否存在或号码是否有效。

## 按年份查询行政区划代码

`getRegionCodes(result, year = 2025)` 按年末区划表返回省、市、区县的六位编码。支持 1981 至 2025 年，超出范围抛出 `RangeError`。Worker 提供同名异步方法。

```js
import { init, parse, getRegionCodes } from "/address/index.js";

await init();
const result = parse("江苏南通崇川区幸福路1号");
console.log(getRegionCodes(result, 2019));
// { province_code: "320000", city_code: "320600", district_code: "320602" }
console.log(getRegionCodes(result).district_code); // 320613
console.log(getRegionCodes({ province: "海南省", district: "通什市" }, 1988).district_code); // 460001
```

查询只使用省、市、区县全名，按当年的隶属关系匹配。原结果的 `adcode` 保持不变，详细地址不会重新解析。直辖市的省、市同名时复用省级代码，省直辖县级单位的市代码留空。未匹配的层级返回空字符串，已匹配的上级仍会返回。

## Web Worker

使用模块 Worker 可让加载和解析都在后台完成。每个 Worker 独立加载运行时和模型，建议复用同一个实例。主线程无需调用 `init()`。

```js
import { createParserWorker } from "/address/index.js";

const worker = createParserWorker();
try {
  const rows = await worker.parseMany(["深圳南山区科苑路15号", "上海浦东新区世纪大道100号"]);
  console.log(rows);
  console.log(await worker.getRegionCodes(rows[0], 2020));
  console.log(await worker.parse("北京市朝阳区望京街道"));
} finally {
  worker.terminate();
}
```

Worker 的解析和查表方法返回 Promise，失败时会拒绝对应请求。`terminate()` 释放资源，未完成和后续请求都会被拒绝。

## npm 打包与部署

`npm pack` 会自动构建并生成 `cn-address-parser-0.2.0.tgz`。在前端项目中安装该本地包，例如使用 Vite 时可以将资源复制到 `public/`。

```bash
npm install /path/to/address-parser/wasm/cn-address-parser-0.2.0.tgz
mkdir -p public/address
cp -R node_modules/cn-address-parser/dist/. public/address/
```

将静态资源目录传给入口函数。路径以 `/` 结尾，按页面地址解析。Worker 脚本应与页面同源。

```ts
import { init, parse, type AddressResult } from "cn-address-parser";

await init("/address/");
const address: AddressResult = parse("广东深圳南山区科苑路15号");
```

在打包工具中使用 Worker 时，同样从包中导入 `createParserWorker`，调用 `createParserWorker("/address/")`。更新版本时同步替换整份静态目录，保留 `_framework/` 中的原始文件名。请为 `.wasm` 设置 `application/wasm`，为 `.js` 设置 JavaScript MIME 类型。建议服务器启用 Brotli 或 gzip。若要断网后重新打开页面，还需由宿主应用缓存页面和全部静态资源。

## 测试

```bash
npm ci
npx playwright install --only-shell chromium
npm test
npm run test:parity
```

`npm test` 重新构建、检查 TypeScript 声明，在 Chromium 验证同步和 Worker 接口及示例。已有 Chromium 时可用环境变量 `CHROMIUM_PATH` 指定可执行文件。`npm run test:parity` 使用上一步的构建和 Python 3.10+，覆盖区划全称和简称、随机收件信息、空行、Unicode 和多行表单，逐字段比较主线程、Worker 与纯 Python 的输出，并轮流使用 45 个年份核对三级区划代码。

数据来源随包收录于 `dist/SOURCES.md`，.NET 运行时许可和第三方声明收录于 `dist/dotnet/`。
