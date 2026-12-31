using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Infrastructure;

// Regional simulation in memory only; never accesses a connected season database.
public sealed class LabRunner(Catalog catalog)
{
    private sealed class NoStore:ICourseStore
    {
        public Task<IReadOnlyList<CourseSummary>> List(CancellationToken ct)=>throw new NotSupportedException();
        public Task<Course?> Find(string region,Gender gender,int year,CancellationToken ct)=>throw new NotSupportedException();
        public Task<Course?> Load(Guid id,CancellationToken ct)=>throw new NotSupportedException();
        public Task Add(Course course,CancellationToken ct)=>throw new NotSupportedException();
        public Task Save(CancellationToken ct)=>throw new NotSupportedException();
    }
    public static void Validate(JobOptions o)
    {
        if(!Catalog.Federations.Any(f=>f.Code==o.Region)||!Enum.IsDefined(o.Gender)||o.Seasons is <1 or >50||o.Runs is <1 or >4||o.Year<1900||o.Year>9997||o.Year+o.Seasons>9998||o.Seed>int.MaxValue-o.Runs)
            throw new InvalidOperationException("Laboratorio: 1–50 temporadas, 1–4 semillas y región/rama válidas.");
    }
    public async Task<LabReport> Run(JobOptions options,Func<string,int,int,Task> progress,CancellationToken ct,Func<LabReport,Task>? checkpoint=null,PerformanceRecorder? profiler=null)
    {
        Validate(options);var service=new CourseService(catalog,new NoStore());var runs=new List<LabRun>();int done=0,total=options.Runs*options.Seasons;
        for(int i=0;i<options.Runs;i++)
        {
            var run=new LabRun(options.Seed+i,[]);runs.Add(run);
            Course course;
            using(profiler?.Begin($"Semilla {run.Seed} / Generar catálogo"))
                course=service.Create(options.Region,options.Gender,options.Year,run.Seed);
            Course? prior=null;
            for(int j=0;j<options.Seasons;j++)
            {
                ct.ThrowIfCancellationRequested();await progress($"Semilla {run.Seed} · {course.Year}",done,total);
                using var seasonPhase=profiler?.Begin($"Semilla {run.Seed} / {course.Year}");
                using(profiler?.Begin("Motor de partidos y actas"))
                    CourseService.Simulate(course,ct,prior);
                Course next;
                using(profiler?.Begin("Ascensos, mercado interno y economía"))
                    next=service.Next(course,ct);
                var state=ManagementEngine.Read(next);ManagementEngine.Validate(next,state);
                if(course.Table.Sum(r=>r.GoalsFor)!=course.Table.Sum(r=>r.GoalsAgainst)||course.Table.Sum(r=>r.Played)!=course.Fixtures.Count(m=>m.Division>0)*2)throw new InvalidOperationException("Clasificación descuadrada.");
                var clubs=course.Teams.ToDictionary(t=>t.TeamId);
                var destinations=next.Teams.ToDictionary(t=>t.TeamId,t=>t.Division);
                var categories=course.Teams.GroupBy(t=>t.Division).OrderBy(g=>g.Key).Select(g=>
                {
                    var ids=g.Select(t=>t.TeamId).ToHashSet();
                    var playerPool=course.Players.Where(p=>ids.Contains(p.TeamId)).ToArray();
                    var matches=course.Fixtures.Where(m=>m.Division==g.Key).ToArray();
                    var accounts=state.Accounts.Values.Where(a=>ids.Contains(a.TeamId)).ToArray();
                    return new LabDivision(g.Key,ids.Count,playerPool.Length,matches.Count(m=>m.Played),matches.Sum(m=>(m.HomeGoals??0)+(m.AwayGoals??0)),
                        Math.Round(playerPool.Average(p=>p.Overall),2),accounts.Sum(a=>a.Closing),accounts.Sum(a=>a.ClosingDebt),
                        ids.Count(id=>destinations.TryGetValue(id,out int d)&&d<g.Key),ids.Count(id=>destinations.TryGetValue(id,out int d)&&d>g.Key),ids.Count(id=>!destinations.ContainsKey(id)));
                }).ToList();
                run.Seasons.Add(new(course.Year,course.Teams.Count,course.Players.Count,course.Fixtures.Count(m=>m.Played),course.Fixtures.Sum(m=>(m.HomeGoals??0)+(m.AwayGoals??0)),
                    Math.Round(next.Players.Average(p=>p.Overall),2),state.Funds.Values.Sum(f=>f.Balance),state.Funds.Values.Sum(f=>f.Debt),state.Funds.Values.Count(f=>f.Status=="Vulnerable"),
                    state.Funds.Values.Count(f=>f.Status=="Intervenido"),state.Movements.Count(m=>m.Kind=="Retiro"),state.Movements.Count(m=>m.Kind=="Traspaso"),state.Loans.Count,
                    state.Events.Count(e=>e.Kind=="Disolución financiera"),next.Teams.Count(t=>!clubs.ContainsKey(t.TeamId)),course.Teams.GroupBy(t=>t.Division).ToDictionary(g=>g.Key,g=>g.Count()),
                    course.Table.Where(r=>r.Rank==1&&r.Division==1).OrderBy(r=>r.Group).Select(r=>clubs[r.TeamId].Name).ToArray(),categories,MarketMetrics.Summarize(next.Region,next.Gender,next.Year,next.Teams,state,next.Players.ToDictionary(p=>p.Id,p=>p.BirthYear))));
                // Only these historical inputs are needed by DomesticCups next year.
                prior=new Course{Teams=course.Teams,Table=course.Table,
                    Fixtures=course.Fixtures.Where(f=>f.Division==0&&f.Stage=="Final").ToList()};
                course=next;seasonPhase?.Dispose();if(checkpoint is not null)await checkpoint(new LabReport(options,runs));await progress($"Curso {run.Seasons[^1].Year} validado.",++done,total);
            }
        }
        return new LabReport(options,runs);
    }
}
