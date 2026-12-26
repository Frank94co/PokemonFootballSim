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
var qualifiers=Enum.GetValues<Gender>().ToDictionary(g=>g,g=>new Dictionary<string,DomesticQualification>());
var national=Enum.GetValues<Gender>().ToDictionary(g=>g,g=>new List<InternationalTeam>());
// Close every circuit once; test the five Johto expansion boundaries and mature cycle.
foreach(var f in Catalog.Federations)
foreach(var gender in Enum.GetValues<Gender>())
{
    var course=service.Create(f.Code,gender,2026,2026);
    int cycles=f.Code=="JHT"&&gender==Gender.M?6:1;
    for(int i=0;i<cycles;i++)
    {
        CourseService.Simulate(course);
        if(i==0){qualifiers[gender][f.Code]=FifpService.Qualification(course);national[gender].AddRange(FifpService.NationalTeams(gender,new[]{course}));}
        var original=course.Teams.ToDictionary(t=>t.TeamId);
        var cupGroups=course.Fixtures.Where(f=>f.Division==0).GroupBy(f=>f.Group).ToArray();
        int expectedCups=f.Code switch{"GAL"=>gender==Gender.M?5:2,"KAL"=>4,"PAL"=>2,"ALO"=>gender==Gender.M?5:1,_=>1};
        Check(cupGroups.Length==expectedCups,"Cantidad copas "+f.Code);
        Check(cupGroups.All(g=>g.Count(m=>m.Stage=="Final")==1),"Una final por copa");
        Check(cupGroups.SelectMany(g=>g).All(m=>original[m.HomeId].CupEligible&&original[m.AwayId].CupEligible),"Filial en copa");
        if(f.Code=="GAL"&&gender==Gender.M)
        {
            var fa=cupGroups.Single(g=>g.Key=="FA Cup");
            Check(fa.Count()==1207&&fa.Count(m=>m.Stage=="Tercera ronda (64)")==32,"FA Cup cuadro completo");
        }
        if(f.Code=="ALO"&&gender==Gender.M)
            Check(cupGroups.Where(g=>g.Key is "Campeonato de Alola" or "Copa de Alola").All(g=>g.Count()==3),"Cuadrangular Alola");

        var oldPlayers=course.Players.ToDictionary(p=>p.Id);
        var before=course.Fixtures.Select(f=>f.ReportJson).ToArray();
        if(f.Code=="JHT"&&gender==Gender.M)
        {
            int phase=JohtoRules.Phase(course.Teams);
            Check(phase==Math.Min(i,5),"Fase de reforma");
            foreach(var g in course.Table.GroupBy(r=>(r.Division,r.Group)))
            {
                var (legs,split)=JohtoRules.Format(phase,g.Key.Division);
                Check(g.All(r=>r.Played==(split?38:(g.Count()-1)*legs)),"Jornadas reforma");
                if(split)
                {
                    Check(g.Count(r=>r.Split=="A")==6&&g.Count(r=>r.Split=="B")==6,"Split");
                    Check(g.Where(r=>r.Split=="A").Max(r=>r.Rank)==6,"Bloque fijo");
                    var block=g.ToDictionary(r=>r.TeamId,r=>r.Split);
                    var games=course.Fixtures.Where(m=>m.Division==g.Key.Division&&m.Group==g.Key.Group&&m.Matchday>33).ToArray();
                    Check(games.Length==30&&games.All(m=>block[m.HomeId]==block[m.AwayId]),"Calendario split");
                    Check(g.All(r=>Math.Abs(course.Fixtures.Count(m=>m.Division==r.Division&&m.Group==r.Group&&m.HomeId==r.TeamId)-19)<=1),"Localías split");
                }
            }
        }
        Check(course.Table.Sum(t=>t.GoalsFor)==course.Table.Sum(t=>t.GoalsAgainst),"Balance goles sucesión");
        Check(course.Table.Sum(t=>t.Played)==course.Fixtures.Count(x=>x.Division>0)*2,"Balance PJ sucesión");
        var next=service.Next(course);
        Check(next.PreviousCourseId==course.Id&&next.Year==course.Year+1,"Linaje");
        Check(next.Teams.Count==course.Teams.Count&&next.Teams.Select(t=>t.TeamId).Distinct().Count()==next.Teams.Count,"Cupos");
        Check(next.Players.All(p=>!oldPlayers.TryGetValue(p.Id,out var old)||p.FirstName==old.FirstName&&p.BirthYear==old.BirthYear&&p.Overall==old.Overall),"Continuidad plantilla");
        Check(course.Fixtures.Take(before.Length).Select(x=>x.ReportJson).SequenceEqual(before),"Historial intacto");
        Check(course.Fixtures.Skip(before.Length).All(x=>x.Division==-1&&x.Played&&x.ReportJson!=null),"Playoffs archivados");
        Check(next.Fixtures.All(x=>!x.Played)&&next.Table.All(x=>x.Played==0),"Curso siguiente limpio");
        var divisions=next.Teams.ToDictionary(t=>t.TeamId,t=>t.Division);
        Check(next.Teams.All(t=>t.ParentId==null||divisions[t.ParentId]<t.Division),"Filiales separadas");
        Console.WriteLine($"  {f.Code} {gender} {course.Year}->{next.Year}: {original.Count} equipos, {course.Fixtures.Count(x=>x.Division==-1)} playoffs, {next.Teams.Count(t=>original.TryGetValue(t.TeamId,out var old)&&old.Division!=t.Division)} movimientos, OK");
        if(f.Code!="JHT")
        {
            CourseService.Simulate(next,previous:course);
            string super=f.Code=="GAL"?"Community Shield":"Supercopa";
            var sc=next.Fixtures.Where(m=>m.Division==0&&m.Group==super).ToArray();
            Check(sc.Length==(f.Code is "SIN" or "TES" or "PAL"?3:1),"Supercopa "+f.Code);
            Check(sc.Count(m=>m.Stage=="Final")==1,"Final supercopa");
            if(f.Code=="ALO"&&gender==Gender.M)
            {
                foreach(string group in new[]{"Campeonato de Alola","Copa de Alola"})
                {
                    var final=course.Fixtures.Single(m=>m.Group==group&&m.Stage=="Final");
                    string winner=final.HomeGoals>final.AwayGoals||(final.HomeGoals==final.AwayGoals&&final.HomePenalties>final.AwayPenalties)?final.HomeId:final.AwayId;
                    Check(next.Fixtures.Any(m=>m.Group==group&&(m.HomeId==winner||m.AwayId==winner)),"Campeón defensor Alola");
                }
            }
        }
        course=next;
    }
}
foreach(var g in Enum.GetValues<Gender>())
{
    var edition=InternationalEngine.Clubs(g,2027,2026,qualifiers[g],[]);
    var expectedSize=g==Gender.M?32:24;
    Check(edition.Tournaments.Values.All(t=>t.Entrants.Length==expectedSize),"Cupos FIFP");
    Check(edition.Tournaments.Values.SelectMany(t=>t.Entrants).Select(t=>t.Id).Distinct().Count()==edition.Tournaments.Values.Sum(t=>t.Entrants.Length),"Exclusividad FIFP");
    foreach(var t in edition.Tournaments.Values)
    {
        var teams=t.Entrants.ToDictionary(x=>x.Id);
        Check(t.Groups.Values.All(group=>group.Select(id=>teams[id].Region).Distinct().Count()==group.Length),"Sorteo regional");
        Check(t.Tables.Values.All(table=>table.All(r=>r.Played==6)),"Tabla grupos");
        Check(t.Matches.Count(m=>m.Stage=="Final")==1&&teams.ContainsKey(t.Champion),"Final FIFP");
        Check(t.Matches.All(m=>m.Report.Home.Starting.Count==11&&m.Report.Away.Starting.Count==11),"Fichas FIFP");
    }
    var serialized=JsonSerializer.Serialize(edition);
    Check(serialized==JsonSerializer.Serialize(InternationalEngine.Clubs(g,2027,2026,qualifiers[g],[])),"Semilla FIFP");
    Check(JsonSerializer.Deserialize<InternationalEdition>(serialized)!.Tournaments.Count==edition.Tournaments.Count,"Archivo FIFP");
    var later=InternationalEngine.Clubs(g,2028,2026,qualifiers[g],[edition]);
    Check(later.Tournaments.Count>edition.Tournaments.Count,"Supercopa FIFP");
    foreach(var kind in new[]{"worldcup","nations"})
    {
        var n=InternationalEngine.Nations(kind,g,2027,2026,national[g].ToArray(),[]);
        Check(n.Tournaments.Values.All(t=>t.Matches.All(m=>m.Report.Home.Starting.Count==11&&m.Report.Away.Starting.Count==11)),"Selecciones FIFP");
    }
    if(Environment.GetEnvironmentVariable("PFS_FIFP_TEST_EXPORT") is {} path&&g==Gender.M)File.WriteAllText(path,serialized);
    Console.WriteLine($"FIFP {g}: clubes 2027/2028, grupos, fichas y selecciones OK");
}
var forced=service.Create("JHT",Gender.M,2026,55);
CourseService.Simulate(forced);
var parent=forced.Table.Single(r=>r.TeamId=="JHT-D5-G01-02");
var bottom=forced.Table.Where(r=>r.Division==5&&r.Group==parent.Group).MaxBy(r=>r.Rank)!;
(parent.Rank,bottom.Rank)=(bottom.Rank,parent.Rank);
var child=forced.Teams.Single(t=>t.TeamId=="JHT-D6-G01-10");
var successor=service.Next(forced);
Check(forced.Teams.Any(t=>t.TeamId==child.TeamId)&&successor.Teams.All(t=>t.TeamId!=child.TeamId),"Filial disuelto sin borrar historia");
Check(successor.Teams.Any(t=>t.Name=="Lugia FC"&&t.Division==6&&t.ParentId==null),"Lugia por vacante");
Console.WriteLine("Disolución en Sexta y admisión de Lugia FC: OK.");
Console.WriteLine("Todas las comprobaciones del núcleo superadas.");
sealed class MemoryStore : ICourseStore
{
    public Task<IReadOnlyList<CourseSummary>> List(CancellationToken ct)=>throw new NotImplementedException();
    public Task<Course?> Find(string region,Gender gender,int year,CancellationToken ct)=>throw new NotImplementedException();
    public Task<Course?> Load(Guid id,CancellationToken ct)=>throw new NotImplementedException();
    public Task Add(Course course,CancellationToken ct)=>throw new NotImplementedException();
    public Task Save(CancellationToken ct)=>throw new NotImplementedException();
}
