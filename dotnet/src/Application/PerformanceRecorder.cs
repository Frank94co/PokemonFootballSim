using System.Diagnostics;
using System.Runtime.InteropServices;

namespace PokemonFootballSim.Application;

public sealed record PerformanceMetrics(double WallMs,double? CpuMs,long? PeakRssBytes,long? PeakPrivateBytes,
    long PeakManagedBytes,long AllocatedBytes,int Gen0,int Gen1,int Gen2,int Samples);
public sealed record PerformancePhase(string Phase,PerformanceMetrics Metrics);
public sealed record PerformanceReport(int SchemaVersion,DateTimeOffset StartedUtc,string Runtime,string Architecture,
    string OperatingSystem,int LogicalProcessors,long GcAvailableBytes,int SamplingIntervalMs,
    PerformanceMetrics Total,IReadOnlyList<PerformancePhase> Phases);

/// <summary>Process-wide measurements, including web requests during the job.
/// Samples every 500ms and at phase boundaries; peaks are sampled, not absolute.
/// No forced GC and no influence on the simulation's random source.</summary>
public sealed class PerformanceRecorder : IAsyncDisposable
{
    public const int IntervalMs=500;
    private readonly object sync=new();
    private readonly Stopwatch clock=Stopwatch.StartNew();
    private readonly DateTimeOffset startedUtc=DateTimeOffset.UtcNow;
    private readonly Process process=Process.GetCurrentProcess();
    private readonly CancellationTokenSource stop=new();
    private readonly List<PerformancePhase> finished=[];
    private readonly List<Frame> active=[];
    private readonly Frame total;
    private readonly Task sampler;

    private sealed record Sample(double WallMs,double? CpuMs,long? Rss,long? Private,long Managed,long Allocated,int G0,int G1,int G2);
    private sealed class Frame(string name,Sample start)
    {
        public string Name {get;}=name;
        public Sample Start {get;}=start;
        public long? Rss {get;private set;}=start.Rss;
        public long? Private {get;private set;}=start.Private;
        public long Managed {get;private set;}=start.Managed;
        public int Samples {get;private set;}=1;
        public void Observe(Sample s)
        {
            if(s.Rss is long rss)Rss=Math.Max(Rss??0,rss);
            if(s.Private is long mem)Private=Math.Max(Private??0,mem);
            Managed=Math.Max(Managed,s.Managed);Samples++;
        }
        public PerformanceMetrics Metrics(Sample end)=>new(
            Math.Max(0,end.WallMs-Start.WallMs),end.CpuMs is double cpu&&Start.CpuMs is double initial?Math.Max(0,cpu-initial):null,
            Rss,Private,Managed,Math.Max(0,end.Allocated-Start.Allocated),
            end.G0-Start.G0,end.G1-Start.G1,end.G2-Start.G2,Samples);
    }
    public PerformanceRecorder()
    {
        total=new("Total",Read());
        sampler=Task.Run(SampleLoop);
    }
    private Sample Read()
    {
        double? cpu=null;long? rss=null,privateBytes=null;
        try{process.Refresh();cpu=process.TotalProcessorTime.TotalMilliseconds;rss=process.WorkingSet64;privateBytes=process.PrivateMemorySize64;}
        catch(Exception ex) when(ex is InvalidOperationException or System.ComponentModel.Win32Exception or NotSupportedException){ }
        return new(clock.Elapsed.TotalMilliseconds,cpu,rss,privateBytes,GC.GetTotalMemory(false),GC.GetTotalAllocatedBytes(false),
            GC.CollectionCount(0),GC.CollectionCount(1),GC.CollectionCount(2));
    }
    private Sample Observe()
    {
        var s=Read();total.Observe(s);foreach(var frame in active)frame.Observe(s);return s;
    }
    private async Task SampleLoop()
    {
        try
        {
            while(true){await Task.Delay(IntervalMs,stop.Token);lock(sync)Observe();}
        }
        catch(OperationCanceledException) when(stop.IsCancellationRequested){ }
    }
    public IDisposable Begin(string phase)
    {
        lock(sync)
        {
            var s=Observe();
            // Parent phases include their children; callers must not sum them.
            var frame=new Frame(active.Count==0?phase:active[^1].Name+" / "+phase,s);
            active.Add(frame);return new Lease(this,frame);
        }
    }
    private void End(Frame frame)
    {
        lock(sync)
        {
            var s=Observe();
            if(active.Remove(frame))finished.Add(new(frame.Name,frame.Metrics(s)));
        }
    }
    private sealed class Lease(PerformanceRecorder owner,Frame frame):IDisposable
    {
        private bool ended;
        public void Dispose(){if(!ended){ended=true;owner.End(frame);}}
    }
    public PerformanceReport Snapshot()
    {
        lock(sync)
        {
            var s=Observe();
            return new(1,startedUtc,RuntimeInformation.FrameworkDescription,RuntimeInformation.ProcessArchitecture.ToString(),
                RuntimeInformation.OSDescription,Environment.ProcessorCount,GC.GetGCMemoryInfo().TotalAvailableMemoryBytes,
                IntervalMs,total.Metrics(s),finished.ToArray());
        }
    }
    public async ValueTask DisposeAsync()
    {
        await stop.CancelAsync();await sampler;stop.Dispose();process.Dispose();
    }
}
