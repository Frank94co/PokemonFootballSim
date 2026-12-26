using Microsoft.EntityFrameworkCore;
using Microsoft.Data.Sqlite;
using System.Data.Common;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using PokemonFootballSim.Application;

namespace PokemonFootballSim.Infrastructure;

public static class DatabaseSetup
{
    public static IServiceCollection AddFootball(this IServiceCollection services,IConfiguration config)
    {
        var provider=config["Database:Provider"]??"Sqlite";
        var connection=config.GetConnectionString("Football");
        services.AddDbContext<FootballDb>(options=>
        {
            if(provider.Equals("Sqlite",StringComparison.OrdinalIgnoreCase))
            {
                if(string.IsNullOrWhiteSpace(connection))
                {
                    var directory=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PokemonFootballSim","v2");
                    Directory.CreateDirectory(directory);
                    connection=$"Data Source={Path.Combine(directory,"football-v2.db")}";
                }
                options.UseSqlite(connection);
            }
            else if(provider.Equals("SqlServer",StringComparison.OrdinalIgnoreCase))
                options.UseSqlServer(connection??throw new InvalidOperationException("Falta ConnectionStrings:Football"));
            else throw new InvalidOperationException($"Proveedor de base de datos no reconocido: {provider}");
        });
        services.AddSingleton(new Catalog(Path.Combine(AppContext.BaseDirectory,"Catalogs")));
        services.AddScoped<ICourseStore,EfCourseStore>();
        services.AddScoped<CourseService>();
        services.AddScoped<IFifpStore,EfFifpStore>();
        services.AddScoped<FifpService>();
        return services;
    }
    public static async Task InitializeFootball(this IServiceProvider services,CancellationToken ct=default)
    {
        await using var scope=services.CreateAsyncScope();
        var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
        // EnsureCreated handles a new database; upgrade alpha.1 using nullable, additive
        // columns only. Existing courses and results are not reconstructed.
        await db.Database.EnsureCreatedAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        try
        {
            var connection=db.Database.GetDbConnection();
            if(connection is SqliteConnection sqlite)
            {
                await using var tx=sqlite.BeginTransaction(deferred:false);
                await AddSqliteColumn(connection,tx,"Courses","PreviousCourseId","TEXT",ct);
                await AddSqliteColumn(connection,tx,"Courses","ManagementJson","TEXT",ct);
                await AddSqliteColumn(connection,tx,"Teams","Territory","TEXT",ct);
                await AddSqliteColumn(connection,tx,"Teams","Side","TEXT",ct);
                await Execute(connection,tx,"CREATE TABLE IF NOT EXISTS FifpEditions (Id TEXT NOT NULL PRIMARY KEY, Kind TEXT NOT NULL, Gender INTEGER NOT NULL, Year INTEGER NOT NULL, Seed INTEGER NOT NULL, Payload TEXT NOT NULL)",ct);
                await Execute(connection,tx,"CREATE UNIQUE INDEX IF NOT EXISTS IX_FifpEditions_Kind_Gender_Year ON FifpEditions(Kind,Gender,Year)",ct);
                await tx.CommitAsync(ct);
            }
            else
            {
                // SQL Server is optional; use a new dedicated database, never the Python schema.
                await using var tx=await connection.BeginTransactionAsync(ct);
                await Execute(connection,tx,"IF COL_LENGTH('dbo.Courses','PreviousCourseId') IS NULL ALTER TABLE dbo.Courses ADD PreviousCourseId uniqueidentifier NULL",ct);
                await Execute(connection,tx,"IF COL_LENGTH('dbo.Courses','ManagementJson') IS NULL ALTER TABLE dbo.Courses ADD ManagementJson nvarchar(max) NULL",ct);
                await Execute(connection,tx,"IF COL_LENGTH('dbo.Teams','Territory') IS NULL ALTER TABLE dbo.Teams ADD Territory nvarchar(max) NULL",ct);
                await Execute(connection,tx,"IF COL_LENGTH('dbo.Teams','Side') IS NULL ALTER TABLE dbo.Teams ADD Side nvarchar(max) NULL",ct);
                await Execute(connection,tx,"IF OBJECT_ID('dbo.FifpEditions','U') IS NULL BEGIN CREATE TABLE dbo.FifpEditions (Id uniqueidentifier NOT NULL PRIMARY KEY, Kind nvarchar(16) NOT NULL, Gender int NOT NULL, Year int NOT NULL, Seed int NOT NULL, Payload nvarchar(max) NOT NULL); CREATE UNIQUE INDEX IX_FifpEditions_Kind_Gender_Year ON dbo.FifpEditions(Kind,Gender,Year); END",ct);
                await tx.CommitAsync(ct);
            }
        }
        finally{await db.Database.CloseConnectionAsync();}
    }
    private static async Task AddSqliteColumn(DbConnection connection,DbTransaction tx,string table,string column,string type,CancellationToken ct)
    {
        await using var cmd=connection.CreateCommand();cmd.Transaction=tx;cmd.CommandText=$"PRAGMA table_info(\"{table}\")";
        bool found=false,valid=false;
        await using(var reader=await cmd.ExecuteReaderAsync(ct))
            while(await reader.ReadAsync(ct))
            {
                valid=true;if(reader.GetString(1)==column)found=true;
            }
        if(!valid)throw new InvalidOperationException($"No se reconoce el esquema C# en la tabla {table}; no se modificó la base.");
        if(!found)await Execute(connection,tx,$"ALTER TABLE \"{table}\" ADD COLUMN \"{column}\" {type} NULL",ct);
    }
    private static async Task Execute(DbConnection connection,DbTransaction tx,string sql,CancellationToken ct)
    {
        await using var cmd=connection.CreateCommand();cmd.Transaction=tx;cmd.CommandText=sql;await cmd.ExecuteNonQueryAsync(ct);
    }
}
