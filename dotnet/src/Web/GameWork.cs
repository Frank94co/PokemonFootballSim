using System.Threading.Channels;

namespace PokemonFootballSim.Web;

public sealed record GameWorkState(string Id,string Label,string Status,string Message,DateTimeOffset StartedUtc,DateTimeOffset? FinishedUtc=null);

// One operation at a time. The submitting request hands off the simulation
// lease; the worker owns it until completion, even if the browser disconnects.
// Only completed DB copies and atomic registry writes survive a process restart.
public sealed class GameWork(ILogger<GameWork> logger):BackgroundService
{
    private sealed record Work(string Id,Action Action,IDisposable Lease);
    private readonly Channel<Work> queue=Channel.CreateBounded<Work>(1);
    private readonly object sync=new();
    private GameWorkState? state;
    public GameWorkState? State{get{lock(sync)return state;}}
    public bool TryStart(string label,Action action,IDisposable lease)
    {
        lock(sync)
        {
            if(state?.Status is "queued" or "running")return false;
            string id=Guid.NewGuid().ToString("N");
            if(!queue.Writer.TryWrite(new(id,action,lease)))return false;
            state=new(id,label,"queued","En espera de iniciar.",DateTimeOffset.UtcNow);
            return true;
        }
    }
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        try
        {
            await foreach(var item in queue.Reader.ReadAllAsync(stoppingToken))
            {
                lock(sync)state=state! with{Status="running",Message="Procesando. Puedes salir de esta pantalla; la operación continúa."};
                string status="completed",message="Operación completada.";
                try{item.Action();}
                catch(InvalidOperationException e){status="failed";message=e.Message;logger.LogWarning(e,"Operación de partidas rechazada");}
                catch(Exception e)
                {
                    status="failed";message="La operación no terminó. Revisa el espacio disponible y el registro del servidor.";
                    logger.LogError(e,"Error durante operación de partidas");
                }
                finally
                {
                    // Publish terminal state before releasing the exclusive gate.
                    lock(sync)state=state! with{Status=status,Message=message,FinishedUtc=DateTimeOffset.UtcNow};
                    item.Lease.Dispose();
                }
            }
        }
        catch(OperationCanceledException) when(stoppingToken.IsCancellationRequested){}
        finally
        {
            queue.Writer.TryComplete();
            while(queue.Reader.TryRead(out var remaining))remaining.Lease.Dispose();
        }
    }
}
