using Microsoft.Extensions.DependencyInjection;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Infrastructure;

public sealed class GlobalRunner(IServiceScopeFactory scopes)
{
    private static readonly (string Kind,int Interval)[] Kinds=[("clubs",1),("worldcup",4),("nations",2)];
    public static IReadOnlyList<(string Kind,Gender Gender)> Plan(IReadOnlyList<FifpSummary> history,int year)
    {
        var result=new List<(string,Gender)>();
        foreach(var g in Enum.GetValues<Gender>())foreach(var (kind,interval) in Kinds)
        {
            var years=history.Where(e=>e.Gender==g&&e.Kind==kind).Select(e=>e.Year).Order().ToArray();
            if(years.Contains(year))continue;
            if(years.Length==0||year==years[^1]+interval)result.Add((kind,g));
            else if(year>years[^1]+interval||kind=="clubs"&&year<years[^1])
                throw new InvalidOperationException($"FIFP {kind} {g}: falta una edición anterior o existe una posterior. Revisa el historial antes de continuar.");
        }
        return result;
    }
    public static void Preflight(IReadOnlyList<CourseSummary> courses,int year)
    {
        foreach(var f in Catalog.Federations)foreach(var g in Enum.GetValues<Gender>())
        {
            var circuit=courses.Where(c=>c.Region==f.Code&&c.Gender==g).ToArray();
            var current=circuit.SingleOrDefault(c=>c.Year==year);
            if(circuit.Length>0&&current is null)throw new InvalidOperationException($"{f.Name} {g}: no existe {year}. Cursos disponibles: {string.Join(", ",circuit.Select(c=>c.Year).Order())}.");
            if(current?.ArchiveOnly==true)throw new InvalidOperationException($"{f.Name} {g}: el curso importado {year} es de solo lectura.");
            if(current is not null&&circuit.Any(c=>c.Year==year+1&&c.PreviousCourseId!=current.Id))
                throw new InvalidOperationException($"{f.Name} {g}: existe un sucesor independiente; no se sobrescribirá.");
        }
    }
    public async Task<string> Run(JobOptions options,Func<string,int,int,Task> progress,CancellationToken ct,PerformanceRecorder? profiler=null)
    {
        int year=options.Year;
        IReadOnlyList<CourseSummary> courses;IReadOnlyList<FifpSummary> history;
        await using(var scope=scopes.CreateAsyncScope())
        {
            courses=await scope.ServiceProvider.GetRequiredService<ICourseStore>().List(ct);
            history=await scope.ServiceProvider.GetRequiredService<IFifpStore>().List(ct);
        }
        Preflight(courses,year);var plan=Plan(history,year+1);
        int done=0,total=36+plan.Count+3;
        var ids=new Dictionary<(string,Gender),Guid>();
        var log=new List<string>();
        async Task Step(string phase,Func<IServiceProvider,Task<string>> action)
        {
            ct.ThrowIfCancellationRequested();await progress(phase,done,total);
            string detail;
            using(profiler?.Begin(phase))
            {
                await using var scope=scopes.CreateAsyncScope();
                detail=await action(scope.ServiceProvider);
            }
            log.Add($"{phase}: {detail}");
            await progress(detail,++done,total);
        }
        foreach(var f in Catalog.Federations)foreach(var g in Enum.GetValues<Gender>())
        {
            await Step($"{f.Name} · {g} · {year}",async sp=>
            {
                var service=sp.GetRequiredService<CourseService>();
                var row=courses.SingleOrDefault(c=>c.Region==f.Code&&c.Gender==g&&c.Year==year);
                if(row is not null&&row.Status==CourseStatus.Completed){ids[(f.Code,g)]=row.Id;return "Curso ya completado; conservado.";}
                var id=row?.Id??(await service.Initialize(f.Code,g,year,options.Seed,ct)).Id;
                ids[(f.Code,g)]=id;var c=await service.Run(id,ct,profiler);
                return $"{f.Name} {g}: {c.Fixtures.Count(x=>x.Played)} partidos archivados.";
            });
        }
        foreach(var (kind,g) in plan)
            await Step($"FIFP · {kind} {g} · {year+1}",async sp=>
            {
                var e=await sp.GetRequiredService<FifpService>().Run(kind,g,year+1,options.Seed,ct);
                return $"Edición {e.Year} archivada.";
            });
        foreach(var f in Catalog.Federations)foreach(var g in Enum.GetValues<Gender>())
            await Step($"{f.Name} · {g} · preparar {year+1}",async sp=>
            {
                var existing=courses.SingleOrDefault(c=>c.Region==f.Code&&c.Gender==g&&c.Year==year+1);
                if(existing is not null)return $"Curso {existing.Year} {existing.Status} conservado.";
                var c=await sp.GetRequiredService<CourseService>().Advance(ids[(f.Code,g)],ct,profiler);
                return $"Curso {c.Year} {c.Status}; {c.Teams.Count} equipos.";
            });
        foreach(var k in new[]{"institutions","M","F"})
            await Step($"Ventana {k} · {year+1}",sp=>sp.GetRequiredService<WorldWindowService>().Run(year+1,k,ct,profiler));
        return System.Text.Json.JsonSerializer.Serialize(new{year,seed=options.Seed,domesticCourses=ids.Count,fifpCreated=plan.Count,steps=log});
    }
}
