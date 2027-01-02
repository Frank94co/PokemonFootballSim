using System.Text.Json;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Infrastructure;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

var catalog=new Catalog(Path.Combine(AppContext.BaseDirectory,"Catalogs"));
var service=new CourseService(catalog,new MemoryStore());
var expected=new Dictionary<string,int>{{"JHT",300},{"KNT",598},{"HON",558},{"SIN",864},{"TES",1540},{"KAL",708},{"ALO",28},{"GAL",1592},{"PAL",692}};
void Check(bool result,string message){if(!result)throw new Exception(message);}
var volcanic=catalog.Load("JHT").Single(t=>t.Id=="JHT-D1-G01-08");
Check(volcanic.Identity?.Inspiration=="Entei"&&volcanic.Identity.Colors=="Rojo y beige","Identidad de catálogo Johto");
// Course navigation preserves direct links and never crosses regions.
var selectM=new CourseSummary(Guid.NewGuid(),"JHT",Gender.M,2026,2026,CourseStatus.Completed);
var selectF=new CourseSummary(Guid.NewGuid(),"JHT",Gender.F,2026,2026,CourseStatus.Completed);
var selectFNew=selectF with{Id=Guid.NewGuid(),Year=2028};
var selectOther=selectM with{Id=Guid.NewGuid(),Region="KNT",Year=2030};
CourseSummary[] selectSet=[selectM,selectF,selectFNew,selectOther];
Check(RegionalCourseSelector.Select(selectSet,"JHT",null,Gender.F,2026)==selectF,"Selector conserva año de la rama");
Check(RegionalCourseSelector.Select(selectSet,"JHT",null,Gender.F,2027)==selectFNew,"Selector último curso de la rama");
Check(RegionalCourseSelector.Select(selectSet,"JHT",selectM.Id,null,null)==selectM,"Selector enlace directo");
Check(RegionalCourseSelector.Select(selectSet,"JHT",selectOther.Id,Gender.M,null)==selectM,"Selector no cruza regiones");
Check(RegionalCourseSelector.Select(selectSet,"HON",null,Gender.M,null) is null,"Selector región sin cursos");

// Beta 0.9: snapshots never use later standings or split memberships.
var historicalRows=new[]{new Standing{TeamId="a",Division=3,Group="1",Split="B",Played=38,Points=99},
    new Standing{TeamId="b",Division=3,Group="1",Split="A",Played=38,Points=99}};
Fixture HistoricalGame(int day,int h,int a,string stage="Liga")=>new(){Division=3,Group="1",Stage=stage,Matchday=day,HomeId="a",AwayId="b",HomeGoals=h,AwayGoals=a};
var historicalScores=new[]{HistoricalGame(1,2,0),HistoricalGame(2,0,4),HistoricalGame(33,1,0),HistoricalGame(34,9,0),HistoricalGame(1,8,0,"Copa")};
var j1=LeagueTable.AtMatchday(historicalRows,historicalScores,1);
Check(j1[0].TeamId=="a"&&j1[0].Points==3&&j1[0].Played==1&&j1.All(r=>r.Split is null),"Jornada histórica sin resultados futuros ni split anticipado");
var j2=LeagueTable.AtMatchday(historicalRows,historicalScores,2);
Check(j2[0].TeamId=="b"&&j2[0].GoalDifference==2&&j2[0].Played==2,"Clasificación histórica por diferencia de gol");
var j33=LeagueTable.AtMatchday(historicalRows,historicalScores,33);
Check(j33[0].TeamId=="b"&&j33[0].Split=="A"&&j33[1].Points==6,"Split en J33");
Check(historicalRows.All(r=>r.Points==99&&r.Played==38),"Reconstrucción no modifica la tabla guardada");
var clubsM=new FifpSummary(Guid.NewGuid(),"clubs",Gender.M,2027,1);
var clubsF=new FifpSummary(Guid.NewGuid(),"clubs",Gender.F,2026,1);
var worldF=new FifpSummary(Guid.NewGuid(),"worldcup",Gender.F,2025,1);
var nationsF=new FifpSummary(Guid.NewGuid(),"nations",Gender.F,2027,1);
FifpSummary[] fifpNav=[clubsM,clubsF,worldF,nationsF];
Check(FifpNavigation.Select(fifpNav,null,"national",Gender.F,"WC",2025).Edition==worldF,"FIFP mundial femenino por filtros");
Check(FifpNavigation.Select(fifpNav,null,"national",Gender.F,"WC",2027).Years.SequenceEqual(new[]{2025}),"FIFP filtra años por competición");
Check(FifpNavigation.Select(fifpNav,null,"clubs",Gender.F,"CO",2027).Competition=="CL","FIFP no muestra Conference femenina");
Check(FifpNavigation.Select(fifpNav,nationsF.Id,"clubs",Gender.M,"CL",2025).Edition==nationsF,"FIFP enlace directo antiguo");
Check(FifpNavigation.Select(fifpNav,null,"national",Gender.M,"WC",2025).Edition is null,"FIFP combinación sin archivos");
Console.WriteLine("Clasificaciones por jornada y navegación FIFP: OK.");

// Alpha 9: the archive counts only recorded evidence. Substitution and goal
// for the same player never count as two appearances; shootouts and own goals
// cannot increase an individual's goal total.
var statReport=new MatchReport(
    new("H","4-4-2",[new("h","Haru",Position.FWD,9,70)],[new("s","Sora",Position.FWD,18,65)]),
    new("A","4-4-2",[new("a","Aki",Position.DEF,4,70)],[]),
    [new(11,"H","h","Haru","Gol"),new(30,"A","a","Aki","Autogol"),
     new(55,"H","s","Sora","Sustitución","h","Haru"),new(70,"H","s","Sora","Gol"),
     new(80,"H","s","Sora","Tarjeta amarilla"),new(85,"A","a","Aki","Tarjeta roja"),
     new(89,"A","","Sin ID","Gol")],
    [new(1,"H","s","Sora",true)]);
var archive=new SportArchive();
archive.Add(3,1,statReport);
archive.Add(2,0,null);
var sora=archive.Players.Single(p=>p.PlayerId=="s");
Check(sora.Appearances==1&&sora.Starts==0&&sora.Goals==1&&sora.Yellow==1,"Archivo: suplente, gol y amarilla sin duplicar PJ ni tanda");
Check(archive.Players.Single(p=>p.PlayerId=="a").Goals==0&&archive.OwnGoals==1,"Archivo: autogol no es gol personal");
Check(archive.Matches==2&&archive.Reports==1&&archive.FullLineups==0&&archive.ScoreGoals==6&&archive.RecordedGoals==4&&archive.UnidentifiedGoals==1,"Archivo: cobertura independiente del resultado");
Check(archive.BestXI().Count==0,"No hay once ideal con información incompleta");
Check(SportArchive.Read("{no-json")==null&&SportArchive.Read(null)==null,"Archivo: acta ausente o inválida");
Check(SportArchive.FinalWinner(new(){HomeId="H",AwayId="A",HomeGoals=1,AwayGoals=1}) is null,"Palmarés: empate sin tanda no da título");
Check(SportArchive.FinalWinner(new(){HomeId="H",AwayId="A",HomeGoals=1,AwayGoals=1,HomePenalties=3,AwayPenalties=4})=="A","Palmarés: vencedor tras tanda");

