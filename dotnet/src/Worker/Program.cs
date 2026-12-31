using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

if(args.Length>0&&args[0].Equals("benchmark-reports",StringComparison.OrdinalIgnoreCase))
{
    int sample=3000;
    if(args.Length is <2 or >3||(args.Length==3&&(!int.TryParse(args[2],out sample)||sample is <1 or >10000)))
    {Console.Error.WriteLine("Uso: Worker benchmark-reports archivo.db [muestra 1-10000]");return 2;}
    try
    {
        var benchmark=ReportBenchmark.Run(args[1],sample);
        Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(benchmark,new System.Text.Json.JsonSerializerOptions{WriteIndented=true}));
        return 0;
    }
    catch(Exception ex){Console.Error.WriteLine("Medición cancelada: "+ex.Message);return 1;}
}

if(args.Length>0&&args[0].Equals("import-python",StringComparison.OrdinalIgnoreCase))
{
    if(args.Length is <3 or >4 || (args.Length==4&&args[3]!="--dry-run"))
    {Console.Error.WriteLine("Uso: Worker import-python origen.db destino.db [--dry-run]");return 2;}
    try
    {
        var catalog=new Catalog(Path.Combine(AppContext.BaseDirectory,"Catalogs"));
        var report=await PythonImporter.Run(args[1],args[2],catalog,args.Length==4);
        Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(report,new System.Text.Json.JsonSerializerOptions{WriteIndented=true}));
        Console.WriteLine(args.Length==4?"Diagnóstico: no se creó ningún archivo de destino.":"Importación terminada. La base Python original no se modificó.");
        return 0;
    }
    catch(Exception ex){Console.Error.WriteLine("Importación cancelada: "+ex.Message);return 1;}
}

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
using var databaseLease=SqliteOperations.AcquireHostLease(builder.Configuration);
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
        var previous=(await store.List(CancellationToken.None)).SingleOrDefault(c=>c.Region==region&&c.Gender==gender&&c.Year==year)??throw new InvalidOperationException("Curso anterior inexistente.");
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
