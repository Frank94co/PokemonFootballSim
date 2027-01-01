using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web;

// Only standalone native C# SQLite snapshots of the current schema are
// supported. The older Python importer is a separate workflow. This is format
// validation for trusted administrator-supplied files, not a malware sandbox.
internal static class NativeSave
{
    public static void Validate(string path)
    {
        try
        {
            using var connection=new SqliteConnection(new SqliteConnectionStringBuilder
                {DataSource=path,Mode=SqliteOpenMode.ReadOnly,Pooling=false}.ToString());
            connection.Open();
            using var cmd=connection.CreateCommand();
            cmd.CommandText="PRAGMA trusted_schema=OFF; PRAGMA query_only=ON";
            cmd.ExecuteNonQuery();
            using var context=new FootballDb(new DbContextOptionsBuilder<FootballDb>().UseSqlite(connection).Options);
            var expected=context.Model.GetEntityTypes().ToDictionary(
                e=>e.GetTableName()!,e=>e.GetProperties().Select(p=>p.GetColumnName(StoreObjectIdentifier.Table(e.GetTableName()!,e.GetSchema()))!).ToHashSet(StringComparer.Ordinal),
                StringComparer.Ordinal);
            var actual=new HashSet<string>(StringComparer.Ordinal);
            cmd.CommandText="PRAGMA main.table_list";
            using(var rows=cmd.ExecuteReader())
            {
                while(rows.Read())
                {
                    string name=rows.GetString(1),kind=rows.GetString(2);
                    if(name.StartsWith("sqlite_",StringComparison.Ordinal))continue;
                    if(kind!="table"||!expected.ContainsKey(name))
                        throw new InvalidOperationException("No se reconoce el esquema SQLite de la versión C# actual (tabla o tipo inesperado).");
                    actual.Add(name);
                }
            }
            if(!actual.SetEquals(expected.Keys))
                throw new InvalidOperationException("La base no contiene todas las tablas C# actuales. Usa el importador Python o actualiza primero la base nativa.");
            cmd.CommandText="SELECT count(*) FROM sqlite_schema WHERE type IN ('trigger','view')";
            if(Convert.ToInt64(cmd.ExecuteScalar())!=0)
                throw new InvalidOperationException("La copia contiene vistas o disparadores no admitidos.");
            foreach(var (table,columns) in expected)
            {
                // Names come from EF metadata, never from uploaded metadata or a request.
                cmd.CommandText="PRAGMA main.table_xinfo(\""+table.Replace("\"","\"\"")+"\")";
                var found=new HashSet<string>(StringComparer.Ordinal);
                using(var rows=cmd.ExecuteReader())
                    while(rows.Read())
                    {
                        if(rows.GetInt32(6)!=0)throw new InvalidOperationException("La copia contiene columnas ocultas o generadas no admitidas.");
                        found.Add(rows.GetString(1));
                    }
                if(!found.SetEquals(columns))
                    throw new InvalidOperationException("El esquema de "+table+" no corresponde a la versión C# actual. Actualiza la base antes de importarla.");
            }
        }
        catch(SqliteException ex)
        {throw new InvalidOperationException("El archivo no es una base SQLite nativa legible o está dañado.",ex);}
    }
}