void CheckTanda(MatchReport report,int? home,int? away)
{
    if(home is null){Check(report.Shootout is null,"Sin tanda ficticia");return;}
    var kicks=report.Shootout??throw new Exception("Falta detalle de tanda");
    var scores=new Dictionary<string,int>{{report.Home.TeamId,0},{report.Away.TeamId,0}};
    var attempts=scores.ToDictionary(k=>k.Key,k=>0);
    bool Finished()
    {
        int h=scores[report.Home.TeamId],a=scores[report.Away.TeamId];
        int ht=attempts[report.Home.TeamId],at=attempts[report.Away.TeamId];
        return ht<=5&&at<=5?h>a+5-at||a>h+5-ht:ht==at&&h!=a;
    }
    foreach(var kick in kicks)
    {
        Check(!Finished(),"Tanda detenida tan pronto queda decidida");
        Check(kick.Number==attempts.Values.Sum()+1,"Orden de lanzamientos");
        if(kick.Number>1)Check(kicks[kick.Number-2].TeamId!=kick.TeamId,"Alternancia");
        attempts[kick.TeamId]++;if(kick.Scored)scores[kick.TeamId]++;
    }
    Check(Finished()&&scores[report.Home.TeamId]==home&&scores[report.Away.TeamId]==away,"Marcador de tanda reconstruible");
    Check(!(home==5&&away==2||home==2&&away==5),"Tanda 5-2 imposible");
}
void CheckEvents(MatchReport report,int homeGoals,int awayGoals)
{
    foreach(var side in new[]{report.Home,report.Away})
    {
        var active=side.Starting.Select(p=>p.Id).ToHashSet();var used=active.ToHashSet();
        Check(side.Suspended?.Any(b=>active.Contains(b.Id)||side.Bench.Any(p=>p.Id==b.Id))!=true,"Sancionados fuera de la convocatoria");
        foreach(var e in report.Events.Where(e=>e.TeamId==side.TeamId))
        {
            if(e.Kind=="Sustitución")
            {
                Check(e.PlayerOutId is not null&&active.Remove(e.PlayerOutId)&&used.Add(e.PlayerId)&&side.Bench.Any(p=>p.Id==e.PlayerId),"Cambio de jugadores elegibles");
                active.Add(e.PlayerId);
            }
            else
            {
                Check(active.Contains(e.PlayerId),"Evento de jugador en el campo");
                if(e.AssistId is string assistant)Check(e.Kind=="Gol"&&assistant!=e.PlayerId&&active.Contains(assistant),"Asistencia de compañero habilitado");
                if(e.Kind=="Tarjeta roja")active.Remove(e.PlayerId);
            }
        }
        Check(report.Events.Count(e=>e.Kind=="Gol"&&e.TeamId==side.TeamId)==(side.TeamId==report.Home.TeamId?homeGoals:awayGoals),"Goles coherentes");
        if(report.DurationMinutes is int duration)
        {
            var minutes=MatchMinutes.Calculate(report,side);
            int expectedMinutes=side.Starting.Count*duration-report.Events.Where(e=>e.TeamId==side.TeamId&&e.Kind=="Tarjeta roja").Sum(e=>duration-e.Minute);
            Check(minutes.Values.Sum()==expectedMinutes&&minutes.Values.All(m=>m>=0&&m<=duration),"Minutos conservados");
        }
        Check(report.Shootout?.Where(k=>k.TeamId==side.TeamId).All(k=>active.Contains(k.PlayerId))!=false,"Lanzadores permanecen en cancha");
    }
}

// Alpha 9.1: minute coverage, assists, competition sanctions and rotation.
var detailedReport=new MatchReport(
    new("H","1-1-1",[new("keeper","Keeper",Position.GK,1,70),new("x","X",Position.FWD,9,70),new("y","Y",Position.MID,8,70)],[new("z","Z",Position.FWD,18,65)]),
    new("A","1-1-1",[new("a","A",Position.DEF,4,70)],[]),
    [new(20,"H","x","X","Gol",AssistId:"y",AssistName:"Y"),new(60,"H","z","Z","Sustitución","x","X"),new(80,"H","y","Y","Tarjeta roja")],DurationMinutes:90);
var details=new SportArchive();details.Add(1,0,detailedReport);
Check(details.DetailedReports==1&&details.Players.Single(p=>p.PlayerId=="x").Minutes==60&&details.Players.Single(p=>p.PlayerId=="z").Minutes==30,"Minutos de cambio");
Check(details.Players.Single(p=>p.PlayerId=="y").Assists==1&&details.Players.Single(p=>p.PlayerId=="y").Minutes==80,"Asistencia y expulsión");
Check(details.Players.Single(p=>p.PlayerId=="keeper").CleanSheets==1&&details.Players.Single(p=>p.PlayerId=="x").GoalsPer90==1.5,"Portería a cero y G/90");
Check(details.Awards().Count==4&&archive.DetailedReports==0&&archive.Awards().Count==0,"Premios con cobertura; archivo antiguo sin inferencia");
var testPos=new[]{Position.GK,Position.GK,Position.DEF,Position.DEF,Position.DEF,Position.DEF,Position.DEF,Position.DEF,Position.MID,Position.MID,Position.MID,Position.MID,Position.MID,Position.MID,Position.FWD,Position.FWD,Position.FWD,Position.FWD};
Player[] Squad(string prefix)=>testPos.Select((pos,i)=>new Player{Id=prefix+i,TeamId=prefix,Number=i+1,Position=pos,FirstName=prefix+i,Overall=80-i}).ToArray();
var disciplineHome=Squad("DH");var disciplineAway=Squad("DA");
var dtHome=new CourseTeam{TeamId="DH",Attack=70,Defense=70};
var dtAway=new CourseTeam{TeamId="DA",Attack=70,Defense=70};
var ledger=new CompetitionMatchState(new DisciplinePolicy(2,1));
var initialHome=MatchEngine.Select("DH",disciplineHome);
var initialAway=MatchEngine.Select("DA",disciplineAway);
var bookedId=initialHome.Starting.First(p=>p.Position==Position.DEF).Id;
var ejectedId=initialHome.Starting.First(p=>p.Position==Position.MID).Id;
ledger.Record(new(initialHome,initialAway,[new(15,"DH",bookedId,"Booked","Tarjeta amarilla")],DurationMinutes:90));
ledger.Record(new(initialHome,initialAway,[new(15,"DH",bookedId,"Booked","Tarjeta amarilla"),new(60,"DH",ejectedId,"Ejected","Tarjeta roja")],DurationMinutes:90));
Fixture disciplineGame=new(){HomeId="DH",AwayId="DA"};
ledger.Play(disciplineGame,dtHome,dtAway,disciplineHome,disciplineAway,new("discipline-test"));
var disciplineReport=JsonSerializer.Deserialize<MatchReport>(disciplineGame.ReportJson!)!;
Check(disciplineReport.Home.Suspended?.Select(p=>p.Id).ToHashSet().SetEquals(new[]{bookedId,ejectedId})==true,"Amarillas y roja producen sanción");
CheckEvents(disciplineReport,disciplineGame.HomeGoals!.Value,disciplineGame.AwayGoals!.Value);
var nextDisciplineGame=new Fixture{HomeId="DH",AwayId="DA"};
ledger.Play(nextDisciplineGame,dtHome,dtAway,disciplineHome,disciplineAway,new("discipline-test-2"));
var nextDisciplineReport=JsonSerializer.Deserialize<MatchReport>(nextDisciplineGame.ReportJson!)!;
Check(nextDisciplineReport.Home.Suspended?.Any(p=>p.Id==bookedId||p.Id==ejectedId)!=true,"Sanciones cumplidas");
var separateGame=new Fixture{HomeId="DH",AwayId="DA"};
new CompetitionMatchState(DisciplinePolicy.Knockout).Play(separateGame,dtHome,dtAway,disciplineHome,disciplineAway,new("independent"));
Check(JsonSerializer.Deserialize<MatchReport>(separateGame.ReportJson!)!.Home.Suspended is null,"Competiciones independientes");
var fatigueTest=disciplineHome.ToDictionary(p=>p.Id,p=>initialHome.Starting.Any(x=>x.Id==p.Id)?60d:0d);
Check(MatchEngine.Select("DH",disciplineHome,fatigueTest).Starting.Any(p=>!initialHome.Starting.Any(x=>x.Id==p.Id)),"Rotación por cansancio");

