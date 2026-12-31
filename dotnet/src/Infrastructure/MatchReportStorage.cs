using System.IO.Compression;
using System.Text;

namespace PokemonFootballSim.Infrastructure;

// The domain always sees ordinary JSON. Only SQLite storage may contain the
// versioned gzip envelope; legacy (uncompressed) text remains readable.
public static class MatchReportStorage
{
    public const string Prefix="pfs:gzip:v1:";
    // Also used for management snapshots and FIFP payloads as of alpha 11.2.
    public static string Encode(string json)
    {
        byte[] plain=Encoding.UTF8.GetBytes(json);
        if(plain.Length<256)return json;
        using var stream=new MemoryStream();
        using(var gzip=new GZipStream(stream,CompressionLevel.Fastest,leaveOpen:true))
            gzip.Write(plain);
        string encoded=Prefix+Convert.ToBase64String(stream.ToArray());
        return encoded.Length<plain.Length?encoded:json;
    }
    public static string Decode(string stored)
    {
        if(!stored.StartsWith(Prefix,StringComparison.Ordinal))return stored;
        using var bytes=new MemoryStream(Convert.FromBase64String(stored[Prefix.Length..]));
        using var gzip=new GZipStream(bytes,CompressionMode.Decompress);
        using var reader=new StreamReader(gzip,new UTF8Encoding(false,true),detectEncodingFromByteOrderMarks:false);
        return reader.ReadToEnd();
    }
}
