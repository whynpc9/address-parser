using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using CnAddressParser;

Console.InputEncoding = Console.OutputEncoding = new UTF8Encoding(false);
bool zh = false, multiline = false, showBackend = false, lineBuffered = false, positional = false;
var addresses = new List<string>();
foreach (var argument in args)
{
    if (positional)
    {
        addresses.Add(argument);
        continue;
    }
    switch (argument)
    {
        case "--": positional = true; break;
        case "--zh": zh = true; break;
        case "--multiline": multiline = true; break;
        case "--show-backend": showBackend = true; break;
        case "--line-buffered": lineBuffered = true; break;
        case "-h":
        case "--help":
            Console.WriteLine("""
                cn-address [--zh] [--multiline] [--show-backend] [--line-buffered] [--] [地址 ...]
                每个参数为一条地址，省略时逐行读取标准输入。每条输出一行 JSON。
                  --zh            使用中文字段名
                  --multiline     将标准输入的多行视作一条记录
                  --show-backend  显示推理后端并退出
                  --line-buffered 每条结果立即输出，用于持续写入的管道
                """);
            return 0;
        default:
            if (argument.StartsWith('-') && argument.Length > 1)
            {
                Console.Error.WriteLine($"未知选项 {argument}。运行 cn-address --help 查看用法。");
                return 2;
            }
            addresses.Add(argument);
            break;
    }
}

if (showBackend)
{
    Console.WriteLine("managed");
    return 0;
}
if (multiline && addresses.Count > 0)
{
    Console.Error.WriteLine("--multiline 只用于标准输入");
    return 2;
}

static IEnumerable<string> ReadLines()
{
    while (Console.ReadLine() is { } line)
        yield return line;
}

// Flushing every line is costly in bulk. Do so only when someone may be waiting for each result.
using var output = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false), 1 << 16)
{
    AutoFlush = lineBuffered || !Console.IsInputRedirected
};
IEnumerable<string> records = addresses.Count > 0 ? addresses : multiline ? [Console.In.ReadToEnd()] : ReadLines();
var json = new CliJsonContext(new JsonSerializerOptions { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping });
foreach (var result in AddressParser.ParseMany(records))
{
    if (!zh)
        output.WriteLine(JsonSerializer.Serialize(result, json.AddressResult));
    else
        output.WriteLine(JsonSerializer.Serialize(new Dictionary<string, string>
        {
            ["省"] = result.Province,
            ["市"] = result.City,
            ["区县"] = result.District,
            ["详细地址"] = result.Detail,
            ["联系人"] = result.Name,
            ["手机"] = result.Mobile,
            ["座机"] = result.Landline,
            ["邮编"] = result.Postcode,
            ["行政区划代码"] = result.AdCode
        }, json.DictionaryStringString));
}
return 0;

[JsonSerializable(typeof(AddressResult))]
[JsonSerializable(typeof(Dictionary<string, string>))]
internal partial class CliJsonContext : JsonSerializerContext;
