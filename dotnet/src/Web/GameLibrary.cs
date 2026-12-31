using System.Text.Json;
using Microsoft.Data.Sqlite;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

public sealed record GameSlot(string Id,string Name,DateTimeOffset CreatedUtc,bool Archived=false);
public sealed record GameEntry(string Id,string Name,DateTimeOffset CreatedUtc,bool Archived,bool Active,long Bytes,bool Available);
public sealed record GameManifest(int Version,string ActiveId,List<GameSlot> Games);

// The configured SQLite path is always the original slot and the host-wide lock.
// Additional databases live under a directory owned by the same persistent volume.
public sealed class GameLibrary
{
    public const string OriginalId="original";
    private readonly object sync=new();
    private readonly string original="",root="",manifestPath="",originalBackups="";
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
    private static void RequireRegular(string path,bool directory)
    {
        var attributes=File.GetAttributes(path);
        if(attributes.HasFlag(FileAttributes.ReparsePoint)||attributes.HasFlag(FileAttributes.Directory)!=directory)
            throw new IOException("La ruta de la partida no es un archivo o directorio regular.");
    }
    private static long Length(string path)=>File.Exists(path)?new FileInfo(path).Length:0;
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
                    Length(path)+Length(path+"-wal"),File.Exists(path));
            }).OrderByDescending(x=>x.Active).ThenBy(x=>x.Archived).ThenByDescending(x=>x.CreatedUtc).ToList();
        }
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
