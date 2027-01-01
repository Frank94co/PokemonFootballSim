using Microsoft.EntityFrameworkCore;
using System.Threading.RateLimiting;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.AspNetCore.RateLimiting;
using PokemonFootballSim.Infrastructure;
using PokemonFootballSim.Web;

if(args.Length==1&&args[0]=="--hash-admin-password")
{
    Environment.ExitCode=SiteAccess.HashFromConsole();return;
}
if(args.Length==3&&args[0]=="--backup-sqlite")
{
    try{SqliteOperations.Backup(args[1],args[2]);Console.WriteLine("Copia SQLite verificada.");}
    catch(Exception e){Console.Error.WriteLine(e.Message);Environment.ExitCode=1;}
    return;
}
if(args.Length==4&&args[0]=="--backup-rotate")
{
    try
    {
        if(!int.TryParse(args[3],out var keep))throw new ArgumentException("Retención inválida.");
        Console.WriteLine(BackupRotation.Run(args[1],args[2],keep));
    }
    catch(Exception e){Console.Error.WriteLine(e.Message);Environment.ExitCode=1;}
    return;
}
if(args.Length==2&&args[0]=="--check-health")
{
    try{using var client=new HttpClient{Timeout=TimeSpan.FromSeconds(5)};using var response=await client.GetAsync(args[1]);response.EnsureSuccessStatusCode();}
    catch(Exception){Environment.ExitCode=1;}
    return;
}
var builder=WebApplication.CreateBuilder(args);
var access=new SiteAccess(builder.Configuration);
builder.WebHost.ConfigureKestrel(o=>o.Limits.MaxRequestBodySize=64*1024);
if(access.AllowInsecureLoopback&&!builder.Environment.IsDevelopment())
    throw new InvalidOperationException("Site:AllowInsecureLoopback solo se admite en Development.");
