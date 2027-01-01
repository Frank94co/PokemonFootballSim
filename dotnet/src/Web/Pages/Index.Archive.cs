using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;

public sealed record ArchiveStanding(Guid CourseId,int Year,string TeamId,string Name,int Division,string Group,int Rank,int Played,int Won,int Drawn,int Lost,int GoalsFor,int GoalsAgainst,int Points);
public sealed record ArchiveClub(string Id,string Name,Guid CourseId,int Seasons,int Played,int Won,int Drawn,int Lost,int GF,int GA,int Points);
public sealed record ArchiveResult(Guid CourseId,int Year,int Sequence,int Day,string Group,string HomeId,string AwayId,int Home,int Away);
public sealed record ArchiveTitle(int Year,string Competition,string Winner,string WinnerId,string Region,Guid Link,string? Tournament=null,int? Sequence=null);
public sealed record ArchivePlayer(string Id,string Name,int Appearances,int Goals,int Assists,int Minutes);
public sealed record ArchiveNational(string Region,int Played,int Won,int Drawn,int Lost,int GF,int GA,int Titles);
public sealed record ArchiveCoefficient(int Year,string Region,double? Value,double? Contribution);
public sealed class HistoricalArchive
{
    public string Scope {get;set;}="domestic";
    public string Region {get;set;}="JHT";
    public Gender Gender {get;set;}
    public int Division {get;set;}=1;
    public int From {get;set;}
    public int To {get;set;}
    public int[] Years {get;set;}=[];
    public int[] Divisions {get;set;}=[];
    public string Kind {get;set;}="clubs";
    public string? Error {get;set;}
    public int Courses {get;set;}
    public int Matches {get;set;}
    public int Reports {get;set;}
    public int DetailedReports {get;set;}
    public int PlayerMatches {get;set;}
    public int MaxUnbeaten {get;set;}
    public int MaxWins {get;set;}
    public string Club {get;set;}="";
    public string Rival {get;set;}="";
    public string Sort {get;set;}="points";
    public List<ArchiveClub> Clubs {get;set;}=[];
    public List<ArchiveStanding> SeasonRecords {get;set;}=[];
    public List<ArchiveResult> Results {get;set;}=[];
    public List<ArchiveResult> HeadToHead {get;set;}=[];
    public List<ArchiveTitle> Titles {get;set;}=[];
    public List<ArchivePlayer> Players {get;set;}=[];
    public List<ArchiveNational> Nations {get;set;}=[];
    public List<ArchiveCoefficient> Coefficients {get;set;}=[];
    public Dictionary<(Guid,string),string> Names {get;set;}=[];
    public string Name(Guid id,string team)=>Names.GetValueOrDefault((id,team),team);
    public string Color=>Scope=="domestic"?(Catalog.Federations.FirstOrDefault(f=>f.Code==Region)?.Color??"#174a83"):"#174a83";
    public int Page {get;set;}=1;
    public int PageCount=>Math.Max(1,(Clubs.Count+49)/50);
    public IEnumerable<ArchiveClub> ClubPage=>Clubs.Skip((Page-1)*50).Take(50);
    public IEnumerable<(string Competition,string Winner,string Region,int Titles)> TrophyTable=>Titles.GroupBy(t=>new{t.Competition,t.WinnerId,t.Region})
        .Select(g=>(g.Key.Competition,Winner:g.OrderByDescending(x=>x.Year).First().Winner,g.Key.Region,g.Count())).OrderBy(t=>t.Competition).ThenByDescending(t=>t.Item4).ThenBy(t=>t.Winner);
}

// The archive's international DTOs deliberately omit reports, squads and detailed tables.
// System.Text.Json skips those values instead of building match-report object graphs.
public sealed class ArchiveEditionProjection
{
    public Dictionary<string,ArchiveTournamentProjection> Tournaments {get;set;}=[];
    public Dictionary<string,double> Coefficients {get;set;}=[];
    public Dictionary<string,double> Contribution {get;set;}=[];
}
public sealed class ArchiveTournamentProjection
{
    public string Key {get;set;}="";
    public ArchiveEntrant[] Entrants {get;set;}=[];
    public string Champion {get;set;}="";
    public List<ArchiveInternationalResult> Matches {get;set;}=[];
}
public sealed record ArchiveEntrant(string Id,string Name,string Region);
public sealed record ArchiveInternationalResult(string HomeId,string AwayId,int HomeGoals,int AwayGoals);

