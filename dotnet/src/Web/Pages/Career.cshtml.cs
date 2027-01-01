using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;

public sealed record CareerSeason(Guid CourseId,int Year,string Region,string TeamId,string Team,int Division,int Age,double Overall,int Appearances,int Starts,int Goals,int Yellow,int Red,int Reports,int Matches,int DetailedAppearances,int Minutes,int Assists,int CleanSheets,double? GoalsPer90);
public sealed record CareerTrophy(Guid CourseId,int Year,string Team,string Competition,int? Sequence);
public sealed record CareerMovement(int Year,string Kind,string? From,string? To,long Fee);
public sealed record CareerInternational(Guid EditionId,int Year,string Tournament,string Team,string Region,int Appearances,int Goals,int Minutes,int Reports,int Matches,bool Champion);
public sealed record CareerRegistration(Guid CourseId,int Year,string Region,string TeamId,string Team,int Division,Guid? PreviousCourseId,double Overall);
public sealed class CareerModel(FootballDb db):PageModel
{
    public Player? Player {get;private set;}
    public Guid CourseId {get;private set;}
    public string Color {get;private set;}="#174a7c";
    public string View {get;private set;}="career";
    public Gender Gender {get;private set;}
    public int Year {get;private set;}
    public string Region {get;private set;}="";
    public List<CareerSeason> Seasons {get;}=[];
    public List<CareerRegistration> Registrations {get;}=[];
    public List<CareerTrophy> Trophies {get;}=[];
    public List<CareerMovement> Movements {get;}=[];
    public List<CareerInternational> International {get;}=[];
    public int MarketSnapshots {get;private set;}
    public int AvailableMarketSnapshots {get;private set;}
    public Dictionary<string,string> ClubNames {get;}=[];
    public string ClubName(string? id)=>id is null?"—":ClubNames.GetValueOrDefault(id,id);
    public async Task<IActionResult> OnGetAsync(Guid course,string player,string? view,CancellationToken ct)
    {
        CourseId=course;View=view is "market" or "international"?view:"career";
        var origin=await db.Courses.AsNoTracking().Where(c=>c.Id==course).Select(c=>new{c.Region,c.Gender,c.Year}).SingleOrDefaultAsync(ct);
        if(origin is null)return NotFound();
        Region=origin.Region;Gender=origin.Gender;Year=origin.Year;
        Color=Catalog.Federations.FirstOrDefault(f=>f.Code==origin.Region)?.Color??"#174a7c";
        Player=await db.Players.AsNoTracking().SingleOrDefaultAsync(p=>p.CourseId==course&&p.Id==player,ct);
        if(Player is not {} anchor)return Page();
        // Guard against collisions of synthetic IDs in independent regional circuits.
        var appearances=await (from p in db.Players.AsNoTracking()
            join c in db.Courses.AsNoTracking() on p.CourseId equals c.Id
            join team in db.Teams.AsNoTracking() on new{p.CourseId,p.TeamId} equals new{team.CourseId,team.TeamId}
            where p.Id==anchor.Id&&p.FirstName==anchor.FirstName&&p.LastName==anchor.LastName&&p.BirthYear==anchor.BirthYear&&c.Gender==origin.Gender
            orderby c.Year descending,c.Region
            select new{c.Id,c.Year,c.Region,c.Status,c.PreviousCourseId,p.Overall,team.TeamId,team.Name,team.Division}).ToListAsync(ct);
        foreach(var a in appearances)
        {
            Registrations.Add(new(a.Id,a.Year,a.Region,a.TeamId,a.Name,a.Division,a.PreviousCourseId,a.Overall));
            ClubNames.TryAdd(a.TeamId,a.Name);
        }
        var ids=appearances.Select(a=>a.Id).ToArray();
        string name=(anchor.FirstName+" "+anchor.LastName).Trim();
        if(View=="market")
        {
            // Include the linked successor to capture retirement or release even if no longer registered.
            var snapshots=await db.Courses.AsNoTracking().Where(c=>c.Gender==origin.Gender&&
                (ids.Contains(c.Id)||c.PreviousCourseId.HasValue&&ids.Contains(c.PreviousCourseId.Value)))
                .OrderByDescending(c=>c.Year).Select(c=>new{c.Id,c.Year}).ToListAsync(ct);
            AvailableMarketSnapshots=snapshots.Count;
            var unique=new HashSet<CareerMovement>();
            foreach(var item in snapshots.Take(40))
            {
                var json=await db.Courses.AsNoTracking().Where(c=>c.Id==item.Id).Select(c=>c.ManagementJson).SingleAsync(ct);
                if(json is null)continue;
                MarketSnapshots++;
                var state=ManagementEngine.Read(new Course{ManagementJson=json});
                foreach(var m in state.Movements.Where(m=>m.PlayerId==anchor.Id&&m.Name.Trim()==name))
                    unique.Add(new(item.Year,m.Kind,m.From,m.To,m.Fee));
            }
            Movements.AddRange(unique.OrderByDescending(m=>m.Year).ThenBy(m=>m.Kind).ThenBy(m=>m.From).ThenBy(m=>m.To));
            var external=Movements.SelectMany(m=>new[]{m.From,m.To}).OfType<string>().Where(x=>!ClubNames.ContainsKey(x)).Distinct().ToArray();
            if(external.Length>0)
            {
                var clubs=await (from t in db.Teams.AsNoTracking() join c in db.Courses.AsNoTracking() on t.CourseId equals c.Id
                    where external.Contains(t.TeamId)&&c.Gender==origin.Gender
                    orderby c.Year descending select new{t.TeamId,t.Name}).ToListAsync(ct);
                foreach(var t in clubs)ClubNames.TryAdd(t.TeamId,t.Name);
            }
            return Page();
        }
        if(View=="international")
        {
            // International eligibility uses the previous domestic season. The
            // report must also match an entrant whose registered squad identifies the player.
            var years=appearances.Select(a=>a.Year+1).Distinct().ToArray();
            await foreach(var edition in db.FifpEditions.AsNoTracking().Where(e=>e.Gender==origin.Gender&&years.Contains(e.Year))
                .OrderByDescending(e=>e.Year).AsAsyncEnumerable().WithCancellation(ct))
            {
                var value=FifpService.Decode(edition);
                foreach(var t in value.Tournaments.Values)
                foreach(var entrant in t.Entrants.Where(t=>t.Squad.Any(p=>p.Id==anchor.Id&&p.BirthYear==anchor.BirthYear&&(p.FirstName+" "+p.LastName).Trim()==name)))
                {
                    var stats=new SportArchive();
                    foreach(var m in t.Matches.Where(m=>m.HomeId==entrant.Id||m.AwayId==entrant.Id))
                        stats.Add(m.HomeGoals,m.AwayGoals,m.Report);
                    var r=stats.Players.FirstOrDefault(p=>p.TeamId==entrant.Id&&p.PlayerId==anchor.Id);
                    International.Add(new(edition.Id,edition.Year,t.Key,entrant.Name,entrant.Region,r?.Appearances??0,r?.Goals??0,r?.Minutes??0,stats.Reports,stats.Matches,t.Champion==entrant.Id));
                }
            }
            return Page();
        }
        foreach(var a in appearances)
        {
            var stats=new SportArchive();
            var matches=db.Fixtures.AsNoTracking().Where(f=>f.CourseId==a.Id&&(f.HomeId==a.TeamId||f.AwayId==a.TeamId)&&f.HomeGoals!=null&&f.AwayGoals!=null);
            await foreach(var m in matches.Select(f=>new{f.HomeGoals,f.AwayGoals,f.ReportJson}).AsAsyncEnumerable().WithCancellation(ct))
                stats.Add(m.HomeGoals!.Value,m.AwayGoals!.Value,SportArchive.Read(m.ReportJson));
            var r=stats.Players.FirstOrDefault(p=>p.TeamId==a.TeamId&&p.PlayerId==anchor.Id);
            Seasons.Add(new(a.Id,a.Year,a.Region,a.TeamId,a.Name,a.Division,a.Year-anchor.BirthYear,a.Overall,
                r?.Appearances??0,r?.Starts??0,r?.Goals??0,r?.Yellow??0,r?.Red??0,stats.Reports,stats.Matches,r?.DetailedAppearances??0,r?.Minutes??0,r?.Assists??0,r?.CleanSheets??0,r?.GoalsPer90));
            if(a.Status!=CourseStatus.Completed)continue;
            var standing=await db.Standings.AsNoTracking().Where(s=>s.CourseId==a.Id&&s.TeamId==a.TeamId&&s.Rank==1&&s.Played>0)
                .Select(s=>new{s.Division,s.Group}).SingleOrDefaultAsync(ct);
            if(standing is not null)Trophies.Add(new(a.Id,a.Year,a.Name,$"D{standing.Division} · Primer puesto de {standing.Group}",null));
            var finals=await db.Fixtures.AsNoTracking().Where(f=>f.CourseId==a.Id&&f.Division==0&&f.Stage=="Final"&&f.HomeGoals!=null&&f.AwayGoals!=null)
                .Select(f=>new Fixture{Sequence=f.Sequence,Group=f.Group,HomeId=f.HomeId,AwayId=f.AwayId,HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties}).ToListAsync(ct);
            foreach(var g in finals.GroupBy(f=>f.Group).Where(g=>g.Count()==1))
            {
                var f=g.Single();if(SportArchive.FinalWinner(f)==a.TeamId)Trophies.Add(new(a.Id,a.Year,a.Name,f.Group,f.Sequence));
            }
        }
        return Page();
    }
}
