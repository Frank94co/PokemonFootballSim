using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

public interface ICourseStore
{
    Task<IReadOnlyList<CourseSummary>> List(CancellationToken ct);
    Task<Course?> Find(string region, Gender gender, int year, CancellationToken ct);
    Task<Course?> Load(Guid id, CancellationToken ct);
    Task<Course?> LoadForAdvance(Guid id,CancellationToken ct)=>Load(id,ct);
    Task AddSuccessor(Course previous,Course successor,CancellationToken ct)=>Add(successor,ct);
    Task<Course?> LoadCupHistory(Guid id,CancellationToken ct)=>Load(id,ct);
    Task<IReadOnlyList<FifpEdition>> InternationalToSettle(Gender gender,int year,CancellationToken ct,IReadOnlyCollection<Guid>? paid=null)=>Task.FromResult<IReadOnlyList<FifpEdition>>([]);
    Task<Course?> LoadForExpansion(string region,Gender gender,int year,CancellationToken ct)=>Find(region,gender,year,ct);
    Task Add(Course course, CancellationToken ct);
    Task Save(CancellationToken ct);
}
public sealed record CourseSummary(Guid Id,string Region,Gender Gender,int Year,int Seed,CourseStatus Status,Guid? PreviousCourseId=null,bool ArchiveOnly=false,string? ImportNote=null);

public sealed record CourseStep(int Played,int Division,string Group,int Matchday,bool Completed);

