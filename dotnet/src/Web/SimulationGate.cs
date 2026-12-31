namespace PokemonFootballSim.Web;

// Serializes mutations in the host while leaving reads and cancellation available.
public sealed class SimulationGate
{
    private readonly SemaphoreSlim _gate=new(1,1);
    public bool Busy=>_gate.CurrentCount==0;
    public IDisposable? TryEnter()=>_gate.Wait(0)?new Lease(_gate):null;
    public async Task<IDisposable> EnterAsync(CancellationToken ct)
    {
        await _gate.WaitAsync(ct);
        return new Lease(_gate);
    }
    private sealed class Lease(SemaphoreSlim gate):IDisposable
    {
        private int _released;
        public void Dispose(){if(Interlocked.Exchange(ref _released,1)==0)gate.Release();}
    }
}
