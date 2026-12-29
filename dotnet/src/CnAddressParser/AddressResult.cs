using System.Text.Json.Serialization;

namespace CnAddressParser;

/// <summary>一条收件信息的解析结果。缺失或无法确定的字段为空字符串。</summary>
/// <param name="Province">省、自治区、直辖市或特别行政区。</param>
/// <param name="City">市、地区、盟或自治州。直辖市与省同名。</param>
/// <param name="District">区县、旗、县级市或配送功能区。</param>
/// <param name="Detail">保留乡镇、街道、楼栋和房号的详细地址。</param>
/// <param name="Name">联系人姓名或称谓。</param>
/// <param name="Mobile">去掉分隔符的手机号码，可包含掩码。</param>
/// <param name="Landline">带区号和可选分机号的座机号码。</param>
/// <param name="Postcode">六位邮编，保留前导零。</param>
/// <param name="AdCode">能唯一定位的最深一级行政区划代码。</param>
public sealed record AddressResult(
    [property: JsonPropertyName("province")] string Province = "",
    [property: JsonPropertyName("city")] string City = "",
    [property: JsonPropertyName("district")] string District = "",
    [property: JsonPropertyName("detail")] string Detail = "",
    [property: JsonPropertyName("name")] string Name = "",
    [property: JsonPropertyName("mobile")] string Mobile = "",
    [property: JsonPropertyName("landline")] string Landline = "",
    [property: JsonPropertyName("postcode")] string Postcode = "",
    [property: JsonPropertyName("adcode")] string AdCode = "");
