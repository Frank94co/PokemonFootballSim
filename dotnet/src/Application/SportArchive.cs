using System.Text.Json;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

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
    public Position? Role {get;set;}
    public int Minutes {get;set;}
    public int DetailedAppearances {get;set;}
    public int DetailedGoals {get;set;}
    public int Assists {get;set;}
    public int CleanSheets {get;set;}
    public int DetailedYellow {get;set;}
    public int DetailedRed {get;set;}
    public double? GoalsPer90=>Minutes>0?90d*DetailedGoals/Minutes:null;
    public double Performance=>Minutes>0?90d*(3*DetailedGoals+2*Assists+2*CleanSheets-.25*DetailedYellow-DetailedRed)/Minutes:0;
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
    public int DetailedReports {get;private set;}

    public void Add(int homeGoals,int awayGoals,MatchReport? report)
    {
        Matches++;
        ScoreGoals+=homeGoals+awayGoals;
        if(report is null)return;
        Reports++;
        bool detailed=report.DurationMinutes is >0;
        if(detailed)DetailedReports++;
        if(report.Home.Starting.Count==11 && report.Away.Starting.Count==11)FullLineups++;
        foreach(var side in new[]{report.Home,report.Away})
        {
            var appeared=new HashSet<string>(StringComparer.Ordinal);
            var known=side.Starting.Concat(side.Bench??[]).Where(p=>!string.IsNullOrWhiteSpace(p.Id)).DistinctBy(p=>p.Id).ToDictionary(p=>p.Id);
            var knownNames=known.ToDictionary(x=>x.Key,x=>x.Value.Name);
            foreach(var p in side.Starting.Where(p=>!string.IsNullOrWhiteSpace(p.Id)).DistinctBy(p=>p.Id))
            {
                var row=Get(side.TeamId,p.Id,p.Name);
                row.Role=p.Position;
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
                if(goal)
                {
                    row.Goals++;
                    if(detailed)
                    {
                        row.DetailedGoals++;
                        if(e.AssistId is string assistant&&assistant!=e.PlayerId&&knownNames.TryGetValue(assistant,out var assistantName))
                            Get(side.TeamId,assistant,assistantName).Assists++;
                    }
                }
                if(e.Kind=="Tarjeta amarilla"){row.Yellow++;if(detailed)row.DetailedYellow++;}
                if(e.Kind=="Tarjeta roja"){row.Red++;if(detailed)row.DetailedRed++;}
            }
            if(detailed)
            {
                var minutes=MatchMinutes.Calculate(report,side);
                foreach(var (id,mins) in minutes)
                {
                    if(!knownNames.TryGetValue(id,out var name))continue;
                    var row=Get(side.TeamId,id,name);
                    row.Role=known[id].Position;
                    row.Minutes+=mins;row.DetailedAppearances++;
                    int conceded=side.TeamId==report.Home.TeamId?awayGoals:homeGoals;
                    if(conceded==0&&mins==report.DurationMinutes&&side.Starting.Any(p=>p.Id==id&&p.Position==Position.GK))
                        row.CleanSheets++;
                }
            }
        }
    }

    public IReadOnlyList<(string Title,RecordedPlayer Player,string Value)> Awards()
    {
        if(Matches==0||DetailedReports!=Matches)return [];
        var pool=Players.ToArray();
        var result=new List<(string,RecordedPlayer,string)>();
        void Add(string title,IEnumerable<RecordedPlayer> candidates,Func<RecordedPlayer,string> value)
        {
            var p=candidates.FirstOrDefault();if(p is not null)result.Add((title,p,value(p)));
        }
        IOrderedEnumerable<RecordedPlayer> Rank(Func<RecordedPlayer,int> key)=>pool.OrderByDescending(key)
            .ThenBy(p=>p.Minutes).ThenBy(p=>p.PlayerId,StringComparer.Ordinal).ThenBy(p=>p.TeamId,StringComparer.Ordinal);
        Add("Bota de Oro · Máximo goleador",Rank(p=>p.Goals).Where(p=>p.Goals>0),p=>$"{p.Goals} goles");
        Add("Máximo asistente",Rank(p=>p.Assists).Where(p=>p.Assists>0),p=>$"{p.Assists} asistencias");
        Add("Mejor guardameta por porterías a cero",Rank(p=>p.CleanSheets).Where(p=>p.CleanSheets>0),p=>$"{p.CleanSheets} porterías a cero");
        int minimum=Math.Min(450,pool.Select(p=>p.Minutes).DefaultIfEmpty().Max()/2);
        Add("Jugador destacado (índice ofensivo/porterías a cero)",pool.Where(p=>p.Minutes>0&&p.Minutes>=minimum&&p.Performance>0)
            .OrderByDescending(p=>p.Performance).ThenByDescending(p=>p.Minutes).ThenBy(p=>p.PlayerId,StringComparer.Ordinal).ThenBy(p=>p.TeamId,StringComparer.Ordinal),
            p=>$"{p.Performance:0.00} puntos/90");
        return result;
    }


    // This is a reproducible statistical selection, not a tactical rating.
    // No XI is issued when a report/lineup or positional coverage is missing.
    public IReadOnlyList<RecordedPlayer> BestXI()
    {
        if(Matches==0||DetailedReports!=Matches||FullLineups!=Matches)return [];
        int minimum=Math.Min(450,Math.Max(1,Players.Select(p=>p.Minutes).DefaultIfEmpty().Max()/2));
        var eligible=Players.Where(p=>p.Role.HasValue&&p.Minutes>=minimum).ToArray();
        var eleven=new List<RecordedPlayer>();
        foreach(var (role,count) in new[]{(Position.GK,1),(Position.DEF,4),(Position.MID,3),(Position.FWD,3)})
        {
            var candidates=eligible.Where(p=>p.Role==role)
                .OrderByDescending(p=>role==Position.GK?p.CleanSheets:p.Performance)
                .ThenByDescending(p=>p.Minutes).ThenByDescending(p=>p.Goals)
                .ThenBy(p=>p.PlayerId,StringComparer.Ordinal).ThenBy(p=>p.TeamId,StringComparer.Ordinal).Take(count).ToArray();
            if(candidates.Length!=count)return [];
            eleven.AddRange(candidates);
        }
        return eleven;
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
