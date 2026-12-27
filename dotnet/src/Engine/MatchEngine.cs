using System.Text.Json;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

public static class MatchEngine
{
    private static readonly (int Def, int Mid, int Fwd)[] Shapes =
        [(4,4,2),(4,3,3),(4,5,1),(3,5,2),(3,4,3),(5,3,2),(5,4,1)];

    public static SideReport Select(string teamId, IReadOnlyList<Player> squad)
    {
        var byPosition = squad.GroupBy(p => p.Position).ToDictionary(g => g.Key, g =>
            g.OrderByDescending(x => x.Overall).ThenBy(x => x.Number).ToArray());
        var candidates = Shapes.Select(shape => (shape, players:
            (byPosition.GetValueOrDefault(Position.GK) ?? []).Take(1)
                .Concat((byPosition.GetValueOrDefault(Position.DEF) ?? []).Take(shape.Def))
                .Concat((byPosition.GetValueOrDefault(Position.MID) ?? []).Take(shape.Mid))
                .Concat((byPosition.GetValueOrDefault(Position.FWD) ?? []).Take(shape.Fwd)).ToArray()))
            .Where(x => x.players.Length == 11)
            .OrderByDescending(x => x.players.Sum(p => p.Overall)).ToArray();
        if (candidates.Length == 0) throw new InvalidOperationException($"Plantilla sin once válido: {teamId} ({squad.Count} jugadores; {string.Join(", ", Enum.GetValues<Position>().Select(pos=>$"{pos}: {squad.Count(p=>p.Position==pos)}"))}).");
        var chosen = candidates[0];
        var ids = chosen.players.Select(p => p.Id).ToHashSet();
        static PlayerSnapshot Snapshot(Player p) =>
            new(p.Id, p.FirstName + " " + p.LastName, p.Position, p.Number, p.Overall);
        return new SideReport(teamId, $"{chosen.shape.Def}-{chosen.shape.Mid}-{chosen.shape.Fwd}",
            chosen.players.Select(Snapshot).ToArray(), squad.Where(p => !ids.Contains(p.Id))
                .OrderByDescending(p => p.Overall).Take(9).Select(Snapshot).ToArray());
    }

    public static void Play(Fixture match, CourseTeam home, CourseTeam away,
        IReadOnlyList<Player> homePlayers, IReadOnlyList<Player> awayPlayers, RandomSource rng, bool knockout = false, bool neutral = false)
    {
        if (match.Played) throw new InvalidOperationException("Partido ya finalizado.");
        var h = Select(home.TeamId, homePlayers);
        var a = Select(away.TeamId, awayPlayers);
        var hQuality = h.Starting.Average(x => x.Overall);
        var aQuality = a.Starting.Average(x => x.Overall);
        var hg = Poisson(Math.Clamp((neutral?1.225:1.4) * Math.Exp((home.Attack - away.Defense + .25*(hQuality-aQuality))/45), .15, 6), rng);
        var ag = Poisson(Math.Clamp((neutral?1.225:1.05) * Math.Exp((away.Attack - home.Defense + .25*(aQuality-hQuality))/45), .15, 6), rng);
        match.HomeGoals = hg; match.AwayGoals = ag;
        var events = new List<MatchEvent>();
        AddEvents(h, hg, events, rng); AddEvents(a, ag, events, rng);
        match.ReportJson = JsonSerializer.Serialize(new MatchReport(h, a, events.OrderBy(e => e.Minute).ToArray()));
        if(knockout && hg==ag) ResolveShootout(match,rng);
    }

    // Used for single matches and aggregate ties. A report is already present
    // in either case, and only the deciding fixture receives the shootout.
    public static (int Home,int Away) ResolveShootout(Fixture match,RandomSource rng)
    {
        var report=JsonSerializer.Deserialize<MatchReport>(match.ReportJson!)
            ??throw new InvalidOperationException("No hay acta para la tanda de penaltis.");
        var result=Shootout(report,rng);
        match.HomePenalties=result.Home;match.AwayPenalties=result.Away;
        match.ReportJson=JsonSerializer.Serialize(result.Report);
        return (result.Home,result.Away);
    }

    private static List<PlayerSnapshot> OnPitch(MatchReport report,SideReport side)
    {
        var active=side.Starting.ToList();
        foreach(var e in report.Events.Where(e=>e.TeamId==side.TeamId))
        {
            if(e.Kind=="Tarjeta roja")active.RemoveAll(p=>p.Id==e.PlayerId);
            else if(e.Kind=="Sustitución"&&e.PlayerOutId is not null)
            {
                active.RemoveAll(p=>p.Id==e.PlayerOutId);
                active.Add(side.Bench.Single(p=>p.Id==e.PlayerId));
            }
        }
        return active.OrderByDescending(p=>p.Overall).ThenBy(p=>p.Number).ToList();
    }

