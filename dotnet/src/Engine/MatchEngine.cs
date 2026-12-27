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
        if (knockout && hg == ag)
        {
            var hp = rng.Next(2, 6); var ap = rng.Next(2, 6);
            if (hp == ap) { if (rng.NextDouble() < .5) hp++; else ap++; }
            match.HomePenalties = hp; match.AwayPenalties = ap;
        }
        var events = new List<MatchEvent>();
        AddGoals(h, hg, events, rng); AddGoals(a, ag, events, rng);
        match.ReportJson = JsonSerializer.Serialize(new MatchReport(h, a, events.OrderBy(e => e.Minute).ToArray()));
    }

    private static int Poisson(double mean, RandomSource rng)
    {
        var threshold = Math.Exp(-mean);
        var product = 1d; var count = 0;
        do { product *= rng.NextDouble(); count++; } while (product > threshold);
        return count - 1;
    }
    private static void AddGoals(SideReport side, int count, List<MatchEvent> events, RandomSource rng)
    {
        var attackers = side.Starting.Where(p => p.Position is Position.FWD or Position.MID).ToArray();
        for (var i = 0; i < count; i++)
        {
            var p = rng.Pick(attackers);
            events.Add(new MatchEvent(rng.Next(1,91), side.TeamId, p.Id, p.Name, "Gol"));
        }
    }
}