public sealed partial class IndexModel
{
    public HistoricalArchive? Archive {get;private set;}

    public async Task<IActionResult> OnGetArchiveAsync(string? scope,string? federation,Gender gender=Gender.M,int division=1,
        int? from=null,int? to=null,string? kind=null,string? club=null,string? rival=null,string? sort=null,int p=1,CancellationToken ct=default)
    {
        var a=Archive=new HistoricalArchive{Scope=scope??"domestic",Region=federation??"JHT",Gender=gender,Division=division,
            Kind=kind??"clubs",Club=club??"",Rival=rival??"",Sort=sort??"points"};
        if(!ModelState.IsValid||!Enum.IsDefined(gender)||a.Scope is not ("domestic" or "international")||
            !Catalog.Federations.Any(f=>f.Code==a.Region)||division is <1 or >12||a.Kind is not ("clubs" or "worldcup" or "nations")||
            a.Sort is not ("points" or "wins" or "goals" or "ppg")||a.Club.Length>100||a.Rival.Length>100)
        {a.Error="Los filtros del archivo no son válidos.";return Page();}
        var domestic=ArchiveDb.Courses.AsNoTracking().Where(c=>c.Region==a.Region&&c.Gender==gender&&c.Status==CourseStatus.Completed);
        var international=ArchiveDb.FifpEditions.AsNoTracking().Where(e=>e.Gender==gender&&e.Kind==a.Kind);
        a.Years=a.Scope=="domestic"?await domestic.Select(c=>c.Year).OrderBy(y=>y).ToArrayAsync(ct):
            await international.Select(c=>c.Year).OrderBy(y=>y).ToArrayAsync(ct);
        int latest=a.Years.LastOrDefault();
        a.To=to??latest;
        a.From=from??Math.Max(a.Years.FirstOrDefault(),a.To-11);
        if(a.Years.Length==0)return Page();
        if(a.From>a.To||a.From<1900||a.To>9999||a.To-a.From>11)
        {a.Error="Selecciona un periodo de hasta 12 años naturales.";return Page();}
        if(a.Scope=="international")
        {
            await LoadInternationalArchive(a,international.Where(e=>e.Year>=a.From&&e.Year<=a.To),ct);
            return Page();
        }
        var courses=await domestic.Where(c=>c.Year>=a.From&&c.Year<=a.To).Select(c=>new{c.Id,c.Year}).ToListAsync(ct);
        a.Courses=courses.Count;
        var ids=courses.Select(c=>c.Id).ToArray();
        var years=courses.ToDictionary(c=>c.Id,c=>c.Year);
        var standings=ArchiveDb.Standings.AsNoTracking().Where(s=>ids.Contains(s.CourseId)&&s.Played>0);
        a.Divisions=await standings.Select(s=>s.Division).Distinct().OrderBy(x=>x).ToArrayAsync(ct);
        var teams=await ArchiveDb.Teams.AsNoTracking().Where(t=>ids.Contains(t.CourseId)).Select(t=>new{t.CourseId,t.TeamId,t.Name}).ToListAsync(ct);
        a.Names=teams.ToDictionary(t=>(t.CourseId,t.TeamId),t=>t.Name);
        var rows=(await standings.Where(s=>s.Division==division).Select(s=>new{s.CourseId,s.TeamId,s.Division,s.Group,s.Rank,s.Played,s.Won,s.Drawn,s.Lost,s.GoalsFor,s.GoalsAgainst,s.Points}).ToListAsync(ct))
            .Select(s=>new ArchiveStanding(s.CourseId,years[s.CourseId],s.TeamId,a.Name(s.CourseId,s.TeamId),s.Division,s.Group,s.Rank,s.Played,s.Won,s.Drawn,s.Lost,s.GoalsFor,s.GoalsAgainst,s.Points)).ToArray();
        var clubs=rows.GroupBy(s=>s.TeamId).Select(g=>{
            var latestRow=g.OrderByDescending(s=>s.Year).First();
            return new ArchiveClub(g.Key,latestRow.Name,latestRow.CourseId,g.Count(),g.Sum(s=>s.Played),g.Sum(s=>s.Won),g.Sum(s=>s.Drawn),g.Sum(s=>s.Lost),g.Sum(s=>s.GoalsFor),g.Sum(s=>s.GoalsAgainst),g.Sum(s=>s.Points));});
        a.Clubs=clubs.OrderByDescending(x=>a.Sort switch{"wins"=>x.Won,"goals"=>x.GF,"ppg"=>(double)x.Points/x.Played,_=>x.Points})
            .ThenByDescending(x=>x.Points).ThenByDescending(x=>x.GF-x.GA).ThenBy(x=>x.Name,StringComparer.Ordinal).ThenBy(x=>x.Id,StringComparer.Ordinal).ToList();
        a.Page=Math.Clamp(p,1,a.PageCount);
        // Each category/group is compared separately for titles; seasonal records retain the actual match count.
        a.SeasonRecords=rows.OrderByDescending(s=>s.Points).ThenByDescending(s=>s.GoalsFor-s.GoalsAgainst).ThenBy(s=>s.Year).ThenBy(s=>s.TeamId).Take(10).ToList();
        var league=ArchiveDb.Fixtures.AsNoTracking().Where(f=>ids.Contains(f.CourseId)&&f.Division==division&&f.HomeGoals!=null&&f.AwayGoals!=null);
        a.Matches=await league.CountAsync(ct);
        var biggest=await league.OrderByDescending(f=>Math.Abs(f.HomeGoals!.Value-f.AwayGoals!.Value))
            .ThenByDescending(f=>f.HomeGoals!.Value+f.AwayGoals!.Value).ThenBy(f=>f.CourseId).ThenBy(f=>f.Sequence).Take(10)
            .Select(f=>new{f.CourseId,f.Sequence,f.Matchday,f.Group,f.HomeId,f.AwayId,f.HomeGoals,f.AwayGoals}).ToListAsync(ct);
        a.Results=biggest.Select(f=>new ArchiveResult(f.CourseId,years[f.CourseId],f.Sequence,f.Matchday,f.Group,f.HomeId,f.AwayId,f.HomeGoals!.Value,f.AwayGoals!.Value)).ToList();
        foreach(var g in rows.GroupBy(s=>(s.CourseId,s.Group)))
        {
            var first=g.Where(s=>s.Rank==1).ToArray();
            if(first.Length!=1)continue;
            var winner=first[0];
            a.Titles.Add(new(winner.Year,$"D{division} · Primer puesto de {winner.Group}",winner.Name,winner.TeamId,a.Region,winner.CourseId));
        }
        var finals=await ArchiveDb.Fixtures.AsNoTracking().Where(f=>ids.Contains(f.CourseId)&&f.Division==0&&f.Stage=="Final"&&f.HomeGoals!=null&&f.AwayGoals!=null)
            .Select(f=>new Fixture{CourseId=f.CourseId,Sequence=f.Sequence,Group=f.Group,HomeId=f.HomeId,AwayId=f.AwayId,HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties}).ToListAsync(ct);
        foreach(var g in finals.GroupBy(f=>(f.CourseId,f.Group)).Where(g=>g.Count()==1))
        {
            var f=g.Single();var winner=SportArchive.FinalWinner(f);
            if(winner is not null)a.Titles.Add(new(years[f.CourseId],f.Group,a.Name(f.CourseId,winner),winner,a.Region,f.CourseId,Sequence:f.Sequence));
        }
        if(a.Club.Length==0)return Page();
        if(!a.Clubs.Any(c=>c.Id==a.Club)||a.Rival.Length>0&&(!a.Clubs.Any(c=>c.Id==a.Rival)||a.Rival==a.Club))
        {a.Error="Selecciona clubes de la clasificación y un rival distinto.";return Page();}
        var clubMatches=league.Where(f=>f.HomeId==a.Club||f.AwayId==a.Club);
        var matches=await clubMatches.Select(f=>new{f.CourseId,f.Sequence,f.Matchday,f.Group,f.HomeId,f.AwayId,f.HomeGoals,f.AwayGoals}).ToListAsync(ct);
        foreach(var season in matches.GroupBy(f=>f.CourseId))
        {
            int wins=0,unbeaten=0;
            foreach(var f in season.OrderBy(f=>f.Matchday).ThenBy(f=>f.Sequence))
            {
                int gf=(f.HomeId==a.Club?f.HomeGoals:f.AwayGoals)!.Value,ga=(f.HomeId==a.Club?f.AwayGoals:f.HomeGoals)!.Value;
                wins=gf>ga?wins+1:0;unbeaten=gf>=ga?unbeaten+1:0;
                a.MaxWins=Math.Max(a.MaxWins,wins);a.MaxUnbeaten=Math.Max(a.MaxUnbeaten,unbeaten);
            }
        }
        a.HeadToHead=matches.Where(f=>a.Rival.Length>0&&(f.HomeId==a.Rival||f.AwayId==a.Rival)).OrderByDescending(f=>years[f.CourseId]).ThenByDescending(f=>f.Matchday)
            .Select(f=>new ArchiveResult(f.CourseId,years[f.CourseId],f.Sequence,f.Matchday,f.Group,f.HomeId,f.AwayId,f.HomeGoals!.Value,f.AwayGoals!.Value)).ToList();
        a.PlayerMatches=matches.Count;
        // Bound public report decoding to a single club, category and period. No cross-region scans.
        if(matches.Count>700){a.Error="Acorta el periodo para consultar futbolistas (máximo 700 partidos de liga del club).";return Page();}
        var playerRows=new List<RecordedPlayer>();
        foreach(var id in matches.Select(f=>f.CourseId).Distinct())
        {
            var stats=new SportArchive();
            await foreach(var f in clubMatches.Where(f=>f.CourseId==id).Select(f=>new{f.HomeGoals,f.AwayGoals,f.ReportJson}).AsAsyncEnumerable().WithCancellation(ct))
                stats.Add(f.HomeGoals!.Value,f.AwayGoals!.Value,SportArchive.Read(f.ReportJson));
            a.Reports+=stats.Reports;a.DetailedReports+=stats.DetailedReports;
            playerRows.AddRange(stats.Players.Where(r=>r.TeamId==a.Club));
        }
        a.Players=playerRows.GroupBy(r=>new{r.PlayerId,r.Name})
            .Select(g=>new ArchivePlayer(g.Key.PlayerId,g.Key.Name,g.Sum(r=>r.Appearances),g.Sum(r=>r.Goals),g.Sum(r=>r.Assists),g.Sum(r=>r.Minutes)))
            .OrderByDescending(r=>r.Goals).ThenByDescending(r=>r.Appearances).ThenBy(r=>r.Name).Take(50).ToList();
        return Page();
    }

