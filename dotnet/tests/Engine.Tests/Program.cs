using System.Text.Json;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

var catalog=new Catalog(Path.Combine(AppContext.BaseDirectory,"Catalogs"));
var service=new CourseService(catalog,new MemoryStore());
var expected=new Dictionary<string,int>{{"JHT",300},{"KNT",598},{"HON",558},{"SIN",864},{"TES",1540},{"KAL",708},{"ALO",28},{"GAL",1592},{"PAL",692}};
void Check(bool result,string message){if(!result)throw new Exception(message);}
foreach(var f in Catalog.Federations)
{
    var teams=catalog.Load(f.Code);
    Check(teams.Count==expected[f.Code],f.Code+" count");
    Check(teams.Select(t=>t.Id).Distinct().Count()==teams.Count,f.Code+" IDs");
    foreach(var gender in Enum.GetValues<Gender>())
    {
        var course=service.Create(f.Code,gender,2026,2026);
        Check(course.Teams.Count*25==course.Players.Count,"Plantillas");
        var groupSizes=course.Teams.GroupBy(t=>(t.Division,t.Group)).ToDictionary(g=>g.Key,g=>g.Count());
        foreach(var fixture in course.Fixtures)
            Check(fixture.HomeId!=fixture.AwayId,"Autopartido");
        foreach(var g in course.Fixtures.GroupBy(x=>(x.Division,x.Group)))
        {
            int n=groupSizes[g.Key]; int legs=f.Code=="JHT"&&(gender==Gender.F||g.Key.Division<=4)?4:2;
            Check(g.Count()==n*(n-1)/2*legs,"Cantidad calendario");
            Check(g.GroupBy(x=>x.Matchday).All(day=>day.SelectMany(x=>new[]{x.HomeId,x.AwayId}).Distinct().Count()==day.Count()*2),"Dobles partidos");
        }
        Console.WriteLine($"{f.Code} {gender}: {course.Teams.Count} clubes, {course.Fixtures.Count} partidos");
        if(f.Code=="JHT")
        {
            Check(CourseService.Simulate(course),"Simulación");
            Check(!CourseService.Simulate(course),"Idempotencia");
            Check(course.Table.Sum(t=>t.GoalsFor)==course.Table.Sum(t=>t.GoalsAgainst),"Balance goles");
            Check(course.Table.Sum(t=>t.Played)==course.Fixtures.Count(x=>x.Stage=="Liga")*2,"Balance PJ");
            Check(course.Table.All(t=>t.Points==3*t.Won+t.Drawn&&t.Played==t.Won+t.Drawn+t.Lost),"Puntuación");
            Check(course.Fixtures.Count(x=>x.Stage=="Final")==1,"Final");
            var byId=course.Teams.ToDictionary(t=>t.TeamId);
            Check(course.Fixtures.Where(x=>x.Division==0).All(x=>byId[x.HomeId].CupEligible&&byId[x.AwayId].CupEligible),"Filiales");
            foreach(var match in course.Fixtures)
            {
                var report=JsonSerializer.Deserialize<MatchReport>(match.ReportJson!)!;
                Check(report.Home.Starting.Count==11&&report.Away.Starting.Count==11,"Alineaciones");
                Check(report.Home.Starting.Count(x=>x.Position==Position.GK)==1,"Portero");
                Check(report.Events.Count(x=>x.Kind=="Gol")==match.HomeGoals+match.AwayGoals,"Eventos");
            }
            var twin=service.Create(f.Code,gender,2026,2026);
            CourseService.Simulate(twin);
            Check(course.Fixtures.Select(f=>f.ReportJson).SequenceEqual(twin.Fixtures.Select(f=>f.ReportJson)),"Reproducibilidad");
            Console.WriteLine($"  {course.Fixtures.Count} partidos con fichas, incluida copa: OK");
        }
    }
}
Console.WriteLine("Todas las comprobaciones del núcleo superadas.");
sealed class MemoryStore : ICourseStore
{
    public Task<IReadOnlyList<CourseSummary>> List(CancellationToken ct)=>throw new NotImplementedException();
    public Task<Course?> Find(string region,Gender gender,int year,CancellationToken ct)=>throw new NotImplementedException();
    public Task<Course?> Load(Guid id,CancellationToken ct)=>throw new NotImplementedException();
    public Task Add(Course course,CancellationToken ct)=>throw new NotImplementedException();
    public Task Save(CancellationToken ct)=>throw new NotImplementedException();
}
