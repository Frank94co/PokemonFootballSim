using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

// Read-only projection of an immutable FIFP archive. Group dates are shared
// across the tournament, including matchdays on which a team has a bye.
public sealed class InternationalStandings
{
    public DateOnly[] Dates { get; }
    public int Day { get; }
    public bool FinalDay => Day>0 && Day==Dates.Length;
    public IReadOnlyDictionary<string,Standing[]> Tables { get; }
    public IReadOnlyList<InternationalGame> Matches { get; }
    public bool IncompleteHistory { get; }
    public string? NextStage { get; }
    public IReadOnlySet<string> Qualified { get; }
    public Standing[] Thirds { get; }
    public Standing[] Seconds { get; }
    public int ComparisonSlots { get; }

    public InternationalStandings(InternationalTournament tournament,int? day)
    {
        var games=tournament.Matches.Where(m=>m.Stage=="Grupos"&&m.Group is not null).ToArray();
        Dates=games.Select(m=>m.Date).Distinct().Order().ToArray();
        Day=Dates.Length==0?0:Math.Clamp(day??Dates.Length,1,Dates.Length);
        var cutoff=Day>0?Dates[Day-1]:default;
        Matches=games.Where(m=>m.Date==cutoff&&Day>0).OrderBy(m=>m.Number).ToArray();
        var tables=new Dictionary<string,Standing[]>();
        bool incomplete=false;
        foreach(var (group,ids) in tournament.Groups)
        {
            var rows=ids.ToDictionary(id=>id,id=>new Standing{TeamId=id,Group=group},StringComparer.Ordinal);
            var all=games.Where(m=>m.Group==group).ToArray();
            foreach(var m in all)
                if(rows.TryGetValue(m.HomeId,out var home)&&rows.TryGetValue(m.AwayId,out var away))
                    LeagueTable.Apply(home,away,m.HomeGoals,m.AwayGoals);
            var saved=tournament.Tables.GetValueOrDefault(group);
            if(saved is not null)
                incomplete|=saved.Length!=rows.Count||saved.Any(r=>!rows.TryGetValue(r.TeamId,out var row)||
                    r.Played!=row.Played||r.Points!=row.Points||r.GoalsFor!=row.GoalsFor||r.GoalsAgainst!=row.GoalsAgainst||
                    r.Won!=row.Won||r.Drawn!=row.Drawn||r.Lost!=row.Lost);
            // At the end prefer the official archive, which may use a historical tie-break.
            if((FinalDay||Day==0)&&saved is not null){tables[group]=saved.OrderBy(r=>r.Rank).ToArray();continue;}
            rows=ids.ToDictionary(id=>id,id=>new Standing{TeamId=id,Group=group},StringComparer.Ordinal);
            foreach(var m in all.Where(m=>Day>0&&m.Date<=cutoff))
                if(rows.TryGetValue(m.HomeId,out var home)&&rows.TryGetValue(m.AwayId,out var away))
                    LeagueTable.Apply(home,away,m.HomeGoals,m.AwayGoals);
            tables[group]=LeagueTable.Rank(rows.Values).ToArray();
        }
        Tables=tables;
        IncompleteHistory=incomplete;
        var firstKnockout=tournament.Matches.Where(m=>m.Stage!="Grupos").OrderBy(m=>m.Date).ThenBy(m=>m.Number).FirstOrDefault();
        NextStage=firstKnockout?.Stage;
        Qualified=FinalDay&&NextStage is not null?tournament.Matches.Where(m=>m.Stage==NextStage)
            .SelectMany(m=>new[]{m.HomeId,m.AwayId}).ToHashSet(StringComparer.Ordinal):new HashSet<string>(StringComparer.Ordinal);
        // On a tied imported archive, the actual next-round participants settle
        // the boundary; no assumptions about the old Python team-ID ordering.
        Standing[] Compare(int place)=>tables.Values.Where(t=>t.Length>=place).Select(t=>t[place-1])
            .OrderByDescending(r=>r.Points).ThenByDescending(r=>r.GoalDifference).ThenByDescending(r=>r.GoalsFor)
            .ThenByDescending(r=>Qualified.Contains(r.TeamId)).ThenBy(r=>r.TeamId,StringComparer.Ordinal).ToArray();
        Thirds=(tournament.Key is "CL" or "IL" or "CO")&&tournament.Groups.Count==6?Compare(3):[];
        Seconds=tournament.Key=="WC"&&tournament.Groups.Count==3?Compare(2):[];
        ComparisonSlots=Thirds.Length>0?4:Seconds.Length>0?1:0;
    }
}
