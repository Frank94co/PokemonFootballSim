using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

public static class LeagueTable
{
    public static void Apply(Standing home, Standing away, int h, int a)
    {
        if (h < 0 || a < 0 || home.TeamId == away.TeamId) throw new ArgumentException("Resultado inválido.");
        home.Played++; away.Played++;
        home.GoalsFor += h; home.GoalsAgainst += a;
        away.GoalsFor += a; away.GoalsAgainst += h;
        if (h > a) { home.Won++; away.Lost++; home.Points += 3; }
        else if (h < a) { away.Won++; home.Lost++; away.Points += 3; }
        else { home.Drawn++; away.Drawn++; home.Points++; away.Points++; }
    }

    // Reconstruct only from archived league scores, never from today's totals.
    // Existing split membership becomes visible at the close of its regular phase.
    public static IReadOnlyList<Standing> AtMatchday(IEnumerable<Standing> membership,IEnumerable<Fixture> scores,int day,int splitAfter=33)
    {
        var rows=membership.Select(r=>new Standing{CourseId=r.CourseId,TeamId=r.TeamId,Division=r.Division,Group=r.Group,
            Split=day>=splitAfter?r.Split:null}).ToDictionary(r=>r.TeamId,StringComparer.Ordinal);
        foreach(var f in scores.Where(f=>f.Played&&f.Matchday<=day&&f.Division>0&&f.Stage=="Liga"))
            if(rows.TryGetValue(f.HomeId,out var home)&&rows.TryGetValue(f.AwayId,out var away))
                Apply(home,away,f.HomeGoals!.Value,f.AwayGoals!.Value);
        return Rank(rows.Values);
    }

    public static IReadOnlyList<Standing> Rank(IEnumerable<Standing> rows)
    {
        var sorted = rows.OrderBy(r => r.Split == "B" ? 1 : 0).ThenByDescending(r => r.Points)
            .ThenByDescending(r => r.GoalDifference).ThenByDescending(r => r.GoalsFor)
            .ThenBy(r => r.TeamId, StringComparer.Ordinal).ToArray();
        for (var i = 0; i < sorted.Length; i++) sorted[i].Rank = i + 1;
        return sorted;
    }
}
