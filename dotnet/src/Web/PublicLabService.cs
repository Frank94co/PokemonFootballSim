using System.Security.Cryptography;
using System.Threading.Channels;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

// This service has no FootballDb dependency and never creates SimulationJobs.
// The capability is held in a private cookie, never passed in a URL.
public sealed record PublicLabResult(JobOptions Options,string Status,int Done,string Phase,LabReport? Report);
public sealed class PublicLabService(LabRunner runner,SimulationGate gate,SiteAccess access,IConfiguration configuration,ILogger<PublicLabService> logger):BackgroundService
{
    public const string CookieName="PFS.Lab";
    public const int MaxSeasons=5;
    public const int InitialYear=2026;
    public static readonly TimeSpan ResultLifetime=TimeSpan.FromMinutes(15);
    private static readonly TimeSpan Cooldown=TimeSpan.FromMinutes(2);
    private static readonly TimeSpan MinimumSpacing=TimeSpan.FromSeconds(15);
    private static readonly TimeSpan RunTimeout=TimeSpan.FromSeconds(90);
    private readonly object sync=new();
    private readonly Dictionary<string,Job> jobs=new(StringComparer.Ordinal);
    private readonly Dictionary<string,DateTimeOffset> clients=new(StringComparer.Ordinal);
    private readonly Channel<Job> channel=Channel.CreateBounded<Job>(1);
    private DateTimeOffset lastAccepted=DateTimeOffset.MinValue;
    private bool busy;
    public bool Enabled {get;}=access.Public&&configuration.GetValue<bool>("PublicLab:Enabled");

    private sealed class Job(string key,JobOptions options,IDisposable lease)
    {
        public string Key {get;}=key;
        public JobOptions Options {get;}=options;
        public IDisposable Lease {get;}=lease;
        public string Status {get;set;}="queued";
        public string Phase {get;set;}="En espera";
        public int Done {get;set;}
        public LabReport? Report {get;set;}
        public DateTimeOffset? Finished {get;set;}
    }
    private void Purge(DateTimeOffset now)
    {
        foreach(var item in jobs.Where(x=>x.Value.Finished is {} t&&now-t>=ResultLifetime).Select(x=>x.Key).ToArray())jobs.Remove(item);
        foreach(var item in clients.Where(x=>now-x.Value>=Cooldown).Select(x=>x.Key).ToArray())clients.Remove(item);
    }
    public string? TryStart(JobOptions options,string client,out string? error)
    {
        error=null;
        if(!Enabled){error="Laboratorio deshabilitado.";return null;}
        if(options.Year!=InitialYear||options.Runs!=1||options.Seasons is <1 or >MaxSeasons)
            throw new InvalidOperationException("El laboratorio público admite de 1 a 5 temporadas, una repetición y el año inicial 2026.");
        LabRunner.Validate(options);
        lock(sync)
        {
            var now=DateTimeOffset.UtcNow;Purge(now);
            if(busy||now-lastAccepted<MinimumSpacing||clients.ContainsKey(client)||clients.Count>=128)
            {error="El laboratorio está ocupado o se alcanzó el límite de solicitudes. Inténtalo de nuevo en dos minutos.";return null;}
            var lease=gate.TryEnter();
            if(lease is null){error="El simulador está ocupado. Inténtalo más tarde.";return null;}
            var key=Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
            var job=new Job(key,options,lease);
            if(!channel.Writer.TryWrite(job)){lease.Dispose();error="El laboratorio está ocupado.";return null;}
            jobs.Add(key,job);clients[client]=now;lastAccepted=now;busy=true;
            // Fixed capacity even if clients rotate networks. Never evict active work.
            while(jobs.Count>12)
            {
                var oldest=jobs.Where(x=>x.Value.Finished.HasValue).MinBy(x=>x.Value.Finished);
                jobs.Remove(oldest.Key);
            }
            return key;
        }
    }
    public PublicLabResult? Read(string? key)
    {
        if(!Enabled||key is null||key.Length!=64)return null;
        lock(sync)
        {
            Purge(DateTimeOffset.UtcNow);
            return jobs.TryGetValue(key,out var j)?new(j.Options,j.Status,j.Done,j.Phase,j.Report):null;
        }
    }
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if(!Enabled)return;
        try
        {
            await foreach(var job in channel.Reader.ReadAllAsync(stoppingToken))
            {
                using(job.Lease)
                using(var timeout=CancellationTokenSource.CreateLinkedTokenSource(stoppingToken))
                {
                    timeout.CancelAfter(RunTimeout);
                    lock(sync){job.Status="running";job.Phase="Simulando";}
                    try
                    {
                        var report=await runner.Run(job.Options,(phase,done,_)=>{
                            timeout.Token.ThrowIfCancellationRequested();
                            lock(sync){job.Phase=phase;job.Done=done;}
                            return Task.CompletedTask;
                        },timeout.Token);
                        lock(sync){job.Report=report;job.Status="completed";job.Phase="Simulación terminada";}
                    }
                    catch(OperationCanceledException){lock(sync){job.Status="cancelled";job.Phase="Tiempo máximo alcanzado o servidor detenido.";}}
                    catch(Exception ex){logger.LogError(ex,"Error en laboratorio público");lock(sync){job.Status="failed";job.Phase="No se pudo completar la simulación.";}}
                    finally{lock(sync){job.Finished=DateTimeOffset.UtcNow;busy=false;}}
                }
            }
        }
        catch(OperationCanceledException) when(stoppingToken.IsCancellationRequested){ }
        finally
        {
            // Release any queued lease if the host shuts down before consuming it.
            channel.Writer.TryComplete();
            while(channel.Reader.TryRead(out var pending))pending.Lease.Dispose();
        }
    }
}
