using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

// Independent ledgers, one per competition and season. No changes to the roster
// or database. Archived lineups explain who served a suspension.
public sealed record DisciplinePolicy(int YellowLimit=5,int RedMatches=1)
{
    public static DisciplinePolicy League {get;}=new(5,1);
    public static DisciplinePolicy Knockout {get;}=new(3,1);
    // Override specific regional or international competition policies here.
    public static DisciplinePolicy Domestic(string region,int division,string group)=>division>0?League:Knockout;
    public static DisciplinePolicy International(string tournament)=>Knockout;
}

public sealed class CompetitionMatchState(DisciplinePolicy policy)
{
    private sealed class TeamState
    {
        public Dictionary<string,int> Yellow {get;}=[];
        public Dictionary<string,(int Remaining,string Reason)> Bans {get;}=[];
        public Dictionary<string,double> Fatigue {get;}=[];
    }
    private readonly Dictionary<string,TeamState> _teams=[];
    private TeamState Team(string id)
    {
        if(!_teams.TryGetValue(id,out var state))_teams[id]=state=new();
        return state;
    }
    public MatchReport Play(Fixture fixture,CourseTeam home,CourseTeam away,IReadOnlyList<Player> h,IReadOnlyList<Player> a,
        RandomSource rng,bool knockout=false,bool neutral=false,bool retainReport=true)
    {
        var hs=Team(home.TeamId);var ass=Team(away.TeamId);
        var hb=Unavailable(hs,h);var ab=Unavailable(ass,a);
        var report=MatchEngine.Play(fixture,home,away,h.Where(p=>!hs.Bans.ContainsKey(p.Id)).ToArray(),
            a.Where(p=>!ass.Bans.ContainsKey(p.Id)).ToArray(),rng,knockout,neutral,
            hs.Fatigue,ass.Fatigue,hb.Length>0?hb:null,ab.Length>0?ab:null,retainReport);
        Record(report);
        return report;
    }
    private static SuspendedPlayer[] Unavailable(TeamState state,IReadOnlyList<Player> squad)=>squad
        .Where(p=>state.Bans.ContainsKey(p.Id)).Select(p=>new SuspendedPlayer(p.Id,p.FirstName+" "+p.LastName,state.Bans[p.Id].Reason)).ToArray();

    // Also allows deterministic replay of already archived v9.1 reports.
    public void Record(MatchReport report)
    {
        if(report.DurationMinutes is not int duration||duration<=0)return;
        foreach(var side in new[]{report.Home,report.Away})
        {
            var state=Team(side.TeamId);
            foreach(var (id,ban) in state.Bans.ToArray())
                if(ban.Remaining<=1)state.Bans.Remove(id);else state.Bans[id]=(ban.Remaining-1,ban.Reason);
            foreach(var id in state.Fatigue.Keys.ToArray())
                state.Fatigue[id]=Math.Max(0,state.Fatigue[id]-28);
            foreach(var (id,mins) in MatchMinutes.Calculate(report,side))
                state.Fatigue[id]=Math.Min(60,state.Fatigue.GetValueOrDefault(id)+mins*.48);
            foreach(var e in report.Events.Where(e=>e.TeamId==side.TeamId))
            {
                if(e.Kind=="Tarjeta amarilla"&&policy.YellowLimit>0)
                {
                    int total=state.Yellow.GetValueOrDefault(e.PlayerId)+1;
                    state.Yellow[e.PlayerId]=total%policy.YellowLimit;
                    if(total>=policy.YellowLimit)Ban(e.PlayerId,1,"Acumulación de amarillas");
                }
                if(e.Kind=="Tarjeta roja"&&policy.RedMatches>0)Ban(e.PlayerId,policy.RedMatches,"Expulsión");
            }
            void Ban(string id,int games,string reason)
            {
                var prior=state.Bans.GetValueOrDefault(id);
                state.Bans[id]=(prior.Remaining+games,prior.Remaining>0?prior.Reason+" + "+reason:reason);
            }
        }
    }
}

// New reports explicitly state their duration. Old reports without that field
// are intentionally not used to reconstruct minutes.
public static class MatchMinutes
{
    public static Dictionary<string,int> Calculate(MatchReport report,SideReport side)
    {
        var result=new Dictionary<string,int>();
        if(report.DurationMinutes is not int duration||duration<=0)return result;
        var active=side.Starting.ToDictionary(p=>p.Id,_=>0);
        foreach(var e in report.Events.Where(e=>e.TeamId==side.TeamId).OrderBy(e=>e.Minute))
        {
            int minute=Math.Clamp(e.Minute,0,duration);
            if(e.Kind=="Sustitución"&&e.PlayerOutId is string outgoing&&active.Remove(outgoing,out var entered))
            {
                result[outgoing]=minute-entered;
                active.TryAdd(e.PlayerId,minute);
            }
            else if(e.Kind=="Tarjeta roja"&&active.Remove(e.PlayerId,out int start))result[e.PlayerId]=minute-start;
        }
        foreach(var (id,start) in active)result[id]=duration-start;
        return result;
    }
}
