using System.Text.Json;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Application;

// Statistics are derived from the archived report, never from today's squad.
public sealed class RecordedPlayer
{
    public string TeamId { get; init; } = "";
    public string PlayerId { get; init; } = "";
    public string Name { get; init; } = "";
    public int Appearances { get; set; }
    public int Goals { get; set; }
    public int Yellow { get; set; }
    public int Red { get; set; }
    public int Starts { get; set; }
}

public sealed class SportArchive
{
    private readonly Dictionary<(string Team,string Player),RecordedPlayer> _players = [];
    public IEnumerable<RecordedPlayer> Players => _players.Values;
    public int Matches { get; private set; }
    public int Reports { get; private set; }
    public int FullLineups { get; private set; }
    public int ScoreGoals { get; private set; }
    public int RecordedGoals { get; private set; }
    public int UnidentifiedGoals { get; private set; }
    public int OwnGoals { get; private set; }

    public void Add(int homeGoals,int awayGoals,MatchReport? report)
    {
        Matches++;
        ScoreGoals+=homeGoals+awayGoals;
        if(report is null)return;
        Reports++;
        if(report.Home.Starting.Count==11 && report.Away.Starting.Count==11)FullLineups++;
        foreach(var side in new[]{report.Home,report.Away})
        {
            var appeared=new HashSet<string>(StringComparer.Ordinal);
            var knownNames=side.Starting.Concat(side.Bench??[]).Where(p=>!string.IsNullOrWhiteSpace(p.Id)).DistinctBy(p=>p.Id).ToDictionary(p=>p.Id,p=>p.Name);
            foreach(var p in side.Starting.Where(p=>!string.IsNullOrWhiteSpace(p.Id)).DistinctBy(p=>p.Id))
            {
                var row=Get(side.TeamId,p.Id,p.Name);
                row.Starts++;
                if(appeared.Add(p.Id))row.Appearances++;
            }
            foreach(var e in report.Events.Where(e=>e.TeamId==side.TeamId))
            {
                bool goal=e.Kind=="Gol"; // a historical "Penalti" event need not mean a scored goal
                if(e.Kind=="Autogol"){OwnGoals++;RecordedGoals++;continue;}
                if(goal)RecordedGoals++;
                if(string.IsNullOrWhiteSpace(e.PlayerId))
                {
                    if(goal)UnidentifiedGoals++;
                    continue;
                }
                if(e.Kind is not ("Gol" or "Tarjeta amarilla" or "Tarjeta roja" or "Sustitución"))continue;
                var row=Get(side.TeamId,e.PlayerId,knownNames.GetValueOrDefault(e.PlayerId,e.PlayerName));
                if(appeared.Add(e.PlayerId))row.Appearances++;
                if(goal)row.Goals++;
                if(e.Kind=="Tarjeta amarilla")row.Yellow++;
                if(e.Kind=="Tarjeta roja")row.Red++;
            }
        }
    }

    private RecordedPlayer Get(string team,string id,string name)
    {
        if(!_players.TryGetValue((team,id),out var row))
            _players[(team,id)]=row=new(){TeamId=team,PlayerId=id,Name=name};
        return row;
    }

    public static MatchReport? Read(string? json)
    {
        if(string.IsNullOrWhiteSpace(json))return null;
        try
        {
            var report=JsonSerializer.Deserialize<MatchReport>(json);
            return report is not null&&report.Home is not null&&report.Away is not null&&report.Events is not null&&
                report.Home.Starting is not null&&report.Away.Starting is not null?report:null;
        }
        catch(JsonException){return null;}
    }

    public static string? FinalWinner(Fixture f)
    {
        if(!f.Played)return null;
        if(f.HomeGoals>f.AwayGoals)return f.HomeId;
        if(f.AwayGoals>f.HomeGoals)return f.AwayId;
        if(f.HomePenalties is null||f.AwayPenalties is null)return null;
        return f.HomePenalties>f.AwayPenalties?f.HomeId:f.AwayPenalties>f.HomePenalties?f.AwayId:null;
    }
}