if(access.Public&&!string.Equals(builder.Configuration["Database:Provider"]??"Sqlite","Sqlite",StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("El modo público solo está validado para SQLite de una instancia.");
builder.Services.Configure<HostOptions>(o=>o.ShutdownTimeout=TimeSpan.FromSeconds(90));
// Acquire the stable original-file lease before reading or changing the selected game.
using var databaseLease=SqliteOperations.AcquireHostLease(builder.Configuration,access.Public);
var games=new GameLibrary(builder.Configuration);
using var selectedLease=games.Enabled&&games.ActiveId!=GameLibrary.OriginalId
    ?SqliteOperations.AcquireHostLease(builder.Configuration,access.Public):null;
builder.Services.AddSingleton(games);
builder.Services.AddSingleton(access);
builder.Services.AddSingleton<SimulationGate>();
builder.Services.AddSingleton<GameWork>();
builder.Services.AddHostedService<GameWork>(sp=>sp.GetRequiredService<GameWork>());
builder.Services.AddSingleton<ServerControl>();
builder.Services.AddRazorPages(options=>options.Conventions.AuthorizePage("/Jobs",SiteAccess.AdminPolicy))
    .AddMvcOptions(options=>options.Filters.Add(new LoginAntiforgeryRecovery()));
builder.Services.AddAuthentication(SiteAccess.Scheme).AddCookie(SiteAccess.Scheme,options=>
{
    options.LoginPath="/Admin/Login";options.AccessDeniedPath="/Admin/Login";
    // A fresh cookie name retires the old Strict-policy browser sessions once.
    // Lax sends the same identity on external top-level GETs and subsequent same-site POSTs.
    options.Cookie.Name="PFS.Admin.v2";options.Cookie.HttpOnly=true;options.Cookie.SameSite=SameSiteMode.Lax;
    options.Cookie.SecurePolicy=access.Public&&!access.AllowInsecureLoopback?CookieSecurePolicy.Always:CookieSecurePolicy.SameAsRequest;
    options.ExpireTimeSpan=TimeSpan.FromHours(8);options.SlidingExpiration=false;
    options.Events.OnValidatePrincipal=access.ValidateCookie;
});
builder.Services.AddAuthorization(o=>o.AddPolicy(SiteAccess.AdminPolicy,p=>p.RequireRole(SiteAccess.AdminRole)));
builder.Services.AddAntiforgery(o=>
{
    o.Cookie.Name="PFS.Csrf.v2";o.Cookie.HttpOnly=true;o.Cookie.SameSite=SameSiteMode.Lax;
    o.Cookie.SecurePolicy=access.Public&&!access.AllowInsecureLoopback?CookieSecurePolicy.Always:CookieSecurePolicy.SameAsRequest;
});
if(access.KeysDirectory is {} keys)
{
    Directory.CreateDirectory(keys);
    builder.Services.AddDataProtection().SetApplicationName("PokemonFootballSim").PersistKeysToFileSystem(new DirectoryInfo(keys));
}
if(access.TrustedProxy is {} proxy)
{
    builder.Services.Configure<ForwardedHeadersOptions>(o=>
    {
        o.ForwardedHeaders=ForwardedHeaders.XForwardedFor|ForwardedHeaders.XForwardedProto;
        if(access.CloudflareTunnel)o.ForwardedForHeaderName="CF-Connecting-IP";
        o.KnownProxies.Clear();o.KnownIPNetworks.Clear();o.KnownProxies.Add(proxy);o.ForwardLimit=1;
    });
}
builder.Services.AddRateLimiter(o=>
{
    o.RejectionStatusCode=StatusCodes.Status429TooManyRequests;
    o.AddPolicy("login",ctx=>RateLimitPartition.GetFixedWindowLimiter(ctx.Connection.RemoteIpAddress?.ToString()??"unknown",_=>
        new FixedWindowRateLimiterOptions{PermitLimit=8,Window=TimeSpan.FromMinutes(1),QueueLimit=0}));
    o.GlobalLimiter=PartitionedRateLimiter.CreateChained(
        PartitionedRateLimiter.Create<HttpContext,string>(ctx=>!access.Public||SiteAccess.IsAdmin(ctx.User)||ctx.Request.Path=="/healthz"
            ?RateLimitPartition.GetNoLimiter("trusted")
            :RateLimitPartition.GetFixedWindowLimiter(ctx.Connection.RemoteIpAddress?.ToString()??"unknown",_=>
                new FixedWindowRateLimiterOptions{PermitLimit=100,Window=TimeSpan.FromMinutes(1),QueueLimit=0})),
        PartitionedRateLimiter.Create<HttpContext,string>(ctx=>!access.Public||SiteAccess.IsAdmin(ctx.User)||ctx.Request.Path=="/healthz"
            ?RateLimitPartition.GetNoLimiter("trusted")
            :RateLimitPartition.GetConcurrencyLimiter("public",_=>new ConcurrencyLimiterOptions{PermitLimit=4,QueueLimit=0})));
});
builder.Services.AddFootball(builder.Configuration);
builder.Services.AddHostedService<SimulationWorker>();
builder.Services.AddSingleton<PublicLabService>();
builder.Services.AddHostedService<PublicLabService>(sp=>sp.GetRequiredService<PublicLabService>());
builder.Services.AddHostedService<AutomaticBackupWorker>();
builder.Services.AddHealthChecks();
var app=builder.Build();
await app.Services.InitializeFootball();
// Do this before serving requests or starting workers to avoid racing a newly queued job.
await using(var startupScope=app.Services.CreateAsyncScope())
{
    var db=startupScope.ServiceProvider.GetRequiredService<FootballDb>();
    await db.SimulationJobs.Where(j=>j.Status=="running"||j.Status=="queued").ExecuteUpdateAsync(s=>s
        .SetProperty(j=>j.Status,"interrupted")
        .SetProperty(j=>j.Error,"El servidor se detuvo. Revisa la ejecución y vuelve a iniciarla explícitamente; los cursos ya guardados se conservan.")
        .SetProperty(j=>j.FinishedUtc,DateTime.UtcNow));
}
if(access.CloudflareTunnel)
{
    // Only the private cloudflared sidecar may supply Cloudflare headers.
    // A direct connection to web cannot forge them, even on the Docker network.
    app.Use(async (ctx,next)=>
    {
        var remote=ctx.Connection.RemoteIpAddress;
        bool probe=ctx.Request.Path=="/healthz"&&SiteAccess.IsLoopback(remote);
        bool trusted=remote is not null&&access.TrustedProxy is {} expected&&
            (remote.Equals(expected)||remote.IsIPv4MappedToIPv6&&remote.MapToIPv4().Equals(expected));
        var clientIp=ctx.Request.Headers["CF-Connecting-IP"];
        var proto=ctx.Request.Headers["X-Forwarded-Proto"];
        if(!probe&&(!trusted||clientIp.Count!=1||!System.Net.IPAddress.TryParse(clientIp.ToString(),out _)||
            proto.Count!=1||!string.Equals(proto.ToString(),"https",StringComparison.OrdinalIgnoreCase)))
        {ctx.Response.StatusCode=403;return;}
        await next();
    });
}
if(access.TrustedProxy is not null)app.UseForwardedHeaders();
if(access.Public)
{
    app.UseExceptionHandler(error=>error.Run(async ctx=>{ctx.Response.StatusCode=500;await ctx.Response.WriteAsync("Error del servidor.");}));
    if(!access.AllowInsecureLoopback)app.UseHsts();
}
app.Use(async (ctx,next)=>
{
    bool loopback=SiteAccess.IsLoopback(ctx.Connection.RemoteIpAddress);
    bool probe=ctx.Request.Path=="/healthz"&&loopback;
    if(access.Public&&!probe&&access.PublicHost is {} host&&!string.Equals(ctx.Request.Host.Host.TrimEnd('.'),host,StringComparison.OrdinalIgnoreCase))
    {ctx.Response.StatusCode=403;return;}
    if((!access.Public&&(!loopback||!SiteAccess.IsLocalHost(ctx.Request.Host.Host)))||(access.Public&&!ctx.Request.IsHttps&&!probe&&!(access.AllowInsecureLoopback&&loopback)))
    {ctx.Response.StatusCode=403;await ctx.Response.WriteAsync("Acceso no permitido. Utiliza HTTPS público o la dirección local.");return;}
    ctx.Response.Headers["X-Content-Type-Options"]="nosniff";
    ctx.Response.Headers["X-Frame-Options"]="DENY";
    ctx.Response.Headers["Referrer-Policy"]="same-origin";
    ctx.Response.Headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()";
    await next();
});
// Empty 400 responses (including rejected antiforgery tokens) get a safe
// recovery page. Never retry the original POST or relax the security check.
// A rejection before ASP.NET's pipeline (proxy or Kestrel) is not handled here.
app.UseStatusCodePages(async status=>
{
    var ctx=status.HttpContext;
    if(ctx.Response.StatusCode!=400)return;
    ctx.Response.Headers["Cache-Control"]="no-store";
    ctx.Response.ContentType="text/html; charset=utf-8";
    await ctx.Response.WriteAsync("""
        <!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Solicitud no válida · FIFP</title><link rel="stylesheet" href="/style.css"></head>
        <body><main class="shell"><section class="panel"><h1>Solicitud no válida (400)</h1>
        <p>La solicitud no pudo validarse. Si tenías una página abierta antes de un cambio de sesión o una actualización, abre de nuevo el formulario.</p>
        <p>No se volverá a enviar la solicitud automáticamente.</p>
        <p><a href="/Fifp">Volver a la FIFP</a> · <a href="/Admin/Login">Acceso administrativo</a></p>
        <p class="muted">Si sucede también al abrir una página nueva, informa al administrador con la hora y la dirección de la página.</p>
        </section></main></body></html>
        """);
});
app.UseStaticFiles();
app.UseRouting();
app.UseAuthentication();
app.Use(async(ctx,next)=>
{
    if(!access.Public)ctx.User=access.Principal("Local");
    // All state-changing HTTP requests are denied to visitors, not merely hidden in the UI.
    bool safe=HttpMethods.IsGet(ctx.Request.Method)||HttpMethods.IsHead(ctx.Request.Method);
    bool login=HttpMethods.IsPost(ctx.Request.Method)&&string.Equals(ctx.Request.Path.Value,"/Admin/Login",StringComparison.OrdinalIgnoreCase);
    bool publicLabStart=ctx.RequestServices.GetRequiredService<PublicLabService>().Enabled&&HttpMethods.IsPost(ctx.Request.Method)&&
        string.Equals(ctx.Request.Path.Value,"/Lab",StringComparison.OrdinalIgnoreCase)&&ctx.Request.Query["handler"].Count==1&&
        string.Equals(ctx.Request.Query["handler"].ToString(),"Start",StringComparison.OrdinalIgnoreCase);
    bool loginPage=string.Equals(ctx.Request.Path.Value,"/Admin/Login",StringComparison.OrdinalIgnoreCase);
    if(games.PendingId is not null&&!safe)
    {ctx.Response.StatusCode=503;ctx.Response.Headers["Retry-After"]="10";return;}
    if(access.Public&&!SiteAccess.IsAdmin(ctx.User)&&!loginPage&&ctx.Request.Path!="/healthz"&&ctx.RequestServices.GetRequiredService<ServerControl>().Maintenance)
    {
        ctx.Response.StatusCode=503;ctx.Response.Headers["Retry-After"]="300";ctx.Response.Headers["Cache-Control"]="no-store";
        ctx.Response.ContentType="text/html; charset=utf-8";
        await ctx.Response.WriteAsync("""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mantenimiento · FIFP</title><link rel="stylesheet" href="/style.css"><main class="shell"><section class="panel"><h1>Estamos en mantenimiento</h1><p>Las competiciones volverán a estar disponibles pronto.</p><a href="/Admin/Login">Acceso administrativo</a></section></main></html>""");return;
    }
    if(!safe&&!login&&!publicLabStart&&!SiteAccess.IsAdmin(ctx.User))
    {ctx.Response.StatusCode=403;return;}
    ctx.Response.Headers["Cache-Control"]="no-store"; // dynamic/admin views never shared-cached
    await next();
});
app.UseRateLimiter();
app.UseAuthorization();
app.MapRazorPages();
app.MapGet("/healthz",async (FootballDb db,CancellationToken ct)=>
    await db.Database.CanConnectAsync(ct)?Results.Ok("ok"):Results.StatusCode(503));
app.Run();
