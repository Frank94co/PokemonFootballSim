using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;

namespace PokemonFootballSim.Infrastructure;

public static class SqliteOperations
{
    public static string ConnectionString(IConfiguration config)
    {
        var configured=config.GetConnectionString("Football");
        if(!string.IsNullOrWhiteSpace(configured))return configured;
        var directory=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PokemonFootballSim","v2");
        Directory.CreateDirectory(directory);
        return new SqliteConnectionStringBuilder{DataSource=Path.Combine(directory,"football-v2.db")}.ToString();
    }

    // One cooperating application/Worker process per file. Do not delete the
    // lock file while the app is running; the OS releases the open handle.
    public static IDisposable? AcquireHostLease(IConfiguration config,bool requirePersistent=false)
    {
        if(!string.Equals(config["Database:Provider"]??"Sqlite","Sqlite",StringComparison.OrdinalIgnoreCase))return null;
        var cs=new SqliteConnectionStringBuilder(ConnectionString(config));
        if(cs.Mode==SqliteOpenMode.Memory||cs.DataSource==":memory:"||string.IsNullOrWhiteSpace(cs.DataSource))
        {
            if(requirePersistent)throw new InvalidOperationException("El modo público requiere SQLite persistente.");
            return null;
        }
        if(cs.DataSource.StartsWith("file:",StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Usa una ruta de archivo SQLite normal, no una URI.");
        var lockPath=Path.GetFullPath(cs.DataSource)+".pfs-lock";
        try{return new FileStream(lockPath,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);}
        catch(IOException ex){throw new InvalidOperationException("La base SQLite está en uso por otro proceso de PFS o no admite un bloqueo exclusivo.",ex);}
    }

    public static void Backup(string source,string destination)
    {
        source=Path.GetFullPath(source);destination=Path.GetFullPath(destination);
        if(!File.Exists(source))throw new FileNotFoundException("La base de origen no existe.");
        if(File.Exists(destination)||Directory.Exists(destination))throw new IOException("El destino ya existe; no se sobrescribe.");
        Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
        var temp=destination+"."+Guid.NewGuid().ToString("N")+".tmp";
        try
        {
            using(var input=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=source,Mode=SqliteOpenMode.ReadOnly,Pooling=false}.ToString()))
            using(var output=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=temp,Mode=SqliteOpenMode.ReadWriteCreate,Pooling=false}.ToString()))
            {
                input.Open();output.Open();
                input.BackupDatabase(output);
                using var check=output.CreateCommand();check.CommandText="PRAGMA quick_check";
                using var rows=check.ExecuteReader();
                if(!rows.Read()||rows.GetString(0)!="ok"||rows.Read())throw new InvalidDataException("La copia no superó quick_check.");
            }
            File.Move(temp,destination,overwrite:false);
        }
        finally
        {
            foreach(var file in new[]{temp,temp+"-journal",temp+"-wal",temp+"-shm"})
                if(File.Exists(file))File.Delete(file);
        }
    }
}
