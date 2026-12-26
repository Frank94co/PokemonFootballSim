using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

if(args.Length!=4 || !Enum.TryParse<Gender>(args[1],true,out var gender) || !Enum.IsDefined(gender)
    || !int.TryParse(args[2],out var year)||!int.TryParse(args[3],out var seed))
{
    Console.Error.WriteLine("Uso: Worker JHT M 2026 2026 (región, rama, año, semilla)");
    return 2;
}
var builder=Host.CreateApplicationBuilder([]);
builder.Services.AddFootball(builder.Configuration);
using var host=builder.Build();
await host.Services.InitializeFootball();
await using var scope=host.Services.CreateAsyncScope();
var service=scope.ServiceProvider.GetRequiredService<CourseService>();
var course=await service.Initialize(args[0].ToUpperInvariant(),gender,year,seed,CancellationToken.None);
course=await service.Run(course.Id,CancellationToken.None);
Console.WriteLine($"{course.Region} {course.Gender} {course.Year}: {course.Status}; {course.Teams.Count} clubes; {course.Fixtures.Count(f=>f.Played)} partidos finalizados. ID {course.Id}");
return 0;
