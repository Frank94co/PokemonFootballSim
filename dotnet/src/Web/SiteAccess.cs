using System.Net;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Identity;

namespace PokemonFootballSim.Web;

public sealed class SiteAccess
{
    public const string AdminRole="Administrator";
    public const string AdminPolicy="PfsAdmin";
    public const string Scheme=CookieAuthenticationDefaults.AuthenticationScheme;
    public bool Public {get;}
    public bool AllowInsecureLoopback {get;}
    public string UserName {get;}
    public string PasswordHash {get;}
    public string Stamp {get;}
    public string? KeysDirectory {get;}
    public IPAddress? TrustedProxy {get;}
    public bool CloudflareTunnel {get;}
    public string? PublicHost {get;}
    private static readonly PasswordHasher<string> Hasher=new(Microsoft.Extensions.Options.Options.Create(new PasswordHasherOptions{IterationCount=210000}));

    public SiteAccess(IConfiguration config)
    {
        string mode=config["Site:Mode"]??"Local";
        if(!mode.Equals("Local",StringComparison.OrdinalIgnoreCase)&&!mode.Equals("Public",StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Site:Mode debe ser Local o Public.");
        Public=mode.Equals("Public",StringComparison.OrdinalIgnoreCase);
        AllowInsecureLoopback=config.GetValue<bool>("Site:AllowInsecureLoopback");
        UserName=config["Site:AdminUser"]??"admin";PasswordHash=config["Site:AdminPasswordHash"]??"";
        KeysDirectory=config["Site:KeysDirectory"];
        if(config["Site:TrustedProxy"] is {Length:>0} proxy)
            TrustedProxy=IPAddress.TryParse(proxy,out var address)?address:throw new InvalidOperationException("Site:TrustedProxy debe ser una IP individual.");
        CloudflareTunnel=config.GetValue<bool>("Site:CloudflareTunnel");
        PublicHost=config["Site:PublicHost"]?.Trim().TrimEnd('.').ToLowerInvariant();
        if(PublicHost is not null&&Uri.CheckHostName(PublicHost)==UriHostNameType.Unknown)
            throw new InvalidOperationException("Site:PublicHost debe ser un nombre DNS o localhost, sin protocolo ni puerto.");
        if(CloudflareTunnel&&(!Public||TrustedProxy is null||PublicHost is null||AllowInsecureLoopback))
            throw new InvalidOperationException("El túnel requiere modo público, proxy confiable, hostname y HTTPS.");
        if(Public)
        {
            if(string.IsNullOrWhiteSpace(UserName)||UserName.Length>100||string.IsNullOrWhiteSpace(KeysDirectory))throw new InvalidOperationException("Configura Site:AdminUser y Site:KeysDirectory.");
            if(!IsValidHash(PasswordHash))throw new InvalidOperationException("Configura Site:AdminPasswordHash con --hash-admin-password.");
        }
        Stamp=Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(UserName+"\n"+PasswordHash)));
    }
    private static bool IsValidHash(string hash)
    {
        try
        {
            var bytes=Convert.FromBase64String(hash);
            // ASP.NET Identity V3 marker, PRF, iterations, salt length and subkey.
            if(bytes.Length!=61||bytes[0]!=1)return false;
            var iterations=System.Buffers.Binary.BinaryPrimitives.ReadUInt32BigEndian(bytes.AsSpan(5,4));
            var saltLength=System.Buffers.Binary.BinaryPrimitives.ReadUInt32BigEndian(bytes.AsSpan(9,4));
            var prf=System.Buffers.Binary.BinaryPrimitives.ReadUInt32BigEndian(bytes.AsSpan(1,4));
            return prf==2&&iterations>=100000&&iterations<=1000000&&saltLength==16;
        }
        catch(FormatException){return false;}
    }
    public bool Verify(string? user,string? password)
    {
        if(!Public||password is null||user is null||password.Length>1024||user.Length>100)return false;
        var result=Hasher.VerifyHashedPassword(UserName,PasswordHash,password);
        return string.Equals(user,UserName,StringComparison.Ordinal)&&result!=PasswordVerificationResult.Failed;
    }
    public static string Hash(string password)=>Hasher.HashPassword("admin",password);
    public static bool IsLoopback(IPAddress? ip)=>ip is not null&&IPAddress.IsLoopback(ip.IsIPv4MappedToIPv6?ip.MapToIPv4():ip);
    public static bool IsLocalHost(string host)
    {
        host=host.Trim('[',']').TrimEnd('.');
        return host.Equals("localhost",StringComparison.OrdinalIgnoreCase)||IPAddress.TryParse(host,out var ip)&&IsLoopback(ip);
    }
    public static bool IsAdmin(ClaimsPrincipal user)=>user.IsInRole(AdminRole);
    public ClaimsPrincipal Principal(string authenticationType)=>new(new ClaimsIdentity(
        [new(ClaimTypes.Name,Public?UserName:"Local"),new(ClaimTypes.Role,AdminRole),new("pfs_stamp",Stamp)],authenticationType));

    public async Task ValidateCookie(CookieValidatePrincipalContext context)
    {
        if(!Public||context.Principal?.FindFirst("pfs_stamp")?.Value!=Stamp||context.Principal?.Identity?.Name!=UserName)
        {
            context.RejectPrincipal();await context.HttpContext.SignOutAsync(Scheme);
        }
    }
    public static int HashFromConsole()
    {
        Console.Error.Write("Contraseña administrativa (mínimo 16 caracteres): ");
        string password;
        if(Console.IsInputRedirected)password=Console.ReadLine()??"";
        else
        {
            var input=new StringBuilder();
            while(true)
            {
                var key=Console.ReadKey(intercept:true);
                if(key.Key==ConsoleKey.Enter)break;
                if(key.Key==ConsoleKey.Backspace){if(input.Length>0)input.Length--;}
                else if(!char.IsControl(key.KeyChar))input.Append(key.KeyChar);
            }
            password=input.ToString();Console.Error.WriteLine();
        }
        if(password.Length is <16 or >1024){Console.Error.WriteLine("Longitud inválida.");return 2;}
        Console.WriteLine(Hash(password));return 0;
    }
}
