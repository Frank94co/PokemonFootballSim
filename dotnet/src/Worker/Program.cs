using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

bool advance=args.Length==4&&args[0].Equals("advance",StringComparison.OrdinalIgnoreCase);
int offset=advance?1:0;
if(args.Length!=4||!Enum.TryParse<Gender>(args[1+offset],true,out var gender)||!Enum.IsDefined(gender)
    ||!int.TryParse(args[2+offset],out var year)||(!advance&&!int.TryParse(args[3],out _)))
{
    Console.Error.WriteLine("Uso: Worker JHT M 2026 2026 | Worker advance JHT M 2026");
    return 2;
}
var builder=Host.CreateApplicationBuilder([]);
builder.Services.AddFootball(builder.Configuration);
using var host=builder.Build();
await host.Services.InitializeFootball();
await using var scope=host.Services.CreateAsyncScope();
var service=scope.ServiceProvider.GetRequiredService<CourseService>();
var store=scope.ServiceProvider.GetRequiredService<ICourseStore>();
var db=scope.ServiceProvider.GetRequiredService<FootballDb>();
if(await db.SimulationJobs.AnyAsync(j=>j.Kind=="global"&&(j.Status=="queued"||j.Status=="running"))){Console.Error.WriteLine("Hay una simulación global activa. Cancélala o espera desde la web.");return 1;}
try
{
    string region=args[offset].ToUpperInvariant();
    Course course;
    if(advance)
    {
        var previous=await store.Find(region,gender,year,CancellationToken.None)??throw new InvalidOperationException("Curso anterior inexistente.");
        course=await service.Advance(previous.Id,CancellationToken.None);
    }
    else
    {
        course=await service.Initialize(region,gender,year,int.Parse(args[3]),CancellationToken.None);
        course=await service.Run(course.Id,CancellationToken.None);
    }
    Console.WriteLine($"{course.Region} {course.Gender} {course.Year}: {course.Status}; {course.Teams.Count} equipos; {course.Fixtures.Count(f=>f.Played)} partidos finalizados. ID {course.Id}");
    return 0;
}
catch(InvalidOperationException e){Console.Error.WriteLine(e.Message);return 1;}
