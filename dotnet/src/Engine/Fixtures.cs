using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

public static class Fixtures
{
    public static List<Fixture> RoundRobin(Guid courseId, IReadOnlyList<CourseTeam> teams, int legs,
        int dayOffset = 0, int sequenceOffset = 0, string stage = "Liga")
    {
        if (teams.Count < 2 || legs < 1 || teams.Select(t => t.TeamId).Distinct().Count() != teams.Count)
            throw new ArgumentException("Grupo o formato inválido.");
        var slots = teams.Cast<CourseTeam?>().ToList();
        if (slots.Count % 2 != 0) slots.Add(null);
        var rounds = slots.Count - 1;
        var output = new List<Fixture>();

        for (var leg = 0; leg < legs; leg++)
        {
            var ring = slots.ToList();
            for (var day = 0; day < rounds; day++)
            {
                for (var i = 0; i < ring.Count / 2; i++)
                {
                    var home = ring[i];
                    var away = ring[ring.Count - 1 - i];
                    if (home is null || away is null) continue;
                    // Rotate host for the fixed team's encounters and alternate legs.
                    if ((i == 0 && day % 2 == 1) ^ (leg % 2 == 1))
                        (home, away) = (away, home);
                    // Balanced orientation for the single third leg in a 12-team group.
                    if (legs == 3 && leg == 2 && teams.Count == 12)
                    {
                        var h = IndexOf(teams, home.TeamId);
                        var a = IndexOf(teams, away.TeamId);
                        var diff = (a - h + 12) % 12;
                        if (diff > 6 || (diff == 6 && h > a)) (home, away) = (away, home);
                    }
                    output.Add(new Fixture { CourseId = courseId, Sequence = sequenceOffset + output.Count + 1,
                        Division = home.Division, Group = home.Group, Matchday = dayOffset + leg * rounds + day + 1,
                        Stage = stage, HomeId = home.TeamId, AwayId = away.TeamId });
                }
                var last = ring[^1];
                ring.RemoveAt(ring.Count - 1);
                ring.Insert(1, last);
            }
        }
        return output;
    }

    private static int IndexOf(IReadOnlyList<CourseTeam> teams, string id)
    {
        for (var i = 0; i < teams.Count; i++) if (teams[i].TeamId == id) return i;
        throw new ArgumentException("Equipo no inscrito.");
    }
}
