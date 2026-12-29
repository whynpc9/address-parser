# 发布 CnAddressParser 到 NuGet

[发布工作流](https://github.com/whynpc9/address-parser/actions/workflows/publish.yml) 只打包 `dotnet/src/CnAddressParser`。在 Actions 中选择 **Run workflow** 可预演构建、测试、打包和内容校验，并下载 `packages` 产物。手动运行不会登录或推送到 NuGet。

## 发布新版本

1. 修改 [Directory.Build.props](../dotnet/Directory.Build.props) 的 `Version`，例如 `0.2.1`，更新相关文档并合入 `main`。
2. 在待发布的提交上创建与版本完全一致的标签并推送，例如 `git tag dotnet-v0.2.1 && git push origin refs/tags/dotnet-v0.2.1`。仅新建的 `dotnet-v*` 标签触发正式发布。
3. 确认 `pack`、`compatibility` 和 `publish` 都成功。`pack` 在 .NET 8 和 10 上运行测试，校验四个目标框架的主包和符号包内容。`compatibility` 在 Windows 上安装刚生成的包，用 .NET Core 3.1 和 .NET 6 运行同一套测试。四个框架都要通过常规及禁用硬件加速的测试，随后才会推送至 NuGet.org。
4. 等 [包页面](https://www.nuget.org/packages/CnAddressParser) 完成验证和索引后，在新项目中从 NuGet.org 安装指定版本并验证解析结果。如果上传后任务失败，先核对主包和符号包各自的状态，避免重复推送。

## 授权配置

- GitHub 仓库 `whynpc9/address-parser` 的 Actions 变量 `NUGET_USER` 为 NuGet 用户名 `whynpc`。环境 `nuget` 只接受 `dotnet-v*` 标签。
- [NuGet Trusted Publishing](https://www.nuget.org/account/trustedpublishing) 策略 `address-parser` 绑定上述仓库、工作流文件名 `publish.yml` 和环境 `nuget`，仅允许首发和更新 `CnAddressParser`。
- 只有 `publish` 作业有 `id-token: write`。它下载本次构建产物，通过 `NuGet/login` 换取短期密钥并立即推送。无需配置长期 API Key，不要保存或打印临时密钥。
