using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

public interface ICourseStore
{
    Task<IReadOnlyList<CourseSummary>> List(CancellationToken ct);
    Task<Course?> Find(string region, Gender gender, int year, CancellationToken ct);
    Task<Course?> Load(Guid id, CancellationToken ct);
    Task Add(Course course, CancellationToken ct);
    Task Save(CancellationToken ct);
}
public sealed record CourseSummary(Guid Id,string Region,Gender Gender,int Year,int Seed,CourseStatus Status);

public sealed class CourseService(Catalog catalog, ICourseStore store)
{
    private static readonly Position[] Positions =
    [Position.GK,Position.DEF,Position.DEF,Position.DEF,Position.DEF,Position.MID,Position.MID,Position.MID,Position.MID,
     Position.FWD,Position.FWD,Position.GK,Position.DEF,Position.DEF,Position.DEF,Position.MID,Position.MID,
     Position.MID,Position.MID,Position.FWD,Position.FWD,Position.FWD,Position.MID,Position.FWD,Position.MID];

    public Course Create(string region, Gender gender, int year, int seed)
    {
        if (year is < 1900 or > 9998) throw new ArgumentOutOfRangeException(nameof(year));
        var initial = catalog.Load(region).Where(t => t.Gender == gender).ToArray();
        if (initial.Length == 0) throw new InvalidOperationException("No hay clubes en esta rama.");
        var course = new Course { Id=Guid.NewGuid(), Region=region, Gender=gender, Year=year, Seed=seed };
        var names = catalog.LoadNames();
        foreach (var t in initial)
        {
            course.Teams.Add(new CourseTeam { CourseId=course.Id,TeamId=t.Id,Name=t.Name,City=t.City,
                InstitutionId=t.InstitutionId,ParentId=t.ParentId,CupEligible=t.CupEligible,
                Division=t.Division,Group=t.Group,Attack=t.Attack,Defense=t.Defense });
            course.Table.Add(new Standing { CourseId=course.Id,TeamId=t.Id,Division=t.Division,Group=t.Group });
            var rng = new RandomSource($"roster:{seed}:{year}:{t.Id}");
            var used = new HashSet<string>();
            for (var i=0;i<Positions.Length;i++)
            {
                var pool = names[region == "ALO" && rng.NextDouble() >= .8 ? "TES" : region];
                string first,last;
                do
                {
                    first=rng.Pick(gender==Gender.M?pool.Male:pool.Female);
                    last=rng.Pick(pool.Surnames);
                    if(region=="PAL"&&rng.NextDouble()<.35)
                    {
                        var second=rng.Pick(pool.Surnames);
                        if(second!=last)last+=" "+second;
                    }
                } while(!used.Add(first+" "+last));
                var overall = Math.Clamp(t.Attack - (Positions[i]==Position.FWD?0:Positions[i]==Position.MID?4:8)
                    - (i<11?0:rng.Next(3,11)) + rng.Normal()*5, 20,97);
                course.Players.Add(new Player { CourseId=course.Id,Id=$"{t.Id}:{i+1:00}",TeamId=t.Id,
                    FirstName=first, LastName=last, Position=Positions[i], Number=i+1,
                    BirthYear=year-rng.Next(18,35), Overall=Math.Round(overall,1) });
            }
        }
        foreach (var group in course.Teams.GroupBy(t => (t.Division,t.Group)).OrderBy(g => g.Key.Division).ThenBy(g => g.Key.Group))
        {
            var legs = region=="JHT" && (gender==Gender.F || group.Key.Division<=4) ? 4 : 2;
            course.Fixtures.AddRange(Fixtures.RoundRobin(course.Id,group.ToArray(),legs,sequenceOffset:course.Fixtures.Count));
        }
        return course;
    }