    private static async Task LoadInternationalArchive(HistoricalArchive a,IQueryable<FifpEdition> editions,CancellationToken ct)
    {
        var nations=new Dictionary<string,int[]>();
        int[] Count(string region){if(!nations.TryGetValue(region,out var count))nations[region]=count=new int[7];return count;}
        await foreach(var edition in editions.OrderBy(e=>e.Year).AsAsyncEnumerable().WithCancellation(ct))
        {
            a.Courses++;
            var value=JsonSerializer.Deserialize<ArchiveEditionProjection>(edition.Payload);
            if(value is null)continue;
            foreach(var (region,coefficient) in value.Coefficients)
                a.Coefficients.Add(new(edition.Year,region,coefficient,value.Contribution.TryGetValue(region,out var contribution)?contribution:null));
            foreach(var (region,contribution) in value.Contribution.Where(x=>!value.Coefficients.ContainsKey(x.Key)))
                a.Coefficients.Add(new(edition.Year,region,null,contribution));
            foreach(var (key,t) in value.Tournaments)
            {
                var entrants=t.Entrants.ToDictionary(e=>e.Id);
                if(entrants.TryGetValue(t.Champion,out var champion)){
                    a.Titles.Add(new(edition.Year,InternationalEngine.Label(key),champion.Name,champion.Id,champion.Region,edition.Id,key));
                    if(a.Kind!="clubs")Count(champion.Region)[6]++;
                }
                foreach(var m in t.Matches)
                {
                    a.Matches++;
                    if(a.Kind=="clubs"||!entrants.TryGetValue(m.HomeId,out var home)||!entrants.TryGetValue(m.AwayId,out var away))continue;
                    void Add(string region,int gf,int ga){var c=Count(region);c[0]++;c[gf>ga?1:gf==ga?2:3]++;c[4]+=gf;c[5]+=ga;}
                    Add(home.Region,m.HomeGoals,m.AwayGoals);Add(away.Region,m.AwayGoals,m.HomeGoals);
                }
            }
        }
        a.Nations=nations.Select(x=>new ArchiveNational(x.Key,x.Value[0],x.Value[1],x.Value[2],x.Value[3],x.Value[4],x.Value[5],x.Value[6]))
            .OrderByDescending(x=>x.Titles).ThenByDescending(x=>x.Won).ThenBy(x=>x.Region).ToList();
    }
}
