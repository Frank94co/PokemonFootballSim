using System.Text.Json;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;
public sealed record FifpSummary(Guid Id,string Kind,Gender Gender,int Year,int Seed);
public interface IFifpStore
{
    Task<IReadOnlyList<FifpSummary>> List(CancellationToken ct);
    Task<FifpEdition?> Find(string kind,Gender gender,int year,CancellationToken ct);
    Task<FifpEdition?> Load(Guid id,CancellationToken ct);
    Task<IReadOnlyList<FifpEdition>> History(Gender gender,string kind,CancellationToken ct);
    Task<IReadOnlyList<Course>> Domestic(Gender gender,int year,CancellationToken ct);
    Task Add(FifpEdition edition,CancellationToken ct);
}
public sealed class FifpService(IFifpStore store)
{
    public static InternationalEdition Decode(FifpEdition row)=>JsonSerializer.Deserialize<InternationalEdition>(row.Payload)??throw new InvalidDataException("Edición internacional inválida.");
    public async Task<FifpEdition> Run(string kind,Gender gender,int year,int seed,CancellationToken ct)
    {
        if(kind is not ("clubs" or "worldcup" or "nations")||!Enum.IsDefined(gender)||year is <1901 or >9997)throw new InvalidOperationException("Edición no válida.");
        if(await store.Find(kind,gender,year,ct) is {} old)
        {
            if(old.Seed!=seed)throw new InvalidOperationException("La edición ya existe con otra semilla; no se sobrescribirá.");
            return old;
        }
        var history=(await store.History(gender,kind,ct)).Select(Decode).ToArray();
        var last=history.Where(e=>e.Kind==kind).OrderBy(e=>e.Year).LastOrDefault();
        int interval=kind=="clubs"?1:kind=="worldcup"?4:2;
        if(last is not null&&year!=last.Year+interval)throw new InvalidOperationException($"La siguiente edición de {kind} debe ser {last.Year+interval}.");
        var courses=await store.Domestic(gender,year-1,ct);
        var missing=InternationalEngine.Regions.Where(r=>!courses.Any(c=>c.Region==r&&c.Status==CourseStatus.Completed)).ToArray();
        if(missing.Length>0)throw new InvalidOperationException($"Completa el curso doméstico {year-1} de: {string.Join(", ",missing)}.");
        if(courses.Any(c=>c.ArchiveOnly))throw new InvalidOperationException("No se puede crear una nueva edición FIFP desde plantillas históricas de Python no conservadas.");
        var selected=courses.ToDictionary(c=>c.Region);
        InternationalEdition value;
        if(kind=="clubs")
        {
            var domestic=selected.ToDictionary(x=>x.Key,x=>Qualification(x.Value));
            value=InternationalEngine.Clubs(gender,year,seed,domestic,history.Where(e=>e.Kind=="clubs").ToArray());
        }
        else value=InternationalEngine.Nations(kind,gender,year,seed,NationalTeams(gender,courses),history);
        value.DomesticCourses=selected.ToDictionary(x=>x.Key,x=>x.Value.Id);
        var record=new FifpEdition{Id=Guid.NewGuid(),Kind=kind,Gender=gender,Year=year,Seed=seed,Payload=JsonSerializer.Serialize(value)};
        await store.Add(record,ct);return record;
    }
    private static string Winner(Fixture m)=>m.HomeGoals>m.AwayGoals||(m.HomeGoals==m.AwayGoals&&m.HomePenalties>m.AwayPenalties)?m.HomeId:m.AwayId;
    private static string Loser(Fixture m)=>Winner(m)==m.HomeId?m.AwayId:m.HomeId;
    public static DomesticQualification Qualification(Course c,bool projection=false)
    {
        if(c.Status!=CourseStatus.Completed)throw new InvalidOperationException($"{c.Region}: termina el curso {c.Year}.");
        var groups=c.Players.GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>g.OrderBy(p=>p.Number).ToArray());
        var all=c.Teams.Where(t=>t.ParentId is null).Select(t=>new InternationalTeam(t.TeamId,t.Name,c.Region,t.Division,t.Attack,t.Defense,projection?[]:groups[t.TeamId],c.Id)).ToDictionary(t=>t.Id);
        var cupName=c.Region switch{"GAL"=>"FA Cup","KAL"=>"Coupe de Kalos","PAL"=>"Copa de Paldea","ALO"=>c.Gender==Gender.M?"Copa de Alola":"Copa femenina de Alola",_=>"Copa"};
        var cup=c.Fixtures.SingleOrDefault(m=>m.Division==0&&m.Group==cupName&&m.Stage=="Final"&&m.Played)
            ??throw new InvalidOperationException($"{c.Region}: falta la final de {cupName} {c.Year} (una edición antigua sin copa no se reconstruye).");
        var rows=c.Table.Where(t=>t.Division==1).OrderBy(t=>t.Rank).ToArray();IEnumerable<string> ranked=rows.Select(t=>t.TeamId);
        if(c.Region=="ALO"&&c.Gender==Gender.M)
        {
            var championship=c.Fixtures.SingleOrDefault(m=>m.Division==0&&m.Group=="Campeonato de Alola"&&m.Stage=="Final"&&m.Played)
                ??throw new InvalidOperationException("Alola: falta el campeonato absoluto.");
            var island=rows.OrderByDescending(t=>(decimal)t.Points/Math.Max(t.Played,1)).ThenByDescending(t=>(decimal)t.GoalDifference/Math.Max(t.Played,1))
                .ThenByDescending(t=>(decimal)t.GoalsFor/Math.Max(t.Played,1)).ThenBy(t=>t.TeamId,StringComparer.Ordinal).Select(t=>t.TeamId).ToArray();
            var semifinalists=c.Fixtures.Where(m=>m.Division==0&&m.Group=="Campeonato de Alola"&&m.Stage=="Semifinales").Select(Loser).OrderBy(id=>Array.IndexOf(island,id));
            ranked=new[]{Winner(championship),Loser(championship)}.Concat(semifinalists).Concat(island).Distinct();
        }
        int? cap=null;
        if(c.Region=="JHT"&&c.Gender==Gender.M)
        {
            int phase=JohtoRules.Phase(c.Teams);
            ranked=ranked.Take(rows.Length-(phase==5?3:1));
            if(phase<5)cap=(int)(rows.Length*.65);
        }
        return new(ranked.Where(all.ContainsKey).Select(id=>all[id]).ToArray(),all.Values.ToArray(),all.GetValueOrDefault(Winner(cup)),cap);
    }
    public static InternationalTeam[] NationalTeams(Gender g,IEnumerable<Course> courses)
    {
        var order=InternationalEngine.InitialNations(g).SelectMany(x=>x).ToArray();
        var all=courses.ToArray();
        var byNationality=all.SelectMany(c=>c.Players.Select(p=>(Player:p,Nation:WorldMarket.Nation(p,c.Region)))).ToLookup(p=>p.Nation,p=>p.Player);
        return all.Select(c=>
        {
            // Nationality is independent of registration; legacy IDs retain their federation of origin.
            var pool=byNationality[c.Region];var squad=new List<Player>();
            foreach(var (pos,n) in new[]{(Position.GK,3),(Position.DEF,8),(Position.MID,8),(Position.FWD,4)})
            {
                var best=pool.Where(p=>p.Position==pos).OrderByDescending(p=>p.Overall).ThenBy(p=>p.Id,StringComparer.Ordinal).Take(n).ToArray();
                if(best.Length!=n)throw new InvalidOperationException($"{c.Region}: convocatoria insuficiente.");
                foreach(var p in best)squad.Add(new Player{Id=p.Id,TeamId=p.TeamId,CourseId=p.CourseId,Number=squad.Count+1,FirstName=p.FirstName,LastName=p.LastName,Nationality=WorldMarket.Nation(p,c.Region),Position=p.Position,BirthYear=p.BirthYear,Overall=p.Overall});
            }
            int rank=Array.IndexOf(order,c.Region);double baseline=rank<8?99-rank*4:60;
            double attack=squad.Where(p=>p.Position is Position.MID or Position.FWD).Take(6).Average(p=>p.Overall);
            double defense=squad.Where(p=>p.Position is Position.GK or Position.DEF).Take(5).Average(p=>p.Overall);
            return new InternationalTeam(c.Region,Catalog.Federations.Single(x=>x.Code==c.Region).Name,c.Region,0,.7*baseline+.3*attack,.7*baseline+.3*defense,squad.ToArray(),c.Id);
        }).ToArray();
    }
}
