using Microsoft.EntityFrameworkCore;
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
        return services;
    }
    public static async Task InitializeFootball(this IServiceProvider services,CancellationToken ct=default)
    {
        await using var scope=services.CreateAsyncScope();
        var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
        // Initial prototype only; create a NEW dedicated database. Never reuse the Python DB.
        await db.Database.EnsureCreatedAsync(ct);
    }
}
