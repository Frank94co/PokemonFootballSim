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

    public static IReadOnlyList<Standing> Rank(IEnumerable<Standing> rows)
    {
        var sorted = rows.OrderBy(r => r.Split == "B" ? 1 : 0).ThenByDescending(r => r.Points)
            .ThenByDescending(r => r.GoalDifference).ThenByDescending(r => r.GoalsFor)
            .ThenBy(r => r.TeamId, StringComparer.Ordinal).ToArray();
        for (var i = 0; i < sorted.Length; i++) sorted[i].Rank = i + 1;
        return sorted;
    }
}