    public async Task<Course> Initialize(string region, Gender gender, int year,int seed,CancellationToken ct)
    {
        if (await store.Find(region,gender,year,ct) is { } existing)
        {
            if(existing.Seed!=seed)throw new InvalidOperationException("Este curso ya existe con otra semilla.");
            return existing;
        }
        // In this version each course is an independent inaugural experiment, never
        // presented as a promotion/transfer continuation of another course.
        var course=Create(region,gender,year,seed);
        await store.Add(course,ct);
        return course;
    }

    public static bool Simulate(Course course,CancellationToken ct=default)
    {
        if(course.Status==CourseStatus.Completed)return false;
        var teams=course.Teams.ToDictionary(t=>t.TeamId,StringComparer.Ordinal);
        var squads=course.Players.GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>(IReadOnlyList<Player>)g.ToArray());
        var table=course.Table.ToDictionary(t=>t.TeamId,StringComparer.Ordinal);
        foreach(var fixture in course.Fixtures.Where(x=>x.Stage=="Liga"&&!x.Played).OrderBy(x=>x.Sequence))
        {
            ct.ThrowIfCancellationRequested();
            Play(fixture);
            LeagueTable.Apply(table[fixture.HomeId],table[fixture.AwayId],fixture.HomeGoals!.Value,fixture.AwayGoals!.Value);
        }
        foreach(var group in course.Table.GroupBy(t=>(t.Division,t.Group)))LeagueTable.Rank(group);
        if(course.Region=="JHT")SimulateJohtoCup();
        // Other regions' distinct cup formats and future seasons are intentionally
        // not silently approximated in the inaugural engine.
        course.Status=CourseStatus.Completed;
        return true;

        void Play(Fixture match,bool knockout=false)
        {
            var rng=new RandomSource($"match:{course.Seed}:{course.Year}:{course.Region}:{course.Gender}:{match.Sequence}:{match.HomeId}:{match.AwayId}");
            MatchEngine.Play(match,teams[match.HomeId],teams[match.AwayId],squads[match.HomeId],squads[match.AwayId],rng,knockout);
        }

        void SimulateJohtoCup()
        {
            int[] quotas=[10,10,10,10,12,12];
            var eligible=course.Teams.Where(t=>t.CupEligible&&t.ParentId is null);
            var active=(course.Gender==Gender.M
                ? eligible.GroupBy(t=>t.Division).OrderBy(g=>g.Key).SelectMany(g=>g.Take(quotas[g.Key-1]))
                : eligible).Select(t=>t.TeamId).ToList();
            if(active.Count<2)throw new InvalidOperationException("Copa sin participantes.");
            var draw=new RandomSource($"cup:{course.Seed}:{course.Year}:{course.Gender}");
            var stage=0;
            while(active.Count>1)
            {
                ct.ThrowIfCancellationRequested();
                draw.Shuffle(active);
                var power=1;while(power*2<active.Count)power*=2;
                var games=active.Count-power;
                var winners=active.Skip(games*2).ToList();
                var label=power switch {1=>"Final",2=>"Semifinal",4=>"Cuartos",8=>"Octavos",_=>$"Ronda de {power*2}"};
                for(var i=0;i<games;i++)
                {
                    var home=active[i*2];var away=active[i*2+1];
                    var f=new Fixture{CourseId=course.Id,Sequence=course.Fixtures.Count+1,Division=0,
                        Group="Copa",Matchday=stage+1,Stage=label,HomeId=home,AwayId=away};
                    Play(f,true);
                    course.Fixtures.Add(f);
                    winners.Add(f.HomeGoals>f.AwayGoals||(f.HomeGoals==f.AwayGoals&&f.HomePenalties>f.AwayPenalties)?home:away);
                }
                active=winners;stage++;
            }
        }
    }

    public async Task<Course> Run(Guid id,CancellationToken ct)
    {
        var course=await store.Load(id,ct)??throw new KeyNotFoundException("Curso no encontrado.");
        if(Simulate(course,ct))await store.Save(ct);
        return course;
    }
}
