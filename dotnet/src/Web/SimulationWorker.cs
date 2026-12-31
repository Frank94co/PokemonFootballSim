using System.Text.Json;
using System.Diagnostics;
using PokemonFootballSim.Application;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

public sealed class SimulationWorker(IServiceScopeFactory scopes,GlobalRunner global,LabRunner lab,SimulationGate gate,ILogger<SimulationWorker> logger):BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        // One host per database. Unfinished previous executions are visible, never silently rerun.
        using(var startupLease=await gate.EnterAsync(stoppingToken))
        await using(var scope=scopes.CreateAsyncScope())
        {
            var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
            await db.SimulationJobs.Where(j=>j.Status=="running").ExecuteUpdateAsync(s=>s.SetProperty(j=>j.Status,"interrupted").SetProperty(j=>j.Error,"El servidor se detuvo. Puedes iniciar otra ejecución; los cursos ya guardados se conservan.").SetProperty(j=>j.FinishedUtc,DateTime.UtcNow),stoppingToken);
        }
        while(!stoppingToken.IsCancellationRequested)
        {
            SimulationJob? job=null;
            try
            {
                using(var lease=await gate.EnterAsync(stoppingToken))
                {
                await using(var scope=scopes.CreateAsyncScope())
                {
                    var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
                    job=await db.SimulationJobs.AsNoTracking().Where(j=>j.Status=="queued").OrderBy(j=>j.CreatedUtc).FirstOrDefaultAsync(stoppingToken);
                    if(job is not null&&await db.SimulationJobs.Where(j=>j.Id==job.Id&&j.Status=="queued").ExecuteUpdateAsync(s=>s.SetProperty(j=>j.Status,"running"),stoppingToken)!=1)job=null;
                }
                if(job is not null)await ExecuteJob(job,stoppingToken);
                }
                if(job is null)await Task.Delay(1000,stoppingToken);
            }
            catch(OperationCanceledException) when(stoppingToken.IsCancellationRequested){break;}
            catch(Exception e){logger.LogError(e,"Error en el trabajador de simulación");await Task.Delay(1500,stoppingToken);}
        }
    }
    private async Task ExecuteJob(SimulationJob job,CancellationToken ct)
    {
        var log=new Queue<string>();
        await using var profiler=new PerformanceRecorder();
        var lastPerformanceWrite=Stopwatch.StartNew();
        async Task Progress(string phase,int done,int total)
        {
            ct.ThrowIfCancellationRequested();
            await using var scope=scopes.CreateAsyncScope();var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
            if(await db.SimulationJobs.Where(j=>j.Id==job.Id).Select(j=>j.CancelRequested).SingleAsync(ct))throw new OperationCanceledException("Cancelado por el usuario.");
            log.Enqueue(phase);while(log.Count>120)log.Dequeue();
            string text=string.Join('\n',log);
            // Store a partial report periodically, not on every 4-second UI refresh.
            if(done==0||lastPerformanceWrite.Elapsed>=TimeSpan.FromSeconds(10))
            {
                string performance=JsonSerializer.Serialize(profiler.Snapshot());
                await db.SimulationJobs.Where(j=>j.Id==job.Id).ExecuteUpdateAsync(s=>s.SetProperty(j=>j.Phase,phase).SetProperty(j=>j.Done,done).SetProperty(j=>j.Total,total).SetProperty(j=>j.Log,text).SetProperty(j=>j.PerformanceJson,performance),ct);
                lastPerformanceWrite.Restart();
            }
            else await db.SimulationJobs.Where(j=>j.Id==job.Id).ExecuteUpdateAsync(s=>s.SetProperty(j=>j.Phase,phase).SetProperty(j=>j.Done,done).SetProperty(j=>j.Total,total).SetProperty(j=>j.Log,text),ct);
        }
        async Task Checkpoint(LabReport report)
        {
            await using var scope=scopes.CreateAsyncScope();var db=scope.ServiceProvider.GetRequiredService<FootballDb>();string data=JsonSerializer.Serialize(report);
            await db.SimulationJobs.Where(j=>j.Id==job.Id).ExecuteUpdateAsync(s=>s.SetProperty(j=>j.Report,data),ct);
        }
        string status="completed";string? error=null;string? result=null;
        try
        {
            var options=JsonSerializer.Deserialize<JobOptions>(job.Config)??throw new InvalidOperationException("Configuración inválida.");
            result=job.Kind=="global"?await global.Run(options,Progress,ct,profiler):JsonSerializer.Serialize(await lab.Run(options,Progress,ct,Checkpoint,profiler));
        }
        catch(OperationCanceledException){status=ct.IsCancellationRequested?"interrupted":"cancelled";error=ct.IsCancellationRequested?"Servidor detenido.":"Cancelado entre pasos; se conservan los pasos terminados.";}
        catch(Exception e){logger.LogError(e,"Simulación {Job} fallida",job.Id);status="failed";error=e.Message;}
        // Use a fresh scope even after a failed transaction. Preserve a partial lab report.
        try
        {
            await using var scope=scopes.CreateAsyncScope();var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
            var row=await db.SimulationJobs.SingleAsync(j=>j.Id==job.Id,CancellationToken.None);
            row.Status=status;row.FinishedUtc=DateTime.UtcNow;row.Error=error;row.PerformanceJson=JsonSerializer.Serialize(profiler.Snapshot());if(result is not null)row.Report=result;
            await db.SaveChangesAsync(CancellationToken.None);
        }
        catch(Exception e){logger.LogError(e,"No se pudo guardar el estado final de {Job}",job.Id);}
    }
}
