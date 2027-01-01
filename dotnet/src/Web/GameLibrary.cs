using System.Text.Json;
using Microsoft.Data.Sqlite;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

public sealed record GameSlot(string Id,string Name,DateTimeOffset CreatedUtc,bool Archived=false);
public sealed record StagedGame(string Name,long Bytes,DateTimeOffset ModifiedUtc,bool Ready);
public sealed record GameBackup(string Kind,string Name,long Bytes,DateTimeOffset CreatedUtc);
public sealed record GameEntry(string Id,string Name,DateTimeOffset CreatedUtc,bool Archived,bool Active,long Bytes,bool Available,IReadOnlyList<GameBackup> Backups);
public sealed record GameManifest(int Version,string ActiveId,List<GameSlot> Games);

// The configured SQLite path is always the original slot and the host-wide lock.
// Additional databases live under a directory owned by the same persistent volume.
public sealed class GameLibrary
{
    public const string OriginalId="original";
    private readonly object sync=new();
    private readonly string original="",root="",manifestPath="",originalBackups="",inbox="";
    private GameManifest? manifest;
    public bool Enabled {get;}
    public bool RestartOnSwitch {get;}
    public string ActiveId {get;}=OriginalId;
    public string? ActiveName {get{lock(sync)return manifest?.Games.FirstOrDefault(x=>x.Id==ActiveId)?.Name;}}
    public string? PendingId {get{lock(sync)return manifest?.ActiveId!=ActiveId?manifest?.ActiveId:null;}}
    private IDisposable? switchLease;
    public GameLibrary(IConfiguration config)
    {
        Enabled=config.GetValue<bool>("Games:Enabled");
        RestartOnSwitch=config.GetValue<bool>("Games:RestartOnSwitch");
        if(!Enabled)return;
        var cs=new SqliteConnectionStringBuilder(SqliteOperations.ConnectionString(config));
        if(!string.Equals(config["Database:Provider"]??"Sqlite","Sqlite",StringComparison.OrdinalIgnoreCase)||
           cs.Mode==SqliteOpenMode.Memory||string.IsNullOrWhiteSpace(cs.DataSource)||cs.DataSource==":memory:"||
           cs.DataSource.StartsWith("file:",StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("El gestor de partidas requiere SQLite persistente.");
        original=Path.GetFullPath(cs.DataSource);
        var parent=Path.GetDirectoryName(original)!;
        root=Path.Combine(parent,Path.GetFileName(original)+".games");
        manifestPath=Path.Combine(root,"games.json");
        originalBackups=Path.GetFullPath(config["Backups:Directory"]??Path.Combine(parent,"backups","automatic"));
        Directory.CreateDirectory(root);
        RequireRegular(root,true);
        inbox=Path.Combine(root,"imports");
        Directory.CreateDirectory(inbox);
        RequireRegular(inbox,true);
        if(File.Exists(manifestPath))
        {
            RequireRegular(manifestPath,false);
            manifest=JsonSerializer.Deserialize<GameManifest>(File.ReadAllText(manifestPath))
                ??throw new InvalidDataException("Registro de partidas inválido.");
            if(manifest.Version!=1||manifest.Games is null||manifest.Games.Count(x=>x.Id==OriginalId)!=1||
               manifest.Games.Select(x=>x.Id).Distinct(StringComparer.Ordinal).Count()!=manifest.Games.Count||
               manifest.Games.Any(x=>!ValidId(x.Id)||string.IsNullOrWhiteSpace(x.Name))||
               !manifest.Games.Any(x=>x.Id==manifest.ActiveId&&!x.Archived))
                throw new InvalidDataException("Registro de partidas inválido.");
            // Never silently create a replacement for a lost historical file.
            RequireRegular(original,false);
        }
        else
        {
            if(!File.Exists(original))
            {
                if(File.Exists(original+"-wal")||File.Exists(original+"-shm"))
                    throw new InvalidDataException("Falta la base original; se conservan sus archivos auxiliares.");
                using var stream=new FileStream(original,FileMode.CreateNew,FileAccess.Write);
            }
            RequireRegular(original,false);
            Save(new(1,OriginalId,[new(OriginalId,"Partida original",DateTimeOffset.UtcNow)]));
        }
        ActiveId=Current.ActiveId;
        var selected=Database(ActiveId);
        RequireRegular(Path.GetDirectoryName(selected)!,true);
        RequireRegular(selected,false);
        // Preserve other SQLite connection settings, changing only the active file.
        cs.DataSource=selected;
        config["ConnectionStrings:Football"]=cs.ToString();
        config["Backups:Directory"]=BackupDirectory(ActiveId);
    }

    private GameManifest Current=>manifest??throw new InvalidOperationException("Gestor de partidas deshabilitado.");
    private static bool ValidId(string id)=>id==OriginalId||Guid.TryParseExact(id,"N",out var guid)&&id==guid.ToString("N");
    private string Database(string id)=>id==OriginalId?original:Path.Combine(root,id,"football.db");
    private string BackupDirectory(string id)=>id==OriginalId?originalBackups:Path.Combine(root,id,"backups","automatic");
    private string ManualDirectory(string id)=>id==OriginalId?Path.Combine(root,"original-manual"):Path.Combine(root,id,"backups","manual");
    private static void RequireRegular(string path,bool directory)
    {
        var attributes=File.GetAttributes(path);
        if(attributes.HasFlag(FileAttributes.ReparsePoint)||attributes.HasFlag(FileAttributes.Directory)!=directory)
            throw new IOException("La ruta de la partida no es un archivo o directorio regular.");
    }
    private static long Length(string path)=>File.Exists(path)?new FileInfo(path).Length:0;
    public string ImportDirectory=>inbox;
    private static bool SafeImportName(string? name)=>name is {Length:>3 and <=120}&&char.IsAsciiLetterOrDigit(name[0])&&name.EndsWith(".db",StringComparison.OrdinalIgnoreCase)&&name.All(ch=>char.IsAsciiLetterOrDigit(ch)||ch is '.' or '-' or '_');
    private static bool HasSidecars(string path)=>new[]{"-wal","-shm","-journal"}.Any(suffix=>File.Exists(path+suffix)||Directory.Exists(path+suffix));
    private void Save(GameManifest value)
    {
        var temp=Path.Combine(root,".manifest-"+Guid.NewGuid().ToString("N")+".tmp");
        try
        {
            using(var output=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
            {JsonSerializer.Serialize(output,value);output.Flush(true);}
            File.Move(temp,manifestPath,overwrite:true);
            manifest=value;
        }
        finally{if(File.Exists(temp))File.Delete(temp);}
    }
    private void RequireCurrent(string expected)
    {
        if(expected!=ActiveId||Current.ActiveId!=ActiveId||switchLease is not null)
            throw new InvalidOperationException("La partida ha cambiado o hay un reinicio pendiente. Recarga la página.");
    }
    public IReadOnlyList<GameEntry> Entries()
    {
        if(!Enabled)return [];
        lock(sync)
        {
            return Current.Games.Select(x=>
            {
                var path=Database(x.Id);
                return new GameEntry(x.Id,x.Name,x.CreatedUtc,x.Archived,x.Id==ActiveId,
                    Length(path)+Length(path+"-wal"),File.Exists(path),ListBackups(x.Id));
            }).OrderByDescending(x=>x.Active).ThenBy(x=>x.Archived).ThenByDescending(x=>x.CreatedUtc).ToList();
        }
    }
    public IReadOnlyList<StagedGame> Staged()
    {
        if(!Enabled)return [];
        RequireRegular(root,true);RequireRegular(inbox,true);
        var result=new List<StagedGame>();
        foreach(var path in Directory.EnumerateFiles(inbox,"*",SearchOption.TopDirectoryOnly))
        {
            if(!SafeImportName(Path.GetFileName(path)))continue;
            try
            {
                RequireRegular(path,false);
                var file=new FileInfo(path);
                result.Add(new(file.Name,file.Length,file.LastWriteTimeUtc,file.Length>0&&!HasSidecars(path)));
            }
            catch(IOException){/* Unavailable or non-regular entries are never offered. */}
            catch(UnauthorizedAccessException){}
        }
        return result.OrderBy(x=>x.Name,StringComparer.Ordinal).ToArray();
    }
    public void Import(string expected,string? staged,string? name)
    {
        string source,newName,newId,target;
        lock(sync)
        {
            RequireCurrent(expected);newName=NewName(name);
            if(!SafeImportName(staged))throw new InvalidOperationException("Selecciona un nombre de archivo válido de la carpeta de recepción.");
            RequireRegular(root,true);RequireRegular(inbox,true);
            source=Path.Combine(inbox,staged!);
            RequireRegular(source,false);
            if(HasSidecars(source)||Length(source)==0)throw new InvalidOperationException("La base debe ser una copia SQLite autónoma, no estar en uso ni tener archivos WAL, SHM o journal.");
            RequireSpace(source);
            newId=Guid.NewGuid().ToString("N");target=Database(newId);
        }
        // The administrator must publish a completely transferred immutable file
        // by renaming a .part file. Check metadata before/after copying.
        using var input=new FileStream(source,FileMode.Open,FileAccess.Read,FileShare.Read);
        long bytes=input.Length;var modified=File.GetLastWriteTimeUtc(source);
        NativeSave.Validate(source);
        PublishCopy(expected,newName,newId,source,target,()=>
        {
            if(Length(source)!=bytes||File.GetLastWriteTimeUtc(source)!=modified||HasSidecars(source))
                throw new InvalidOperationException("El archivo de recepción cambió durante la copia; vuelve a transferirlo.");
            NativeSave.Validate(target);
        });
    }
    public void Create(string expected,string? name)
    {
        name=name?.Trim();
        if(string.IsNullOrWhiteSpace(name)||name.Length>60||name.Any(char.IsControl))
            throw new InvalidOperationException("Introduce un nombre de partida de 1 a 60 caracteres.");
        lock(sync)
        {
            RequireCurrent(expected);
            if(Current.Games.Count>=100)throw new InvalidOperationException("Límite de 100 partidas.");
            if(Current.Games.Any(x=>string.Equals(x.Name,name,StringComparison.OrdinalIgnoreCase)))
                throw new InvalidOperationException("Ya existe una partida con ese nombre.");
            var id=Guid.NewGuid().ToString("N");
            var path=Database(id);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            using(var file=new FileStream(path,FileMode.CreateNew,FileAccess.Write)){}
            // A failure leaves the new directory unlisted; neither the original nor any other save is modified.
            Save(Current with{Games=[..Current.Games,new(id,name,DateTimeOffset.UtcNow)]});
        }
    }
    public void Rename(string expected,string id,string? name)
    {
        name=name?.Trim();
        if(string.IsNullOrWhiteSpace(name)||name.Length>60||name.Any(char.IsControl))
            throw new InvalidOperationException("Introduce un nombre de partida de 1 a 60 caracteres.");
        lock(sync)
        {
            RequireCurrent(expected);
            if(!Current.Games.Any(x=>x.Id==id))throw new InvalidOperationException("Partida no encontrada.");
            if(Current.Games.Any(x=>x.Id!=id&&string.Equals(x.Name,name,StringComparison.OrdinalIgnoreCase)))
                throw new InvalidOperationException("Ya existe una partida con ese nombre.");
            Save(Current with{Games=Current.Games.Select(x=>x.Id==id?x with{Name=name}:x).ToList()});
        }
    }
    public void Archive(string expected,string id,bool archived)
    {
        lock(sync)
        {
            RequireCurrent(expected);
            if(id==ActiveId)throw new InvalidOperationException("No se puede archivar la partida activa.");
            if(!Current.Games.Any(x=>x.Id==id))throw new InvalidOperationException("Partida no encontrada.");
            Save(Current with{Games=Current.Games.Select(x=>x.Id==id?x with{Archived=archived}:x).ToList()});
        }
    }

    // All expensive mutations run under the host-wide SimulationGate, but do
    // not hold the manifest lock during SQLite I/O (navigation remains responsive).
    private GameSlot RequireSlot(string id)
    {
        if(!ValidId(id))throw new InvalidOperationException("Partida no encontrada.");
        return Current.Games.SingleOrDefault(x=>x.Id==id)??throw new InvalidOperationException("Partida no encontrada.");
    }
    private string NewName(string? name)
    {
        name=name?.Trim();
        if(string.IsNullOrWhiteSpace(name)||name.Length>60||name.Any(char.IsControl))
            throw new InvalidOperationException("Introduce un nombre de partida de 1 a 60 caracteres.");
        if(Current.Games.Count>=100)throw new InvalidOperationException("Límite de 100 partidas.");
        if(Current.Games.Any(x=>string.Equals(x.Name,name,StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException("Ya existe una partida con ese nombre.");
        return name;
    }
    private void ValidateBackupDirectory(string id,string directory)
    {
        RequireRegular(root,true);
        if(id!=OriginalId)
        {
            RequireRegular(Path.Combine(root,id),true);
            var parent=Path.Combine(root,id,"backups");
            if(Directory.Exists(parent))RequireRegular(parent,true);
        }
        if(Directory.Exists(directory))RequireRegular(directory,true);
    }
    private IReadOnlyList<GameBackup> ListBackups(string id)
    {
        var result=new List<GameBackup>();
        foreach(var (kind,dir) in new[]{("automatic",BackupDirectory(id)),("manual",ManualDirectory(id))})
        {
            if(!Directory.Exists(dir))continue;
            ValidateBackupDirectory(id,dir);
            var paths=kind=="automatic"?BackupRotation.Existing(dir):
                Directory.EnumerateFiles(dir,"pfs-manual-*.db",SearchOption.TopDirectoryOnly)
                .Where(x=>Guid.TryParseExact(Path.GetFileNameWithoutExtension(x)["pfs-manual-".Length..],"N",out _)).ToArray();
            foreach(var path in paths)
            {
                try
                {
                    RequireRegular(path,false);
                    var file=new FileInfo(path);
                    result.Add(new(kind,file.Name,file.Length,file.LastWriteTimeUtc));
                }
                catch(FileNotFoundException){/* An automatic rotation may remove this entry. */}
            }
        }
        return result.OrderByDescending(x=>x.CreatedUtc).ThenBy(x=>x.Name,StringComparer.Ordinal).ToArray();
    }
    public long? FreeBytes()
    {
        if(!Enabled)return null;
        try
        {
            var comparison=OperatingSystem.IsWindows()?StringComparison.OrdinalIgnoreCase:StringComparison.Ordinal;
            var path=Path.GetFullPath(root);
            var match=DriveInfo.GetDrives().Where(d=>path.Equals(Path.TrimEndingDirectorySeparator(d.Name),comparison)||
                path.StartsWith(Path.TrimEndingDirectorySeparator(d.Name)+Path.DirectorySeparatorChar,comparison)||
                path.StartsWith(d.Name,comparison)&&d.Name==Path.GetPathRoot(path))
                .OrderByDescending(d=>d.Name.Length).FirstOrDefault();
            return match?.AvailableFreeSpace;
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException){return null;}
    }
    private void RequireSpace(string source)
    {
        long estimate=Length(source)+Length(source+"-wal");
        if(FreeBytes() is long free&&free<estimate+256L*1024*1024)
            throw new InvalidOperationException("Espacio insuficiente para la copia y la reserva de 256 MiB.");
    }
    private string SourceDatabase(string id)
    {
        var path=Database(id);
        RequireRegular(Path.GetDirectoryName(path)!,true);
        RequireRegular(path,false);
        return path;
    }
    private static void CopyVerified(string source,string target)
    {
        SqliteOperations.Backup(source,target);
        if(!OperatingSystem.IsWindows())File.SetUnixFileMode(target,UnixFileMode.UserRead|UnixFileMode.UserWrite);
    }
    public void ManualBackup(string expected,string id)
    {
        string source,directory;
        lock(sync)
        {
            RequireCurrent(expected);RequireSlot(id);
            source=SourceDatabase(id);
            directory=ManualDirectory(id);
            ValidateBackupDirectory(id,directory);
            RequireSpace(source);
        }
        Directory.CreateDirectory(directory);
        ValidateBackupDirectory(id,directory);
        CopyVerified(source,Path.Combine(directory,"pfs-manual-"+Guid.NewGuid().ToString("N")+".db"));
    }
    private static void InterruptCopiedJobs(string target)
    {
        using var db=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=target,Mode=SqliteOpenMode.ReadWrite,Pooling=false}.ToString());
        db.Open();
        using var cmd=db.CreateCommand();
        cmd.CommandText="SELECT count(*) FROM sqlite_master WHERE type='table' AND name='SimulationJobs'";
        if(Convert.ToInt64(cmd.ExecuteScalar())==0)return; // an uninitialized blank save
        cmd.CommandText="UPDATE SimulationJobs SET Status='interrupted',CancelRequested=1,FinishedUtc=$now,Error='Partida copiada: no se reanudan trabajos pendientes.' WHERE Status IN ('queued','running')";
        cmd.Parameters.AddWithValue("$now",DateTime.UtcNow);
        cmd.ExecuteNonQuery();
        cmd.Parameters.Clear();
        cmd.CommandText="PRAGMA journal_mode=DELETE";
        cmd.ExecuteScalar();
    }
    public FileStream? OpenBackup(string id,string? kind,string? name)
    {
        if(!Enabled||!ValidId(id)||kind is not ("automatic" or "manual")||string.IsNullOrEmpty(name))return null;
        lock(sync)
        {
            if(!Current.Games.Any(x=>x.Id==id))return null;
            var entry=ListBackups(id).SingleOrDefault(x=>x.Kind==kind&&x.Name==name);
            if(entry is null)return null;
            var directory=kind=="manual"?ManualDirectory(id):BackupDirectory(id);
            ValidateBackupDirectory(id,directory);
            var path=Path.Combine(directory,entry.Name);
            try{RequireRegular(path,false);return new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read|FileShare.Delete);}
            catch(FileNotFoundException){return null;}
        }
    }
    public void Duplicate(string expected,string id,string? name)=>CopyGame(expected,id,name,null,null);
    public void Restore(string expected,string id,string? name,string? kind,string? backup)
    {
        if(kind is not ("automatic" or "manual")||string.IsNullOrEmpty(backup))
            throw new InvalidOperationException("Selecciona una copia válida.");
        CopyGame(expected,id,name,kind,backup);
    }
    private void CopyGame(string expected,string id,string? name,string? kind,string? backup)
    {
        string source,target,newName,newId;
        lock(sync)
        {
            RequireCurrent(expected);RequireSlot(id);newName=NewName(name);
            if(kind is null)source=SourceDatabase(id);
            else
            {
                var entry=ListBackups(id).SingleOrDefault(x=>x.Kind==kind&&x.Name==backup)
                    ??throw new InvalidOperationException("La copia ya no está disponible.");
                var dir=kind=="manual"?ManualDirectory(id):BackupDirectory(id);
                ValidateBackupDirectory(id,dir);
                source=Path.Combine(dir,entry.Name);
                RequireRegular(source,false);
            }
            RequireSpace(source);
            newId=Guid.NewGuid().ToString("N");
            target=Database(newId);
        }
        PublishCopy(expected,newName,newId,source,target,null);
    }
    private void PublishCopy(string expected,string newName,string newId,string source,string target,Action? validate)
    {
        string folder=Path.GetDirectoryName(target)!;
        if(Directory.Exists(folder))throw new IOException("El directorio de destino ya existe.");
        Directory.CreateDirectory(folder);
        try
        {
            CopyVerified(source,target);
            validate?.Invoke();
            InterruptCopiedJobs(target);
            lock(sync)
            {
                RequireCurrent(expected);NewName(newName);
                Save(Current with{Games=[..Current.Games,new(newId,newName,DateTimeOffset.UtcNow)]});
            }
        }
        catch
        {
            // Only our new, unpublished UUID directory can be removed on failure.
            if(Directory.Exists(folder))Directory.Delete(folder,true);
            throw;
        }
    }
    private static void ValidateDeletionTree(string directory)
    {
        RequireRegular(directory,true);
        foreach(var entry in Directory.EnumerateFileSystemEntries(directory))
        {
            var attributes=File.GetAttributes(entry);
            if(attributes.HasFlag(FileAttributes.ReparsePoint))throw new IOException("No se eliminan enlaces o puntos de montaje.");
            if(attributes.HasFlag(FileAttributes.Directory))ValidateDeletionTree(entry);
        }
    }
    public void DeleteArchived(string expected,string id,string? confirmName,string? confirmation)
    {
        string folder;
        lock(sync)
        {
            RequireCurrent(expected);
            var slot=RequireSlot(id);
            if(id==OriginalId||id==ActiveId||!slot.Archived)
                throw new InvalidOperationException("Solo se eliminan partidas archivadas, nunca la original ni la activa.");
            if(confirmation!="ELIMINAR"||!string.Equals(confirmName,slot.Name,StringComparison.Ordinal))
                throw new InvalidOperationException("Confirma el nombre exacto y escribe ELIMINAR.");
            folder=Path.Combine(root,id);
            if(!Directory.Exists(folder))throw new InvalidOperationException("No se encuentra el directorio; revisa el almacenamiento.");
            ValidateDeletionTree(folder);
            var lockPath=Database(id)+".pfs-lock";
            // Reject a cooperating external process already using this inactive save.
            using(var lease=new FileStream(lockPath,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){}
            // Commit invisibility BEFORE deleting any data. A crash can leave an
            // unlisted directory, but cannot leave a listed, partially erased save.
            Save(Current with{Games=Current.Games.Where(x=>x.Id!=id).ToList()});
        }
        try{Directory.Delete(folder,true);}
        catch(Exception e) when(e is IOException or UnauthorizedAccessException)
        {throw new InvalidOperationException("La partida se retiró del registro, pero quedan archivos sin borrar. Revisa el almacenamiento del servidor.",e);}
    }
    public void Activate(string expected,string id,IDisposable lease)
    {
        lock(sync)
        {
            RequireCurrent(expected);
            var target=Current.Games.SingleOrDefault(x=>x.Id==id&&!x.Archived);
            if(target is null||id==ActiveId)throw new InvalidOperationException("Selecciona otra partida disponible y no archivada.");
            var path=Database(id);
            RequireRegular(Path.GetDirectoryName(path)!,true);
            RequireRegular(path,false);
            Save(Current with{ActiveId=id});
            // Keep all simulation writers blocked until this process exits.
            switchLease=lease;
        }
    }
}