// Narratives are deterministic and may not invent an archived scorer.
var nHome=new CourseTeam{TeamId="H",Name="CA Trigal",Division=1};
var nAway=new CourseTeam{TeamId="A",Name="Sporting Dragonite",Division=1};
var nFixture=new Fixture{HomeId="H",AwayId="A",Division=1,Stage="Liga",HomeGoals=2,AwayGoals=1};
var nReport=new MatchReport(new("H","4-4-2",[],[]),new("A","4-4-2",[],[]),
    [new(5,"A","a","Tanaka","Gol"),new(60,"H","h","Sato","Gol"),new(89,"H","h","Sato","Gol")]);
var narrative=MatchNarrativeEngine.Domestic(nFixture,nHome,nAway,nReport,"JHT");
Check(narrative.Headline.Contains("remonta")&&narrative.Paragraphs.Any(p=>p.Contains("89")&&p.Contains("Sato")),"Crónica remontada por acta");
Check(JsonSerializer.Serialize(narrative)==JsonSerializer.Serialize(MatchNarrativeEngine.Domestic(nFixture,nHome,nAway,nReport,"JHT")),"Crónica determinista");
var noAct=MatchNarrativeEngine.Domestic(nFixture,nHome,nAway,null,"JHT");
Check(noAct.Paragraphs.Any(p=>p.Contains("no conserva"))&&!string.Join(" ",noAct.Paragraphs).Contains("Sato"),"No se inventa crónica histórica");
// Beta 0.8: compare complete and interrupted regional calendars, including
// independently reconstructed suspensions, rotation, cup draws and split.
string MatchSignature(Fixture f)=>JsonSerializer.Serialize(new{f.Sequence,f.Division,f.Group,f.Matchday,f.Stage,f.HomeId,f.AwayId,f.HomeGoals,f.AwayGoals,f.HomePenalties,f.AwayPenalties,f.ReportJson});
void CheckStepped(Course complete,Course stepped)
{
    CourseService.Simulate(complete);
    int steps=0;
    while(stepped.Status!=CourseStatus.Completed)
    {
        var before=stepped.Fixtures.Where(f=>f.Played).ToDictionary(f=>f.Sequence,MatchSignature);
        CourseService.Simulate(stepped,singleStep:true);
        Check(++steps<200,"Paso terminó");
        Check(stepped.Fixtures.Where(f=>before.ContainsKey(f.Sequence)).All(f=>before[f.Sequence]==MatchSignature(f)),"Resultados publicados intactos");
        var added=stepped.Fixtures.Where(f=>f.Played&&!before.ContainsKey(f.Sequence)).ToArray();
        Check(added.Length>0||stepped.Status==CourseStatus.Completed,"Paso con trabajo");
        Check(added.Select(f=>f.Matchday).Distinct().Count()<=1,"Una sola jornada");
        Check(added.Where(f=>f.Division==0).Select(f=>f.Group).Distinct().Count()<=1,"Una sola ronda de copa");
        // A serialization roundtrip emulates a freshly loaded graph at every step.
        stepped=JsonSerializer.Deserialize<Course>(JsonSerializer.Serialize(stepped))!;
    }
    Check(complete.Fixtures.OrderBy(f=>f.Sequence).Select(MatchSignature).SequenceEqual(stepped.Fixtures.OrderBy(f=>f.Sequence).Select(MatchSignature)),"Equivalencia exacta de actas y resultados por etapas");
    Check(complete.Table.OrderBy(r=>r.TeamId).Select(r=>(r.TeamId,r.Rank,r.Played,r.Points,r.GoalsFor,r.GoalsAgainst,r.Split))
        .SequenceEqual(stepped.Table.OrderBy(r=>r.TeamId).Select(r=>(r.TeamId,r.Rank,r.Played,r.Points,r.GoalsFor,r.GoalsAgainst,r.Split))),"Equivalencia de clasificación");
    Console.WriteLine($"Jornadas {complete.Region} {complete.Gender}: {steps} pasos equivalentes.");
}
CheckStepped(service.Create("ALO",Gender.M,2026,2026),service.Create("ALO",Gender.M,2026,2026));
Course SplitTest()
{
    var c=service.Create("JHT",Gender.M,2026,2026);
    c.Gender=Gender.F;c.Teams=c.Teams.Take(12).ToList();
    foreach(var t in c.Teams){t.Division=1;t.Group="1";t.ParentId=null;t.CupEligible=true;}
    var ids=c.Teams.Select(t=>t.TeamId).ToHashSet();
    c.Players=c.Players.Where(p=>ids.Contains(p.TeamId)).ToList();
    c.Table=c.Teams.Select(t=>new Standing{CourseId=c.Id,TeamId=t.TeamId,Division=1,Group="1"}).ToList();
    c.Fixtures=Fixtures.RoundRobin(c.Id,c.Teams.OrderBy(t=>t.TeamId,StringComparer.Ordinal).ToArray(),3).ToList();
    return c;
}
CheckStepped(SplitTest(),SplitTest());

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
                CheckEvents(report,match.HomeGoals!.Value,match.AwayGoals!.Value);
                CheckTanda(report,match.HomePenalties,match.AwayPenalties);
            }
            var twin=service.Create(f.Code,gender,2026,2026);
            CourseService.Simulate(twin);
            Check(course.Fixtures.Select(f=>f.ReportJson).SequenceEqual(twin.Fixtures.Select(f=>f.ReportJson)),"Reproducibilidad");
            Console.WriteLine($"  {course.Fixtures.Count} partidos con fichas, incluida copa: OK");
        }
    }
}
var worldReady=new List<Course>();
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
        if(f.Code=="PAL"&&gender==Gender.M)
        {
            var replay=JsonSerializer.Deserialize<Course>(JsonSerializer.Serialize(course))!;
            int start=replay.Fixtures.Where(m=>m.Group=="Copa de Paldea"&&m.Stage.Contains("· Ida")).Min(m=>m.Sequence);
            replay.Fixtures.RemoveAll(m=>m.Sequence>=start);replay.Status=CourseStatus.Ready;
            CourseService.Simulate(replay,singleStep:true);
            Check(replay.Fixtures.Count(m=>m.Sequence>=start)==2&&replay.Fixtures.Where(m=>m.Sequence>=start).All(m=>m.Stage.Contains("· Ida")),"Paldea: las dos idas en una jornada");
            CourseService.Simulate(replay,singleStep:true);
            Check(replay.Fixtures.Count(m=>m.Sequence>=start)==4&&replay.Fixtures.Count(m=>m.Sequence>=start&&m.Stage.Contains("· Vuelta"))==2,"Paldea: las dos vueltas en otra jornada");
            CourseService.Simulate(replay);
            Check(course.Fixtures.OrderBy(m=>m.Sequence).Select(MatchSignature).SequenceEqual(replay.Fixtures.OrderBy(m=>m.Sequence).Select(MatchSignature)),"Paldea: reanudar y finalizar sin alterar actas");
        }
        if(i==0){qualifiers[gender][f.Code]=FifpService.Qualification(course);national[gender].AddRange(FifpService.NationalTeams(gender,new[]{course}));}
        var original=course.Teams.ToDictionary(t=>t.TeamId);
        var cupGroups=course.Fixtures.Where(f=>f.Division==0).GroupBy(f=>f.Group).ToArray();
        int expectedCups=f.Code switch{"GAL"=>gender==Gender.M?5:2,"KAL"=>4,"PAL"=>2,"ALO"=>gender==Gender.M?5:1,_=>1};
        Check(cupGroups.Length==expectedCups,"Cantidad copas "+f.Code);
        Check(cupGroups.All(g=>g.Count(m=>m.Stage=="Final")==1),"Una final por copa");
        Check(cupGroups.SelectMany(g=>g).All(m=>original[m.HomeId].CupEligible&&original[m.AwayId].CupEligible),"Filial en copa");
        if(f.Code=="PAL")
        {
            foreach(var m in cupGroups.Single(g=>g.Key=="Copa de Paldea"))
            {
                var report=JsonSerializer.Deserialize<MatchReport>(m.ReportJson!)!;
                CheckEvents(report,m.HomeGoals!.Value,m.AwayGoals!.Value);
                CheckTanda(report,m.HomePenalties,m.AwayPenalties);
            }
            foreach(var round in cupGroups.Single(g=>g.Key=="Copa de Paldea").GroupBy(m=>m.Matchday))
            {
                var pairs=round.Select(m=>new[]{m.HomeId,m.AwayId}).ToArray();
                var ranked=pairs.SelectMany(x=>x).Distinct().Select(id=>original[id]).OrderBy(t=>t.Division)
                    .ThenByDescending(t=>t.Attack+t.Defense).ThenBy(t=>t.TeamId,StringComparer.Ordinal).Select(t=>t.TeamId).ToArray();
                for(int j=0;j<ranked.Length/2;j++)
                    Check(pairs.Any(p=>p.Contains(ranked[j])&&p.Contains(ranked[^(j+1)])),"Paldea fuerte contra débil");
            }
        }
        if(f.Code=="GAL"&&gender==Gender.M)
        {
            var fa=cupGroups.Single(g=>g.Key=="FA Cup");
            Check(fa.Count()==1207&&fa.Count(m=>m.Stage=="Tercera ronda (64)")==32,"FA Cup cuadro completo");
        }
        if(f.Code=="ALO"&&gender==Gender.M)
            Check(cupGroups.Where(g=>g.Key is "Campeonato de Alola" or "Copa de Alola").All(g=>g.Count()==3),"Cuadrangular Alola");

        var oldPlayers=course.Players.ToDictionary(p=>p.Id);
        var before=course.Fixtures.Select(f=>f.ReportJson).ToArray();
        var oldManagement=course.ManagementJson;
        var oldPlayerJson=JsonSerializer.Serialize(course.Players);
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
        var projection=TableConventions.Project(course,catalog);
        var projectedMarks=TableConventions.Domestic(course,projection.Destinations,projection.Playoffs,true,projection.Uncertain);
        Check(course.Fixtures.Count==before.Length&&course.Fixtures.Select(f=>f.ReportJson).SequenceEqual(before),"Previsión sin alterar partidos");
        Check(projection.Playoffs.All(f=>f.ReportJson is null),"Previsión sin simulación");
        Check(projectedMarks.Values.SelectMany(m=>m).Where(m=>m.Code!="winner").All(m=>m.Provisional),"Marcas provisionales");
        Check(projectedMarks.Values.All(m=>!m.Any(x=>x.Code is "playoff" or "playoff-down")||!m.Any(x=>x.Code is "up" or "down")),"Playoff no es movimiento directo");
        var next=service.Next(course);
        var actualPlayoffs=course.Fixtures.Where(f=>f.Division==-1).ToArray();
        var actualMarks=TableConventions.Domestic(course,next.Teams.ToDictionary(t=>t.TeamId,t=>t.Division),actualPlayoffs,false);
        Check(actualPlayoffs.SelectMany(f=>new[]{f.HomeId,f.AwayId}).All(id=>actualMarks[id].Any(m=>m.PlayoffDay.HasValue&&!m.Provisional)),"Enlace playoffs reales");
        Check(actualPlayoffs.SelectMany(f=>new[]{f.HomeId,f.AwayId}).All(id=>projectedMarks.TryGetValue(id,out var marks)&&marks.Any(m=>m.Code is "playoff" or "playoff-down")),"Aspirantes de playoff proyectados "+f.Code+" "+gender);

        Check(next.PreviousCourseId==course.Id&&next.Year==course.Year+1,"Linaje");
        var management=ManagementEngine.Read(next);
        if(i==0)worldReady.Add(new Course{Id=next.Id,Region=next.Region,Gender=next.Gender,Year=next.Year,Seed=next.Seed,Status=next.Status,ManagementJson=next.ManagementJson,
            Teams=JsonSerializer.Deserialize<List<CourseTeam>>(JsonSerializer.Serialize(next.Teams))!,
            Players=JsonSerializer.Deserialize<List<Player>>(JsonSerializer.Serialize(next.Players))!});
        ManagementEngine.Validate(next,management);
        Check(course.ManagementJson==oldManagement&&JsonSerializer.Serialize(course.Players)==oldPlayerJson,"Archivo plantilla");
        Check(management.Accounts.Values.All(a=>a.Closing==a.CalculatedClosing&&a.ClosingDebt==a.OpeningDebt+a.Borrowing-a.Principal),"Contabilidad");
        foreach(var loan in ManagementEngine.Read(course).Loans)
            Check(management.Movements.Any(m=>m.PlayerId==loan.PlayerId&&m.Kind=="Retorno de cesión"&&m.To==loan.LenderId),"Retorno al propietario");
        Check(management.Movements.Where(m=>m.Kind=="Traspaso").Sum(m=>m.Fee)==management.Accounts.Values.Sum(a=>a.TransfersOut),"Contrapartida de traspasos");

        Check(next.Teams.Count==course.Teams.Count&&next.Teams.Select(t=>t.TeamId).Distinct().Count()==next.Teams.Count,"Cupos");
        Check(next.Players.All(p=>!oldPlayers.TryGetValue(p.Id,out var old)||p.FirstName==old.FirstName&&p.LastName==old.LastName&&p.BirthYear==old.BirthYear),"Continuidad plantilla");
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
// A coordinated ready window with both genders. Force an illustrative inter-section liquidity shortage.
var paired=worldReady.SelectMany(c=>c.Teams.Select(t=>(Course:c,Team:t))).GroupBy(x=>(x.Course.Region,x.Team.InstitutionId)).First(g=>g.Count()>1).Take(2).ToArray();
var donor=paired[0];var receiver=paired[1];
var ds=ManagementEngine.Read(donor.Course);var rs=donor.Course.Id==receiver.Course.Id?ds:ManagementEngine.Read(receiver.Course);
var df=ds.Funds[donor.Team.TeamId];var rf=rs.Funds[receiver.Team.TeamId];
var da=ds.Accounts[donor.Team.TeamId];var ra=rs.Accounts[receiver.Team.TeamId];
df.Status="Solvente";df.Debt=0;df.Balance=Math.Max(df.CashReserve*4,df.PayrollLimit*3)+100000;da.Opening+=df.Balance-da.Closing;da.Closing=da.CalculatedClosing;
rf.Balance=-10000;ra.Opening+=rf.Balance-ra.Closing;ra.Closing=ra.CalculatedClosing;
donor.Course.ManagementJson=ManagementEngine.Write(ds);receiver.Course.ManagementJson=ManagementEngine.Write(rs);
var review=WorldMarket.Consolidate(worldReady,2027);
Check(review.Reviews>0&&review.Volume>=10000,"Apoyo institucional");
Check(ManagementEngine.Read(receiver.Course).Funds[receiver.Team.TeamId].Balance==0,"Tesorería interna");
foreach(var g in Enum.GetValues<Gender>())
{
    var group=worldReady.Where(c=>c.Gender==g).ToArray();
    var ids=group.SelectMany(c=>c.Players).Count();
    // Opt-in reference run on the same ready world; exact comparison includes
    // each financial account, movement, audit counter, contract and player.
    Course[]? reference=null;WorldWindow? oldMarket=null;
    var names=catalog.LoadNames();
    if(args.Contains("--market-equivalence"))
    {
        reference=JsonSerializer.Deserialize<Course[]>(JsonSerializer.Serialize(group))!;
        var clock=System.Diagnostics.Stopwatch.StartNew();
        oldMarket=WorldMarketAlpha111.Run(reference,2027,g,names);
        Console.WriteLine($"Mercado {g} alpha11.1: {clock.Elapsed.TotalSeconds:F3} s");
    }
    var optimizedClock=System.Diagnostics.Stopwatch.StartNew();
    var market=WorldMarket.Run(group,2027,g,names);
    Console.WriteLine($"Mercado {g} alpha11.2: {optimizedClock.Elapsed.TotalSeconds:F3} s");
    if(reference is not null)
    {
        Check(JsonSerializer.Serialize(oldMarket)==JsonSerializer.Serialize(market),"Ventana idéntica a alpha11.1");
        for(int i=0;i<group.Length;i++)
            Check(JsonSerializer.Serialize(reference[i])==JsonSerializer.Serialize(group[i]),"Mercado equivalente incluso auditoría: "+group[i].Region+" "+g);
        Console.WriteLine($"Equivalencia exacta alpha11.1/11.2 {g}: OK");
    }
    Check(group.Sum(c=>c.Players.Count)==ids,"Mercado conserva registros");
    Check(market.Transfers+market.FreeSignings>0,"Mercado internacional no vacío");
    foreach(var c in group)ManagementEngine.Validate(c,ManagementEngine.Read(c));
    var audits=group.Select(c=>ManagementEngine.Read(c).InternationalMarket!).ToArray();
    Check(audits.Sum(a=>a.PaidPurchases)==market.Transfers&&audits.Sum(a=>a.FreePurchases)==market.FreeSignings&&audits.Sum(a=>a.PaidSales)==market.Transfers,"Auditoría mercado internacional");
    var marketRows=group.SelectMany(c=>MarketMetrics.Summarize(c.Region,c.Gender,c.Year,c.Teams,ManagementEngine.Read(c),c.Players.ToDictionary(p=>p.Id,p=>p.BirthYear)).Divisions).ToArray();
    Check(marketRows.Sum(m=>m.InternationalTransfers)==market.Transfers&&marketRows.Sum(m=>m.InternationalSales)==market.Transfers&&marketRows.Sum(m=>m.InternationalFees)==market.Volume,"Exportación interregional sin doble conteo");
    Check(marketRows.Sum(m=>m.InternationalFree)==market.FreeSignings&&marketRows.Sum(m=>m.DomesticTransfers)>0,"Exportación doméstica e internacional");

    var squad=FifpService.NationalTeams(g,group);
    Check(squad.All(t=>t.Squad.All(p=>WorldMarket.Nation(p,t.Region)==t.Region)),"Selecciones por nacionalidad");
    Console.WriteLine($"Mercado {g}: {market.Transfers} pagados, {market.FreeSignings} libres, {market.Volume} créditos.");
}
Console.WriteLine($"Consolidación: {review.Reviews} instituciones, {review.Volume} créditos.");
foreach(var g in Enum.GetValues<Gender>())
{
    var edition=InternationalEngine.Clubs(g,2027,2026,qualifiers[g],[]);
    // A cup winner ranked first may never be relegated to IL, including
    // when holding the Conference title from the preceding edition.
    var pal=qualifiers[g]["PAL"];
    var cupWinner=pal.Ranked[0];
    var overlap=new Dictionary<string,DomesticQualification>{{"PAL",pal with{Cup=cupWinner}}};
    var oldChampion=new InternationalEdition{Gender=g,Kind="clubs",Year=2026};
    foreach(var key in InternationalEngine.Keys(g))
    {
        var holder=key=="CO"?cupWinner:qualifiers[g][key=="CL"?"GAL":"KAL"].Ranked[0];
        oldChampion.Tournaments[key]=new InternationalTournament{Key=key,Champion=holder.Id,Entrants=[holder]};
    }
    foreach(var history in new[]{Array.Empty<InternationalEdition>(),new[]{oldChampion}})
    {
        var access=InternationalEngine.ProjectClubs(g,2027,overlap,history);
        Check(access.Entrants["CL"].Any(t=>t.Id==cupWinner.Id)&&!access.Entrants["IL"].Any(t=>t.Id==cupWinner.Id),"Champions prioritaria sobre Copa y Conference");
        Check(access.Entrants["IL"].Select(t=>t.Id).SequenceEqual(pal.Ranked.Skip(access.Slots["PAL"]["CL"]).Take(access.Slots["PAL"]["IL"]).Select(t=>t.Id)),"Cupo de Copa corre por Liga");
    }
    var firstAct=edition.Tournaments["CL"].Matches[0].Report;
    var withoutNewFields=JsonSerializer.Deserialize<MatchReport>(JsonSerializer.Serialize(new{firstAct.Home,firstAct.Away,Events=Array.Empty<MatchEvent>()}))!;
    Check(withoutNewFields.Shootout is null,"Acta anterior compatible");
    bool sudden=false;
    for(int i=0;i<500;i++)
    {
        var shoot=MatchEngine.Shootout(withoutNewFields,new RandomSource($"regression-tanda:{g}:{i}"));
        CheckTanda(shoot.Report,shoot.Home,shoot.Away);
        sudden|=shoot.Report.Shootout!.Count>10;
    }
    Check(sudden,"Muerte súbita");

    var plan=InternationalEngine.ProjectClubs(g,2027,qualifiers[g],[]);
    Check(plan.Entrants.All(kv=>kv.Value.Select(t=>t.Id).SequenceEqual(edition.Tournaments[kv.Key].Entrants.Select(t=>t.Id))),"Proyección entradas FIFP");
    var partial=InternationalEngine.ProjectClubs(g,2027,new(){{"JHT",qualifiers[g]["JHT"]}},[]);
    Check(partial.Entrants.Values.SelectMany(t=>t).All(t=>t.Region=="JHT")&&partial.Entrants.Values.Sum(t=>t.Count)>0,"FIFP parcial");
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
        foreach(var m in t.Matches){CheckEvents(m.Report,m.HomeGoals,m.AwayGoals);CheckTanda(m.Report,m.HomePenalties,m.AwayPenalties);}
    }
    foreach(var t in edition.Tournaments.Values)
    {
        var before=JsonSerializer.Serialize(t);
        var firstDay=new InternationalStandings(t,1);
        var finalDay=new InternationalStandings(t,null);
        Check(firstDay.Dates.Length==6&&!firstDay.FinalDay&&firstDay.Qualified.Count==0,"FIFP primera jornada sin clasificados futuros");
        Check(firstDay.Tables.Values.All(rows=>rows.All(r=>r.Played==1))&&firstDay.Matches.Count==t.Groups.Count*2,"FIFP partidos y tabla jornada 1");
        for(int day=1;day<=6;day++)
        {
            var snapshot=new InternationalStandings(t,day);
            Check(snapshot.Tables.Values.All(rows=>rows.All(r=>r.Played==day)),"FIFP acumulado de jornada "+day);
        }
        Check(finalDay.FinalDay&&!finalDay.IncompleteHistory&&finalDay.Qualified.Count==16,"FIFP dieciséis clasificados a octavos");
        Check(finalDay.Tables.Values.All(rows=>rows.Take(2).All(r=>finalDay.Qualified.Contains(r.TeamId))),"FIFP primeros y segundos clasificados");
        Check(finalDay.Thirds.Length==(g==Gender.F?6:0),"FIFP terceros solo en torneos de seis grupos");
        if(g==Gender.F)Check(finalDay.Thirds.Take(4).All(r=>finalDay.Qualified.Contains(r.TeamId))&&finalDay.Thirds.Skip(4).All(r=>!finalDay.Qualified.Contains(r.TeamId)),"FIFP cuatro mejores terceros");
        Check(new InternationalStandings(t,999).Day==6&&new InternationalStandings(t,-10).Day==1,"FIFP jornada fuera de rango");
        Check(JsonSerializer.Serialize(t)==before,"FIFP proyección no modifica archivo");
    }
    var serialized=JsonSerializer.Serialize(edition);
    Check(serialized==JsonSerializer.Serialize(InternationalEngine.Clubs(g,2027,2026,qualifiers[g],[])),"Semilla FIFP");
    Check(JsonSerializer.Deserialize<InternationalEdition>(serialized)!.Tournaments.Count==edition.Tournaments.Count,"Archivo FIFP");
    var later=InternationalEngine.Clubs(g,2028,2026,qualifiers[g],[edition]);
    // Imported FIFP winners may have no historical squad. Their new match
    // must use the current domestic registration without editing the archive.
    var imported=JsonSerializer.Deserialize<InternationalEdition>(serialized)!;
    foreach(var key in new[]{"CL","IL"})
    {
        var tournament=imported.Tournaments[key];
        tournament.Entrants=tournament.Entrants.Select(t=>t.Id==tournament.Champion?t with{Squad=[]}:t).ToArray();
    }
    var archived=JsonSerializer.Serialize(imported);
    var resumed=InternationalEngine.Clubs(g,2028,2026,qualifiers[g],[imported]);
    var supercup=resumed.Tournaments["SC"];
    Check(supercup.Entrants.Select(t=>t.Id).SequenceEqual(new[]{"CL","IL"}.Select(k=>imported.Tournaments[k].Champion)),"Supercopa conserva derechos históricos");
    Check(supercup.Entrants.All(t=>t.Squad.SequenceEqual(qualifiers[g][t.Region].Eligible.Single(x=>x.Id==t.Id).Squad)),"Supercopa usa plantillas vigentes");
    Check(supercup.Matches.Single().Report.Home.Starting.Count==11&&supercup.Matches.Single().Report.Away.Starting.Count==11,"Supercopa desde archivo sin plantilla");
    Check(JsonSerializer.Serialize(imported)==archived,"Archivo FIFP importado intacto");

    var row=new FifpEdition{Id=Guid.NewGuid(),Year=edition.Year,Gender=g,Kind="clubs",Payload=serialized};
    var domestic=new Course{Year=2028,Region="JHT",Gender=g,Teams=qualifiers[g]["JHT"].Eligible.Select(t=>new CourseTeam{TeamId=t.Id}).ToList()};
    var financial=new ManagementState();
    Check(ManagementEngine.InternationalIncome(domestic,financial,[row]).Values.Sum()>0,"Premios FIFP");
    Check(ManagementEngine.InternationalIncome(domestic,financial,[row]).Count==0,"Premio único");
    Check(later.Tournaments.Count>edition.Tournaments.Count,"Supercopa FIFP");
    foreach(var kind in new[]{"worldcup","nations"})
    {
        var n=InternationalEngine.Nations(kind,g,2027,2026,national[g].ToArray(),[]);
        Check(n.Tournaments.Values.All(t=>t.Matches.All(m=>m.Report.Home.Starting.Count==11&&m.Report.Away.Starting.Count==11)),"Selecciones FIFP");
        var tournament=n.Tournaments.Values.Single();
        var early=new InternationalStandings(tournament,1);
        var end=new InternationalStandings(tournament,null);
        Check(early.Tables.Values.All(rows=>rows.Sum(r=>r.Played)==2),"FIFP descanso selecciones");
        Check(!end.IncompleteHistory&&end.FinalDay&&end.Dates.Length==(kind=="worldcup"?3:6),"FIFP jornadas selecciones");
        if(kind=="worldcup")
        {
            Check(end.Seconds.Length==3&&end.Qualified.Count==4&&end.Qualified.Contains(end.Seconds[0].TeamId)&&end.Seconds.Skip(1).All(r=>!end.Qualified.Contains(r.TeamId)),"Mundial mejor segundo");
            Check(end.Tables.Values.All(rows=>rows.All(r=>r.Played==2)),"Mundial dos partidos por selección");
        }
        else Check(end.Qualified.Count==0&&end.NextStage is null&&end.Tables.Values.All(rows=>rows.All(r=>r.Played==4)),"Naciones sin fase eliminatoria");

    }
    if(Environment.GetEnvironmentVariable("PFS_FIFP_TEST_EXPORT") is {} path&&g==Gender.M)File.WriteAllText(path,serialized);
    Console.WriteLine($"FIFP {g}: clubes 2027/2028, grupos, fichas y selecciones OK");
}
var women=service.Create("JHT",Gender.F,2026,2026);
var male=service.Create("JHT",Gender.M,2026,2026);
int admitted=0,sections=0,retired=0,loans=0,transfers=0;
for(int i=0;i<16;i++)
{
    CourseService.Simulate(women);
    var next=service.Next(women,male:male);
    var ms=ManagementEngine.Read(next);
    ManagementEngine.Validate(next,ms);
    admitted+=ms.Events.Count(e=>e.Kind=="Fundación femenina");
    sections+=ms.Events.Count(e=>e.Kind=="Sección femenina");
    retired+=ms.Movements.Count(e=>e.Kind=="Retiro");
    loans+=ms.Loans.Count;
    transfers+=ms.Movements.Count(e=>e.Kind=="Traspaso");
    Check(next.Teams.All(t=>t.ParentId==null),"Sin filiales femeninos");
    Check(next.Teams.GroupBy(t=>t.Division).All(g=>g.Count() is 8 or 10 or 12),"Expansión válida");
    if(next.Year==2034)Check(next.Teams.Count(t=>t.Division==2)==8,"Apertura Segunda");
    if(next.Year==2042)Check(next.Teams.Count(t=>t.Division==3)==8,"Apertura Tercera");
    if(women.Teams.Any(t=>t.Division==2))Check(next.Teams.Count(t=>t.Division==1&&!women.Teams.Any(x=>x.TeamId==t.TeamId&&x.Division==1))>=2,"Ascensos femeninos");
    women=next;
}
Check(admitted>0&&sections>0&&retired>0,"Desarrollo femenino");
Console.WriteLine($"Johto F 16 ciclos: {women.Teams.Count} clubes; {admitted} independientes, {sections} secciones; {retired} retiros, {loans} cesiones, {transfers} traspasos.");
var bankrupt=service.Create("JHT",Gender.M,2026,99);
CourseService.Simulate(bankrupt);
var candidate=bankrupt.Teams.Where(t=>t.Division==6&&t.ParentId==null&&!bankrupt.Teams.Any(x=>x.ParentId==t.TeamId))
    .OrderByDescending(t=>bankrupt.Table.Single(r=>r.TeamId==t.TeamId).Rank).First();
