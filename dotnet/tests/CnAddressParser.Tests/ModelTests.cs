using System.Runtime.Intrinsics;
using Scores = System.Runtime.Intrinsics.Vector256<int>;

namespace CnAddressParser.Tests;

public sealed class ModelTests
{
    // Intermediate tags from the Python reference detect errors that final
    // contact/region heuristics might otherwise hide.
    [Theory]
    [InlineData("王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室", "BIEOPPCCDDDAAAAAAAAAAAAAAAA")]
    [InlineData("朝阳区建国路1号", "DDDAAAAA")]
    [InlineData("上海浦东新区世纪大道100号张三13800009999", "PPDDDDAAAAAAAABEO")]
    [InlineData("李娜 13800138000 深圳市南山区科苑路8号", "BEOOOCCCDDDAAAAA")]
    [InlineData("張三 臺北市大安區信義路三段2號", "BEOCCCDDDAAAAAAA")]
    [InlineData("张朝阳\0中山路²１０号𠮷野家", "BIEOAAAAAAAAAA")]
    [InlineData("🌟王小明 📱13800138000 𠮷野家上海市浦东新区世纪大道100号", "BIEOOODDDPPPDDDDAAAAAAAA")]
    [InlineData("安徽/黄山/黄山/人和街道8号", "PPOCCODDOAAAAAA")]
    [InlineData("北京海淀花园路8号", "PPDDAAAAA")]
    [InlineData("深圳市南山区幸福小区张三", "CCCDDDAAAABE")]
    [InlineData("", "")]
    public void MatchesReferenceTags(string address, string expected)
    {
        string text = TextNormalizer.Prepare(address).Text;
        Assert.Equal(expected, CrfModel.Default.Predict(text, Gazetteer.Find(text)));
    }

    [Fact]
    public void TiesChooseFirstPredecessorAndFinalState()
    {
        Scores[] rows = [Scores.Zero, Scores.Zero, Scores.Zero.WithElement(7, 1)];
        Assert.Equal("PPO", Viterbi.Decode(rows, new Scores[8]));
        Assert.Equal("PPP", Viterbi.Decode(new Scores[3], new Scores[8]));
    }

    [Fact]
    public void BestPathCanStartWithANonMaximalEmission()
    {
        var transitions = new Scores[8];
        transitions[1] = Scores.Zero.WithElement(2, 10);
        Scores[] rows = [Scores.Zero.WithElement(0, 1), Scores.Zero];
        Assert.Equal("CD", Viterbi.Decode(rows, transitions));
    }

    [Fact]
    public void LongPathsKeepRelativeScores()
    {
        var row = Vector256.Create(50_000_000).WithElement(4, 50_000_001);
        var rows = Enumerable.Repeat(row, 100_000).ToArray();
        Assert.Equal(new string('B', rows.Length), Viterbi.Decode(rows, new Scores[8]));
    }
}