public sealed class CourseService(Catalog catalog, ICourseStore store)
{
    private readonly Lazy<IReadOnlyDictionary<string,NamePool>> _names=new(catalog.LoadNames);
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
        foreach (var t in initial)
        {
            var team=new CourseTeam { CourseId=course.Id,TeamId=t.Id,Name=t.Name,City=t.City,
                InstitutionId=t.InstitutionId,ParentId=t.ParentId,CupEligible=t.CupEligible,Territory=t.Territory,Side=t.Side,
                Division=t.Division,Group=t.Group,Attack=t.Attack,Defense=t.Defense };
            course.Teams.Add(team);
            GenerateSquad(course,team);
        }
        Schedule(course);
        course.ManagementJson=ManagementEngine.Write(ManagementEngine.Initial(course));
        return course;
    }

    private void GenerateSquad(Course course,CourseTeam t)
    {
        var names=_names.Value;
        var rng=new RandomSource($"roster:{course.Seed}:{course.Year}:{t.TeamId}");
        var used=new HashSet<string>();
        for(var i=0;i<Positions.Length;i++)
        {
            var pool=names[course.Region=="ALO"&&rng.NextDouble()>=.8?"TES":course.Region];
            string first,last;
            do
            {
                first=rng.Pick(course.Gender==Gender.M?pool.Male:pool.Female);
                last=rng.Pick(pool.Surnames);
                if(course.Region=="PAL"&&rng.NextDouble()<.35)
                {
                    var second=rng.Pick(pool.Surnames);if(second!=last)last+=" "+second;
                }
            }while(!used.Add(first+" "+last));
            var overall=Math.Clamp(t.Attack-(Positions[i]==Position.FWD?0:Positions[i]==Position.MID?4:8)
                -(i<11?0:rng.Next(3,11))+rng.Normal()*5,20,97);
            course.Players.Add(new Player{CourseId=course.Id,Id=$"{t.TeamId}:{i+1:00}",TeamId=t.TeamId,FirstName=first,LastName=last,Nationality=course.Region,
                Position=Positions[i],Number=i+1,BirthYear=course.Year-rng.Next(18,35),Overall=Math.Round(overall,1)});
        }
    }
    private static (int Legs,bool Split) Format(Course course,int division)
    {
        if(course.Region!="JHT")return (2,false);
        if(course.Gender==Gender.F)return course.Teams.Count(t=>t.Division==division)==12?(3,true):(4,false);
        return JohtoRules.Format(JohtoRules.Phase(course.Teams),division);
    }
    private static void Schedule(Course course)
    {
        foreach(var t in course.Teams)course.Table.Add(new Standing{CourseId=course.Id,TeamId=t.TeamId,Division=t.Division,Group=t.Group});
        foreach(var group in course.Teams.GroupBy(t=>(t.Division,t.Group)).OrderBy(g=>g.Key.Division)
            .ThenBy(g=>int.TryParse(g.Key.Group,out var n)?n:0).ThenBy(g=>g.Key.Group,StringComparer.Ordinal))
        {
            var (legs,_)=Format(course,group.Key.Division);
            course.Fixtures.AddRange(Fixtures.RoundRobin(course.Id,group.OrderBy(t=>t.TeamId,StringComparer.Ordinal).ToArray(),legs,sequenceOffset:course.Fixtures.Count));
        }
    }
    public Course Next(Course previous,CancellationToken ct=default,Course? male=null,IReadOnlyList<FifpEdition>? international=null)
    {
        if(previous.ArchiveOnly)throw new InvalidOperationException("Curso importado de solo lectura: prepara un curso compatible en Python y vuelve a importar en otra base.");
        if(previous.Year>=9998)throw new InvalidOperationException("Límite de años alcanzado.");
        var transition=new SeasonTransition(previous,catalog,ct);
        var (teams,playoffs)=transition.Plan();
        var course=new Course{Id=Guid.NewGuid(),Region=previous.Region,Gender=previous.Gender,Year=previous.Year+1,Seed=previous.Seed,PreviousCourseId=previous.Id};
        foreach(var team in teams){team.CourseId=course.Id;course.Teams.Add(team);}
        ManagementEngine.Advance(previous,course,_names.Value[course.Region],GenerateSquad,male,ct,international);
        Schedule(course);
        previous.Fixtures.AddRange(playoffs); // append only after the successor passed validation
        return course;
    }

    public async Task<Course> Advance(Guid id,CancellationToken ct,PerformanceRecorder? profiler=null)
    {
        Course previous;
        using(profiler?.Begin("Leer curso anterior"))
            previous=await store.LoadForAdvance(id,ct)??throw new KeyNotFoundException("Curso no encontrado.");
        if(await store.Find(previous.Region,previous.Gender,previous.Year+1,ct) is {} existing)
        {
            if(existing.PreviousCourseId==id)return existing;
            throw new InvalidOperationException("Ya existe un curso independiente para ese año. No se sobrescribirá.");
        }
        Course? related=await store.LoadForExpansion(previous.Region,previous.Gender==Gender.M?Gender.F:Gender.M,previous.Year,ct);
        var paid=previous.ManagementJson is null?Array.Empty<Guid>():ManagementEngine.Read(previous).SettledInternationalEditions.ToArray();
        var international=await store.InternationalToSettle(previous.Gender,previous.Year,ct,paid);
        Course course;
        using(profiler?.Begin("Ascensos, mercado interno y economía"))
            course=Next(previous,ct,related,international);
        using(profiler?.Begin("Guardar sucesor y playoffs"))
            await store.AddSuccessor(previous,course,ct); // EF persists both in one transaction
        return course;
    }

    public async Task<Course> Initialize(string region, Gender gender, int year,int seed,CancellationToken ct)
    {
        if (await store.Find(region,gender,year,ct) is { } existing)
        {
            if(existing.Seed!=seed)throw new InvalidOperationException("Este curso ya existe con otra semilla.");
            return existing;
        }
        if((await store.List(ct)).Any(c=>c.Region==region&&c.Gender==gender))
            throw new InvalidOperationException("Ya existe un circuito: utiliza Preparar siguiente temporada.");
        var course=Create(region,gender,year,seed);
        await store.Add(course,ct);
        return course;
    }

    public static bool Simulate(Course course,CancellationToken ct=default,Course? previous=null,bool retainReports=true,bool singleStep=false)
    {
        if(course.ArchiveOnly)throw new InvalidOperationException("El curso importado es de solo lectura.");
        if(course.Status==CourseStatus.Completed)return false;
        if(singleStep&&!retainReports)throw new InvalidOperationException("La simulación por jornadas requiere conservar las actas.");
        var teams=course.Teams.ToDictionary(t=>t.TeamId,StringComparer.Ordinal);
        var squads=course.Players.GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>(IReadOnlyList<Player>)g.ToArray());
        var table=course.Table.ToDictionary(t=>t.TeamId,StringComparer.Ordinal);
        var states=new Dictionary<(int Division,string Group),CompetitionMatchState>();
        // A late cup round must not deserialize the entire league history.
        // Take a snapshot of previously played fixtures and restore a ledger
        // only when the next match actually needs that competition.
        var archivedByCompetition=course.Fixtures.Where(f=>f.Played)
            .ToLookup(f=>(f.Division,f.Group));
        CompetitionMatchState State(Fixture f)
        {
            var key=(f.Division,f.Group);
            if(!states.TryGetValue(key,out var state))
            {
                states[key]=state=new(DisciplinePolicy.Domestic(course.Region,f.Division,f.Group));
                foreach(var previousMatch in archivedByCompetition[key].OrderBy(m=>m.Sequence))
                    if(SportArchive.Read(previousMatch.ReportJson) is {} archived)state.Record(archived);
            }
            return state;
        }
        // Matchdays are sporting rounds, not invented civil dates. All divisions
        // advance together; the cup phase follows the league phase.
        var league=course.Fixtures.Where(x=>x.Stage=="Liga"&&!x.Played).OrderBy(x=>x.Sequence).ToArray();
        if(singleStep&&league.Length>0)
        {
            int day=league.Min(f=>f.Matchday);
            league=league.Where(f=>f.Matchday==day).ToArray();
        }
        foreach(var fixture in league)PlayLeague(fixture);
        foreach(var group in course.Table.GroupBy(t=>(t.Division,t.Group)).OrderBy(g=>g.Key.Division).ThenBy(g=>g.Key.Group,StringComparer.Ordinal))LeagueTable.Rank(group);
        // Generate each split after its own initial league calendar is finished.
        // A saved split is never drawn again on resume.
        foreach(var group in course.Table.GroupBy(t=>(t.Division,t.Group)).OrderBy(g=>g.Key.Division).ThenBy(g=>g.Key.Group,StringComparer.Ordinal))
        {
            if(!Format(course,group.Key.Division).Split)continue;
            if(course.Fixtures.Any(f=>f.Division==group.Key.Division&&f.Group==group.Key.Group&&f.Stage=="Liga"&&!f.Played))continue;
            if(course.Fixtures.Any(f=>f.Division==group.Key.Division&&f.Group==group.Key.Group&&f.Stage=="Liga"&&f.Matchday>33))continue;
            var ordered=LeagueTable.Rank(group);
            if(ordered.Count!=12)throw new InvalidOperationException("El split exige 12 equipos.");
            var sides=new[]{ordered.Take(6).ToArray(),ordered.Skip(6).ToArray()};
            for(int i=0;i<sides.Length;i++)
            {
                var block=sides[i];foreach(var r in block)r.Split=i==0?"A":"B";
                var members=block.Select(r=>teams[r.TeamId]).ToArray();
                var prior=members.ToDictionary(t=>t.TeamId,t=>course.Fixtures.Count(f=>f.Division==t.Division&&f.Group==t.Group&&f.HomeId==t.TeamId));
                var games=Fixtures.RoundRobin(course.Id,members,1,33,course.Fixtures.Count);
                JohtoRules.BalanceSplit(games,prior);
                if(!singleStep)foreach(var f in games)PlayLeague(f);
                course.Fixtures.AddRange(games);
            }
            LeagueTable.Rank(group);
        }
        if(singleStep&&(league.Length>0||course.Fixtures.Any(f=>f.Stage=="Liga"&&!f.Played)))return true;
        // Rebuild the deterministic bracket from its beginning, replaying stored
        // winners without touching their scores, discipline or reports.
        int sequence=course.Fixtures.Where(f=>f.Division!=0||f.LegacyMatchId.HasValue).Select(f=>f.Sequence).DefaultIfEmpty(0).Max();
        var existing=course.Fixtures.Where(f=>f.Division==0&&!f.LegacyMatchId.HasValue).ToDictionary(f=>f.Sequence);
        (string Group,int Day)? stepRound=null;
        void CheckRound(Fixture f)
        {
            if(!singleStep)return;
            var key=(f.Group,f.Matchday);
            if(stepRound.HasValue&&stepRound.Value!=key)throw new RoundBoundary();
            stepRound=key;
        }
        Fixture Append(Fixture f,bool knockout,bool neutral)
        {
            f.Sequence=++sequence;
            if(existing.TryGetValue(f.Sequence,out var saved))
            {
                if(saved.Group!=f.Group||saved.Matchday!=f.Matchday||saved.HomeId!=f.HomeId||saved.AwayId!=f.AwayId||
                    !(saved.Stage==f.Stage||saved.Stage.StartsWith(f.Stage+" (global ",StringComparison.Ordinal)))
                    throw new InvalidOperationException("El cuadro archivado no coincide con el sorteo reproducible.");
                if(!saved.Played){CheckRound(saved);Play(saved,knockout,neutral);}
                return saved;
            }
            CheckRound(f);Play(f,knockout,neutral);course.Fixtures.Add(f);return f;
        }
        try
        {
            if(course.Region=="JHT")SimulateJohtoCup();
            else new DomesticCups(course,previous,Play,ct,Append).Simulate();
        }
        catch(RoundBoundary){return true;}
        if(existing.Keys.Any(k=>k>sequence))throw new InvalidOperationException("Hay cruces archivados que no pertenecen al cuadro reconstruido.");
        course.Status=CourseStatus.Completed;
        // The isolated lab never persists match reports. Cup ties need their
        // actas until aggregate shootouts are resolved, so release them here.
        if(!retainReports)foreach(var f in course.Fixtures)f.ReportJson=null;
        return true;

        void PlayLeague(Fixture fixture)
        {
            ct.ThrowIfCancellationRequested();Play(fixture);
            LeagueTable.Apply(table[fixture.HomeId],table[fixture.AwayId],fixture.HomeGoals!.Value,fixture.AwayGoals!.Value);
        }

        void Play(Fixture match,bool knockout=false,bool neutral=false)
        {
            var rng=new RandomSource($"match:{course.Seed}:{course.Year}:{course.Region}:{course.Gender}:{match.Sequence}:{match.HomeId}:{match.AwayId}");
            State(match).Play(match,teams[match.HomeId],teams[match.AwayId],squads[match.HomeId],squads[match.AwayId],rng,knockout,neutral,retainReport:retainReports||match.Division<=0);
        }

        void SimulateJohtoCup()
        {
            int[] quotas=[10,10,10,10,12,12];
            var eligible=course.Teams.Where(t=>t.CupEligible&&t.ParentId is null);
            var active=(course.Gender==Gender.M
                ? eligible.GroupBy(t=>t.Division).OrderBy(g=>g.Key).SelectMany(g=>g.OrderBy(t=>t.Group,StringComparer.Ordinal).ThenBy(t=>t.TeamId,StringComparer.Ordinal).Take(quotas[g.Key-1]))
                : eligible.OrderBy(t=>t.TeamId,StringComparer.Ordinal)).Select(t=>t.TeamId).ToList();
            // Python prepares the first round in advance. Retain its participants,
            // dates and match IDs; only generate later rounds under the .NET engine.
            var imported=course.Fixtures.Where(f=>f.Division==0&&f.Group=="Copa"&&f.LegacyMatchId.HasValue).OrderBy(f=>f.Sequence).ToArray();
            int previousRound=0;
            if(imported.Length>0)
            {
                var entered=imported.SelectMany(f=>new[]{f.HomeId,f.AwayId}).ToHashSet();
                active=course.Gender==Gender.F?active.Where(t=>!entered.Contains(t)).ToList():[];
                foreach(var f in imported)
                {
                    if(!f.Played){CheckRound(f);Play(f,true);}
                    active.Add(f.HomeGoals>f.AwayGoals||(f.HomeGoals==f.AwayGoals&&f.HomePenalties>f.AwayPenalties)?f.HomeId:f.AwayId);
                }
                previousRound=imported.Max(f=>f.Matchday);
            }
            if(active.Count>1)Cup(active,[],"Copa",0,false,previousRound);
            else if(imported.Length==0)throw new InvalidOperationException("Copa sin participantes.");

        }
        void Cup(List<string> active,List<string> direct,string group,int target,bool seeded,int previousRound=0)
        {
            var draw=new RandomSource($"cup:{course.Seed}:{course.Year}:{course.Gender}:{group}");
            int stage=previousRound;
            List<string> Round(List<string> entries,int next,string label,bool preliminary)
            {
                ct.ThrowIfCancellationRequested();
                draw.Shuffle(entries);
                if(preliminary&&seeded)entries=entries.OrderByDescending(id=>teams[id].Division).ToList();
                int games=entries.Count-next;
                if(games<0||games*2>entries.Count)throw new InvalidOperationException("Cuadro de copa inválido.");
                var winners=entries.Skip(games*2).ToList();
                ++stage;
                for(int i=0;i<games;i++)
                {
                    var home=entries[i*2];var away=entries[i*2+1];
                    if(seeded&&teams[home].Division<teams[away].Division)(home,away)=(away,home);
                    var f=new Fixture{CourseId=course.Id,Sequence=course.Fixtures.Count+1,Division=0,
                        Group=group,Matchday=stage,Stage=label,HomeId=home,AwayId=away};
                    f=Append(f,true,false);
                    winners.Add(f.HomeGoals>f.AwayGoals||(f.HomeGoals==f.AwayGoals&&f.HomePenalties>f.AwayPenalties)?home:away);
                }
                return winners;
            }
            if(target>0&&active.Count>target)
            {
                int power=1;while(power*2<=active.Count)power*=2;
                if(power<active.Count&&power>=target)active=Round(active,power,"Preliminar",true);
                int i=1;
                while(active.Count>target)active=Round(active,Math.Max(target,(active.Count+1)/2),$"Clasificatoria {i++}",false);
            }
            active.AddRange(direct);
            if(active.Count<2)throw new InvalidOperationException("Copa sin participantes.");
            while(active.Count>1)
            {
                int power=1;while(power*2<active.Count)power*=2;
                string label=active.Count==2?"Final":active.Count==4?"Semifinal":active.Count==8?"Cuartos":active.Count==16?"Octavos":active.Count==power*2?$"Ronda de {active.Count}":"Ronda adicional";
                active=Round(active,power,label,false);
            }
        }

    }

    private sealed class RoundBoundary:Exception { }

    public async Task<CourseStep> Step(Guid id,int revision,CancellationToken ct)
    {
        var course=await store.Load(id,ct)??throw new KeyNotFoundException("Curso no encontrado.");
        if(course.Revision!=revision)throw new InvalidOperationException("El curso ha cambiado. Revisa la jornada actual antes de continuar.");
        if(course.Status==CourseStatus.Completed)throw new InvalidOperationException("El curso ya está finalizado.");
        var played=course.Fixtures.Where(f=>f.Played).Select(f=>f.Sequence).ToHashSet();
        await RunLoaded(course,ct,null,true);
        var added=course.Fixtures.Where(f=>f.Played&&!played.Contains(f.Sequence)).OrderBy(f=>f.Sequence).ToArray();
        var first=added.FirstOrDefault();
        return new(added.Length,first?.Division??1,first?.Group??"1",first?.Matchday??0,course.Status==CourseStatus.Completed);
    }

    public async Task<Course> Run(Guid id,CancellationToken ct,PerformanceRecorder? profiler=null)
    {
        Course course;
        using(profiler?.Begin("Leer curso"))
            course=await store.Load(id,ct)??throw new KeyNotFoundException("Curso no encontrado.");
        await RunLoaded(course,ct,profiler,false);
        return course;
    }
    private async Task RunLoaded(Course course,CancellationToken ct,PerformanceRecorder? profiler,bool singleStep)
    {
        if(course.ArchiveOnly)throw new InvalidOperationException("El curso importado es de solo lectura.");
        if(course.Status!=CourseStatus.Completed)
        {
            var catalogTeams=catalog.Load(course.Region).ToDictionary(t=>t.Id,StringComparer.Ordinal);
            foreach(var t in course.Teams)
                if(catalogTeams.TryGetValue(t.TeamId,out var original)){t.Territory??=original.Territory;t.Side??=original.Side;}
            // A league-only step never needs the previous season's cup history.
            bool needsCupHistory=!singleStep||!course.Fixtures.Any(f=>f.Stage=="Liga"&&!f.Played);
            Course? previous=needsCupHistory&&course.PreviousCourseId is {} previousId?await store.LoadCupHistory(previousId,ct):null;
            bool simulated;
            using(profiler?.Begin("Motor de partidos y actas"))
                simulated=Simulate(course,ct,previous,singleStep:singleStep);
            if(simulated)
            {
                ++course.Revision;
                using(profiler?.Begin("Guardar resultados y comprimir actas"))
                    await store.Save(ct);
            }
        }
    }
}