var finance=ManagementEngine.Read(bankrupt);
finance.Funds[candidate.TeamId].Balance=-10000000;
finance.Funds[candidate.TeamId].Debt=1000000;
finance.Funds[candidate.TeamId].DistressYears=4;
bankrupt.ManagementJson=ManagementEngine.Write(finance);
var rescued=service.Next(bankrupt);
var rescue=ManagementEngine.Read(rescued);
Check(rescued.Teams.All(t=>t.TeamId!=candidate.TeamId)&&rescue.Events.Any(e=>e.TeamId==candidate.TeamId&&e.Kind=="Disolución financiera"),"Disolución financiera sin alterar cupo");
Console.WriteLine("Insolvencia sintética: refundación sin perder historial.");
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
if(args.Contains("--long"))
{
    var longCourse=service.Create("JHT",Gender.M,2026,2026);
    for(int i=0;i<25;i++)
    {
        CourseService.Simulate(longCourse);
        var n=service.Next(longCourse);
        var st=ManagementEngine.Read(n);
        ManagementEngine.Validate(n,st);
        Check(n.Teams.Count==292,"Cupo 25 campañas");
        Check(n.Players.All(p=>n.Year-p.BirthYear<35),"Edad 25 campañas");
        Console.WriteLine($"LAB {n.Year}: saldo {st.Funds.Values.Sum(f=>f.Balance)}, deuda {st.Funds.Values.Sum(f=>f.Debt)}, vulnerables {st.Funds.Values.Count(f=>f.Status=="Vulnerable")}, intervenidos {st.Funds.Values.Count(f=>f.Status=="Intervenido")}, refundaciones {st.Events.Count(e=>e.Kind=="Disolución financiera")}, retiros {st.Movements.Count(e=>e.Kind=="Retiro")}, media {n.Players.Average(p=>p.Overall):0.0}");
        longCourse=n;
    }
}
// The isolated lab omits only archived reports, not match events used for
// discipline, fatigue, penalties, standings or successor economics.
foreach(string region in new[]{"JHT","PAL"})
{
    var normal=service.Create(region,Gender.M,2026,2026);
    var light=JsonSerializer.Deserialize<Course>(JsonSerializer.Serialize(normal))!;
    CourseService.Simulate(normal);
    CourseService.Simulate(light,retainReports:false);
    Check(normal.Fixtures.All(f=>f.ReportJson is not null)&&light.Fixtures.All(f=>f.ReportJson is null),"Solo laboratorio omite actas");
    foreach(var f in normal.Fixtures)f.ReportJson=null;
    Check(JsonSerializer.Serialize(normal)==JsonSerializer.Serialize(light),"Resultados y tablas idénticos modo laboratorio "+region);
    var normalNext=service.Next(normal);var lightNext=service.Next(light);
    Check(normalNext.ManagementJson!.Replace(normalNext.Id.ToString(),"NEW-COURSE",StringComparison.OrdinalIgnoreCase)==lightNext.ManagementJson!.Replace(lightNext.Id.ToString(),"NEW-COURSE",StringComparison.OrdinalIgnoreCase),"Economía idéntica modo laboratorio "+region);
}
// Real SQLite: new compressed storage and legacy plaintext must both work
// through EF materialization and projections. Closing must not rewrite reports.
await using(var connection=new SqliteConnection("Data Source=:memory:"))
{
    await connection.OpenAsync();
    var options=new DbContextOptionsBuilder<FootballDb>().UseSqlite(connection).Options;
    Guid id=Guid.NewGuid(), successorId=Guid.NewGuid();
    string original=JsonSerializer.Serialize(new{Text=string.Concat(Enumerable.Repeat("Héctor 松本 ",200))});
    Check(MatchReportStorage.Decode(MatchReportStorage.Encode(original))==original,"Compresión reversible Unicode");
    await using(var db=new FootballDb(options))
    {
        await db.Database.EnsureCreatedAsync();
        db.Courses.Add(new Course{Id=id,Region="JHT",Gender=Gender.M,Year=2020,Status=CourseStatus.Completed,
            ManagementJson=original,Fixtures=[new Fixture{CourseId=id,Sequence=1,HomeId="a",AwayId="b",HomeGoals=2,AwayGoals=1,ReportJson=original},
                new Fixture{CourseId=id,Sequence=2,HomeId="b",AwayId="a",HomeGoals=1,AwayGoals=0,ReportJson=original},
                new Fixture{CourseId=id,Sequence=3,HomeId="a",AwayId="b",ReportJson=null}]});
        for(int year=2020;year<=2027;year++)
        {
            db.FifpEditions.Add(new FifpEdition{Id=Guid.NewGuid(),Kind="clubs",Gender=Gender.M,Year=year,Payload=original});
            if(year%2==0)db.FifpEditions.Add(new FifpEdition{Id=Guid.NewGuid(),Kind="nations",Gender=Gender.M,Year=year});
        }
        await db.SaveChangesAsync();
        await db.Database.ExecuteSqlInterpolatedAsync($"UPDATE Fixtures SET ReportJson={original} WHERE Sequence=2");
        await using var command=connection.CreateCommand();
        command.CommandText="SELECT ReportJson FROM Fixtures WHERE Sequence=1";
        Check(((string)(await command.ExecuteScalarAsync())!).StartsWith(MatchReportStorage.Prefix),"SQLite guarda acta comprimida");
        command.CommandText="SELECT ManagementJson FROM Courses";
        Check(((string)(await command.ExecuteScalarAsync())!).StartsWith(MatchReportStorage.Prefix),"SQLite guarda gestión comprimida");
        command.CommandText="SELECT Payload FROM FifpEditions WHERE Kind='clubs' LIMIT 1";
        Check(((string)(await command.ExecuteScalarAsync())!).StartsWith(MatchReportStorage.Prefix),"SQLite guarda FIFP comprimida");
        await db.Database.ExecuteSqlInterpolatedAsync($"UPDATE FifpEditions SET Payload={original} WHERE Kind='clubs' AND Year=2020");
        await db.Database.ExecuteSqlInterpolatedAsync($"UPDATE Courses SET ManagementJson={original}");

    }
    await using(var db=new FootballDb(options))
    {
        var reports=await db.Fixtures.AsNoTracking().OrderBy(f=>f.Sequence).Select(f=>f.ReportJson).ToListAsync();
        Check(reports.SequenceEqual(new string?[]{original,original,null}),"EF lee ambos formatos y conserva null");
        Check(await db.Courses.AsNoTracking().Select(c=>c.ManagementJson).SingleAsync()==original,"EF lee gestión antigua");
        Check((await db.FifpEditions.AsNoTracking().Where(e=>e.Kind=="clubs").Select(e=>e.Payload).ToListAsync()).All(x=>x==original),"EF lee FIFP antigua y comprimida");
        // Market ExecuteUpdate must use the provider's converter too.
        await db.Courses.Where(c=>c.Id==id).ExecuteUpdateAsync(set=>set.SetProperty(c=>c.ManagementJson,original));
        await using(var raw=connection.CreateCommand())
        {
            raw.CommandText="SELECT ManagementJson FROM Courses";
            Check(((string)(await raw.ExecuteScalarAsync())!).StartsWith(MatchReportStorage.Prefix),"ExecuteUpdate comprime gestión");
        }
        var store=new EfCourseStore(db);
        var old=(await store.LoadForAdvance(id,CancellationToken.None))!;
        Check(old.Fixtures.Count==3&&old.Fixtures.All(f=>f.ReportJson is null)&&old.Fixtures.Count(f=>f.Played)==2,"Cerrar curso no carga actas");
        old.Fixtures.Add(new Fixture{CourseId=id,Sequence=4,Division=-1,HomeId="a",AwayId="b",HomeGoals=1,AwayGoals=0,ReportJson=original});
        var next=new Course{Id=successorId,Region="JHT",Gender=Gender.M,Year=2021,PreviousCourseId=id,ManagementJson=original,Seed=41,
            Teams=[new CourseTeam{CourseId=successorId,TeamId="a",Name="Águila",City="Malva",InstitutionId="i",ParentId="b",CupEligible=false,Territory="Oeste",Side="N",Division=3,Group="2",Attack=62.3,Defense=55.1}],
            Table=[new Standing{CourseId=successorId,TeamId="a",Division=3,Group="2",Split="B",Rank=4,Played=1,Won=1,GoalsFor=3,GoalsAgainst=1,Points=3}],
            Players=Enumerable.Range(1,50).Select(n=>new Player{CourseId=successorId,Id=$"p{n:00}",TeamId="a",FirstName="Héctor",LastName="松本",Nationality="JHT",Position=Position.MID,Number=n,BirthYear=2000,Overall=62.5}).ToList(),
            Fixtures=Enumerable.Range(1,50).Select(n=>new Fixture{CourseId=successorId,Sequence=n,HomeId="a",AwayId="b",Group="2",Stage="Liga",Division=3,Matchday=n,LegacyStatus="LEGACY",LegacyDate="2021-01-01",LegacyMatchId=n}).ToList()};
        await store.AddSuccessor(old,next,CancellationToken.None);
        var loaded=(await store.Load(successorId,CancellationToken.None))!;
        loaded.Players=loaded.Players.OrderBy(p=>p.Id,StringComparer.Ordinal).ToList();
        loaded.Fixtures=loaded.Fixtures.OrderBy(f=>f.Sequence).ToList();
        Check(JsonSerializer.Serialize(next)==JsonSerializer.Serialize(loaded),"Inserción SQLite por lotes: equivalencia de grafo");
        var saved=await db.Fixtures.AsNoTracking().Where(f=>f.CourseId==id).OrderBy(f=>f.Sequence).Select(f=>f.ReportJson).ToListAsync();
        Check(saved.SequenceEqual(new string?[]{original,original,null,original}),"Playoff nuevo y actas históricas conservadas");
        // Reinsert the existing playoff at the end of the batch transaction:
        // the new course and every child must roll back.
        var failedId=Guid.NewGuid();
        try
        {
            await store.AddSuccessor(old,new Course{Id=failedId,Region="JHT",Gender=Gender.M,Year=2022,PreviousCourseId=successorId,
                Teams=[new CourseTeam{CourseId=failedId,TeamId="x"}]},CancellationToken.None);
            throw new Exception("Se aceptó playoff duplicado.");
        }
        catch(DbUpdateException ex) when(ex.InnerException is SqliteException sqlite&&sqlite.SqliteErrorCode==19){ }
        Check(!await db.Courses.AsNoTracking().AnyAsync(c=>c.Id==failedId)&&!await db.Teams.AsNoTracking().AnyAsync(t=>t.CourseId==failedId),"Rollback íntegro del sucesor");

        var fifp=new EfFifpStore(db);
        var clubs=await fifp.History(Gender.M,"clubs",CancellationToken.None);
        var nations=await fifp.History(Gender.M,"nations",CancellationToken.None);
        Check(clubs.Select(e=>e.Year).SequenceEqual(Enumerable.Range(2023,5))&&clubs.All(e=>e.Kind=="clubs"),"Historial clubes acotado");
        Check(nations.Count==4&&nations.All(e=>e.Kind=="nations"),"Historial nacional completo, sin clubes");
    }
}

// Measuring nested work must neither force collection nor affect sporting data.
await using(var telemetry=new PerformanceRecorder())
{
    using(telemetry.Begin("Prueba"))
    {
        using(telemetry.Begin("Fase interna"))await Task.Delay(20);
    }
    var snapshot=telemetry.Snapshot();
    Check(snapshot.Total.WallMs>0&&snapshot.Total.Samples>=2,"Medición de duración y muestreo");
    Check(snapshot.Phases.Select(p=>p.Phase).SequenceEqual(new[]{"Prueba / Fase interna","Prueba"}),"Fases jerárquicas");
    Check(snapshot.Phases.All(p=>p.Metrics.WallMs>=0&&p.Metrics.AllocatedBytes>=0),"Métricas no negativas");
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