    public static (int Home,int Away,MatchReport Report) Shootout(MatchReport report,RandomSource rng)
    {
        var home=OnPitch(report,report.Home);var away=OnPitch(report,report.Away);
        // Equalise eligible players; keep the goalkeeper available.
        int size=Math.Min(home.Count,away.Count);
        if(size<1)throw new InvalidOperationException("Tanda sin lanzadores elegibles.");
        foreach(var pool in new[]{home,away})
            while(pool.Count>size)pool.RemoveAt(pool.FindLastIndex(p=>p.Position!=Position.GK));
        int[] taken=[0,0],goals=[0,0];
        var order=new[]{home,away};var sides=new[]{report.Home,report.Away};
        var kicks=new List<PenaltyKick>();
        int turn=rng.Next(0,2);
        while(true)
        {
            var kicker=order[turn][taken[turn]%size];
            bool scored=rng.NextDouble()<Math.Clamp(.74+(kicker.Overall-65)*.002,.58,.88);
            taken[turn]++;if(scored)goals[turn]++;
            kicks.Add(new(kicks.Count+1,sides[turn].TeamId,kicker.Id,kicker.Name,scored));
            if(taken[0]<=5&&taken[1]<=5)
            {
                if(goals[0]>goals[1]+5-taken[1]||goals[1]>goals[0]+5-taken[0])break;
            }
            else if(taken[0]==taken[1]&&goals[0]!=goals[1])break;
            turn=1-turn;
        }
        return (goals[0],goals[1],report with{Shootout=kicks.ToArray()});
    }

    private static int Poisson(double mean, RandomSource rng)
    {
        var threshold = Math.Exp(-mean);
        var product = 1d; var count = 0;
        do { product *= rng.NextDouble(); count++; } while (product > threshold);
        return count - 1;
    }
    private static void AddEvents(SideReport side,int count,List<MatchEvent> events,RandomSource rng)
    {
        var active=side.Starting.ToList();
        var bench=side.Bench.ToList();
        var booked=new HashSet<string>();
        // Goals are sampled by the existing score model, then all events are
        // resolved in time order so only the players on the pitch participate.
        var schedule=new List<(int Minute,int Kind)>();
        for(int i=0;i<count;i++)schedule.Add((rng.Next(1,91),0));
        for(int i=0,n=rng.Next(0,5);i<n;i++)schedule.Add((rng.Next(1,91),1));
        if(rng.NextDouble()<.12)schedule.Add((rng.Next(1,91),2));
        for(int i=0;i<3;i++)schedule.Add((rng.Next(50,89),3));
        foreach(var (minute,kind) in schedule.OrderBy(x=>x.Minute).ThenBy(x=>x.Kind))
        {
            if(kind==0)
            {
                var candidates=active.Where(p=>p.Position is Position.FWD or Position.MID).ToArray();
                if(candidates.Length==0)candidates=active.ToArray();
                var p=rng.Pick(candidates);events.Add(new(minute,side.TeamId,p.Id,p.Name,"Gol"));
            }
            else if(kind==1)
            {
                var candidates=active.Where(p=>!booked.Contains(p.Id)).ToArray();
                if(candidates.Length==0)continue;
                var p=rng.Pick(candidates);booked.Add(p.Id);events.Add(new(minute,side.TeamId,p.Id,p.Name,"Tarjeta amarilla"));
            }
            else if(kind==2)
            {
                var p=rng.Pick(active.Where(p=>p.Position!=Position.GK).ToArray());
                active.Remove(p);events.Add(new(minute,side.TeamId,p.Id,p.Name,"Tarjeta roja"));
            }
            else
            {
                var choices=bench.Where(p=>p.Position!=Position.GK&&active.Any(a=>a.Position==p.Position&&!side.Bench.Any(b=>b.Id==a.Id))).ToArray();
                if(choices.Length==0)continue;
                var incoming=rng.Pick(choices);
                var outgoing=rng.Pick(active.Where(p=>p.Position==incoming.Position&&!side.Bench.Any(b=>b.Id==p.Id)).ToArray());
                active.Remove(outgoing);bench.Remove(incoming);active.Add(incoming);
                events.Add(new(minute,side.TeamId,incoming.Id,incoming.Name,"Sustitución",outgoing.Id,outgoing.Name));
            }
        }
    }
}
