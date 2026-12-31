using Microsoft.Data.Sqlite;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

// Runs in the same process and uses the simulation gate. SQLite's online backup
// handles concurrent readers and verifies the new file before retention.
public sealed class AutomaticBackupWorker(IConfiguration configuration,SimulationGate gate,ServerControl control,ILogger<AutomaticBackupWorker> logger):BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if(!configuration.GetValue<bool>("Backups:Enabled"))return;
        var provider=configuration["Database:Provider"]??"Sqlite";
        var cs=new SqliteConnectionStringBuilder(SqliteOperations.ConnectionString(configuration));
        if(!provider.Equals("Sqlite",StringComparison.OrdinalIgnoreCase)||cs.Mode==SqliteOpenMode.Memory||cs.DataSource==":memory:"||
            string.IsNullOrWhiteSpace(cs.DataSource)||cs.DataSource.StartsWith("file:",StringComparison.OrdinalIgnoreCase))
        {logger.LogError("Backups automáticos requieren un archivo SQLite persistente.");return;}
        var source=Path.GetFullPath(cs.DataSource);
        var directory=Path.GetFullPath(configuration["Backups:Directory"]??Path.Combine(Path.GetDirectoryName(source)!,"backups","automatic"));
        int hours=configuration.GetValue("Backups:IntervalHours",24),keep=configuration.GetValue("Backups:Keep",3);
        if(hours is <1 or >168||keep is <1 or >30)
        {logger.LogError("Configuración de backups inválida: intervalo 1–168 h, retención 1–30.");return;}
        var interval=TimeSpan.FromHours(hours);
        try
        {
            while(!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    var latest=BackupRotation.Existing(directory).FirstOrDefault();
                    if(latest is null||DateTime.UtcNow-File.GetLastWriteTimeUtc(latest)>=interval)
                    {
                        using var lease=gate.TryEnter();
                        if(lease is null)
                        {
                            // At startup the job poll can briefly own the gate. Do not
                            // defer an overdue first backup for an entire minute.
                            await Task.Delay(TimeSpan.FromSeconds(5),stoppingToken);
                            continue;
                        }
                        var copy=BackupRotation.Run(source,directory,keep);
                        control.BackupFinished(true);
                        logger.LogInformation("Backup automático verificado: {Name}",Path.GetFileName(copy));
                    }
                }
                catch(OperationCanceledException) when(stoppingToken.IsCancellationRequested){break;}
                catch(Exception ex){control.BackupFinished(false);logger.LogError(ex,"Falló el backup automático; se conservan las copias anteriores.");}
                await Task.Delay(TimeSpan.FromMinutes(1),stoppingToken);
            }
        }
        catch(OperationCanceledException) when(stoppingToken.IsCancellationRequested){ }
    }
}
