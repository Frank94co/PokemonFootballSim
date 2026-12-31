using System.Diagnostics;
using System.Runtime.InteropServices;
using Microsoft.Data.Sqlite;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

public sealed record BackupEntry(string Name,long Bytes,DateTime ModifiedUtc);
public sealed record ResourceStatus(DateTimeOffset SampledUtc,TimeSpan Uptime,string Runtime,string Architecture,
    int LogicalProcessors,double? CpuCores,long WorkingSet,long ManagedHeap,long GcBudget,
    long? ContainerMemory,long? ContainerLimit,double? ContainerCpuLimit,
    long? DatabaseBytes,long? WalBytes,long? DiskAvailable,long? DiskTotal);

public sealed class ServerControl
{
    private readonly object sync=new();
    private readonly Stopwatch clock=Stopwatch.StartNew();
    private double? previousCpu,previousWall;
    public string? DatabasePath {get;}
    public string? BackupDirectory {get;}
    private string? Marker=>DatabasePath is null?null:DatabasePath+".maintenance";
    public bool Maintenance=>Marker is {} path&&File.Exists(path);
    public bool CanMaintain=>Marker is not null;
    public bool AutomaticBackups {get;}
    public int BackupHours {get;}
    public int BackupKeep {get;}
    private DateTimeOffset? lastAttempt;
    private bool? lastSucceeded;
    public ServerControl(IConfiguration configuration)
    {
        AutomaticBackups=configuration.GetValue<bool>("Backups:Enabled");
        BackupHours=configuration.GetValue("Backups:IntervalHours",24);
        BackupKeep=configuration.GetValue("Backups:Keep",3);
        if(!string.Equals(configuration["Database:Provider"]??"Sqlite","Sqlite",StringComparison.OrdinalIgnoreCase))return;
        var cs=new SqliteConnectionStringBuilder(SqliteOperations.ConnectionString(configuration));
        if(cs.Mode==SqliteOpenMode.Memory||cs.DataSource==":memory:"||string.IsNullOrWhiteSpace(cs.DataSource)||cs.DataSource.StartsWith("file:",StringComparison.OrdinalIgnoreCase))return;
        DatabasePath=Path.GetFullPath(cs.DataSource);
        BackupDirectory=Path.GetFullPath(configuration["Backups:Directory"]??Path.Combine(Path.GetDirectoryName(DatabasePath)!,"backups","automatic"));
    }
    public void SetMaintenance(bool enabled)
    {
        var path=Marker??throw new InvalidOperationException("Se necesita una base SQLite persistente.");
        lock(sync)
        {
            if(enabled){using var marker=new FileStream(path,FileMode.OpenOrCreate,FileAccess.Write,FileShare.Read);}
            else File.Delete(path);
        }
    }
    public void BackupFinished(bool success){lock(sync){lastAttempt=DateTimeOffset.UtcNow;lastSucceeded=success;}}
    public (DateTimeOffset? At,bool? Success) BackupAttempt(){lock(sync)return(lastAttempt,lastSucceeded);}
    public IReadOnlyList<BackupEntry> Backups()
    {
        if(BackupDirectory is null)return [];
        var result=new List<BackupEntry>();
        foreach(var path in BackupRotation.Existing(BackupDirectory))
        {
            try
            {
                var f=new FileInfo(path);
                if(f.Exists&&!f.Attributes.HasFlag(FileAttributes.ReparsePoint))result.Add(new(f.Name,f.Length,f.LastWriteTimeUtc));
            }
            catch(FileNotFoundException){ } // Rotation completed after enumeration.
        }
        return result;
    }
    // Only a regular file from the rotation inventory, never a caller-supplied path.
    public FileStream? OpenBackup(string? name)
    {
        if(BackupDirectory is null||name is null||!Backups().Any(b=>string.Equals(b.Name,name,StringComparison.Ordinal)))return null;
        try{return new FileStream(Path.Combine(BackupDirectory,name),FileMode.Open,FileAccess.Read,FileShare.Read|FileShare.Delete,65536,FileOptions.Asynchronous|FileOptions.SequentialScan);}
        catch(FileNotFoundException){return null;}
    }
    private static long? Size(string? path)
    {
        if(path is null)return null;
        try{var f=new FileInfo(path);return f.Exists?f.Length:0;}catch(IOException){return null;}
    }
    private static string? Cgroup(string name)
    {
        if(!OperatingSystem.IsLinux())return null;
        try{return File.ReadAllText("/sys/fs/cgroup/"+name).Trim();}
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException){return null;}
    }
    private static long? Number(string? value)=>long.TryParse(value,out long n)&&n>=0?n:null;
    private static double? CpuLimit()
    {
        var parts=Cgroup("cpu.max")?.Split(' ',StringSplitOptions.RemoveEmptyEntries);
        return parts is {Length:2}&&Number(parts[0]) is long quota&&Number(parts[1]) is long period&&period>0?(double)quota/period:null;
    }
    public ResourceStatus Sample()
    {
        lock(sync)
        {
            using var p=Process.GetCurrentProcess();
            var wall=clock.Elapsed.TotalMilliseconds;
            double cpu=p.TotalProcessorTime.TotalMilliseconds;
            double? cores=previousCpu is double c&&previousWall is double w&&wall-w>=1000?Math.Max(0,(cpu-c)/(wall-w)):null;
            // Do not let frequent refreshes reset a measurement interval below one second.
            if(previousWall is null||wall-previousWall>=1000){previousCpu=cpu;previousWall=wall;}
            long? free=null,total=null;
            if(DatabasePath is {} path)
            {
                try
                {
                    var comparison=OperatingSystem.IsWindows()?StringComparison.OrdinalIgnoreCase:StringComparison.Ordinal;
                    var drive=DriveInfo.GetDrives().Where(d=>path.StartsWith(d.RootDirectory.FullName,comparison)&&d.IsReady)
                        .OrderByDescending(d=>d.RootDirectory.FullName.Length).FirstOrDefault();
                    if(drive is not null){free=drive.AvailableFreeSpace;total=drive.TotalSize;}
                }
                catch(Exception ex) when(ex is IOException or UnauthorizedAccessException){ }
            }
            return new(DateTimeOffset.UtcNow,clock.Elapsed,RuntimeInformation.FrameworkDescription,RuntimeInformation.ProcessArchitecture.ToString(),
                Environment.ProcessorCount,cores,p.WorkingSet64,GC.GetTotalMemory(false),GC.GetGCMemoryInfo().TotalAvailableMemoryBytes,
                Number(Cgroup("memory.current")),Number(Cgroup("memory.max")),CpuLimit(),Size(DatabasePath),Size(DatabasePath is null?null:DatabasePath+"-wal"),free,total);
        }
    }
}
