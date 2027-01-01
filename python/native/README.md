# 中文地址解析的可选 CPU 扩展

本扩展配合 `cn-address-parser` 0.2.1 使用。扩展接口已升级至 v2，旧扩展缺少区划关系特征，自动选择后端时会回退到纯 Python。在仓库的 `python/` 目录安装两个包，模型和行政区划数据由主包提供。

```bash
python3 -m pip install . ./native
python3 -m address_parser --show-backend
python3 -m unittest discover -v
python3 -m training.benchmark --regions --compare --count 10707
```

源码构建需要 CPython 3.10+、对应的 Python 开发头文件和支持 C++17 的编译器。构建环境会安装 setuptools 与 pybind11。使用匹配 Python 版本、架构、操作系统的预编译 wheel 时，不需要这些构建工具。pybind11 的第三方许可见 [LICENSE.pybind11](LICENSE.pybind11)。

## 运行方式

初次解析时，主包把区划索引、字符分类、词表及 CRF 权重交给扩展。扩展构建地名前缀索引和字符上下文表，计算每个字符的 8 个标签分数并做 Viterbi 解码。行政区划消歧、联系人边界处理和电话解析继续由主包完成。

- 使用 GCC 或 Clang 编译的 x86 版本会在运行时检查 AVX2。AVX2 代码只放在单独的目标函数内。发布通用二进制时不要给整个模块添加 `-mavx2` 或 `-march=native`。
- ARM 使用编译目标支持的 NEON。每次计算 4 个 32 位有符号整数，分两组处理全部标签。在 Apple M4 的 macOS ARM64 环境验证。
- 如果编译目标或处理器不支持相应的专用路径，扩展提供 `generic` 通用 C++ 后端。没有可用扩展时，主包自动选择 `python`。
- 可在进程启动前设置 `CN_ADDRESS_BACKEND` 为 `auto`、`python`、`generic`、`avx2` 或 `neon`。强制指定不可用的后端会报错，避免把回退路径的耗时当成专用指令集的性能。
- 根据实际权重计算安全的 32 位累加长度。超出该长度的输入由 Python 完整解析。各后端在分数相同时均取第一个候选。

更新模型特征时同步检查 `module.cpp`、`context.h` 与主包的特征模板。运行原生一致性测试，核对地名候选、字符标签、同分处理及长输入回退。若改变扩展接口或特征语义，同时更新两端的 API 版本。
