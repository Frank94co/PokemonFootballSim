using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;

public sealed record CareerSeason(Guid CourseId,int Year,string Region,string TeamId,string Team,int Division,int Age,double Overall,int Appearances,int Starts,int Goals,int Yellow,int Red,int Reports,int Matches,int DetailedAppearances,int Minutes,int Assists,int CleanSheets,double? GoalsPer90);
public sealed class CareerModel(FootballDb db):PageModel
{
    public Player? Player {get;private set;}
    public Guid CourseId {get;private set;}
    public string Color {get;private set;}="#174a7c";
    public List<CareerSeason> Seasons {get;}=[];
    public async Task<IActionResult> OnGetAsync(Guid course,string player,CancellationToken ct)
    {
        CourseId=course;
        var origin=await db.Courses.AsNoTracking().Where(c=>c.Id==course).Select(c=>new{c.Region,c.Gender}).SingleOrDefaultAsync(ct);
        if(origin is null)return NotFound();
        Color=Catalog.Federations.FirstOrDefault(f=>f.Code==origin.Region)?.Color??"#174a7c";
        Player=await db.Players.AsNoTracking().SingleOrDefaultAsync(p=>p.CourseId==course&&p.Id==player,ct);
        if(Player is not {} anchor)return Page();
        // A freshly initialised independent circuit may reuse a synthetic ID.
        // Require the same recorded identity in addition to ID and branch.
        var appearances=await (from p in db.Players.AsNoTracking()
            join c in db.Courses.AsNoTracking() on p.CourseId equals c.Id
            join team in db.Teams.AsNoTracking() on new{p.CourseId,p.TeamId} equals new{team.CourseId,team.TeamId}
            where p.Id==anchor.Id&&p.FirstName==anchor.FirstName&&p.LastName==anchor.LastName&&p.BirthYear==anchor.BirthYear&&c.Gender==origin.Gender
            orderby c.Year descending,c.Region
            select new{c.Id,c.Year,c.Region,Player=p,Team=team}).ToListAsync(ct);
        foreach(var a in appearances)
        {
            var stats=new SportArchive();
            var matches=db.Fixtures.AsNoTracking().Where(f=>f.CourseId==a.Id&&(f.HomeId==a.Team.TeamId||f.AwayId==a.Team.TeamId)&&f.HomeGoals!=null&&f.AwayGoals!=null);
            await foreach(var m in matches.Select(f=>new{f.HomeGoals,f.AwayGoals,f.ReportJson}).AsAsyncEnumerable().WithCancellation(ct))
                stats.Add(m.HomeGoals!.Value,m.AwayGoals!.Value,SportArchive.Read(m.ReportJson));
            var r=stats.Players.FirstOrDefault(p=>p.TeamId==a.Team.TeamId&&p.PlayerId==anchor.Id);
            Seasons.Add(new(a.Id,a.Year,a.Region,a.Team.TeamId,a.Team.Name,a.Team.Division,
                a.Year-a.Player.BirthYear,a.Player.Overall,r?.Appearances??0,r?.Starts??0,r?.Goals??0,r?.Yellow??0,r?.Red??0,stats.Reports,stats.Matches,r?.DetailedAppearances??0,r?.Minutes??0,r?.Assists??0,r?.CleanSheets??0,r?.GoalsPer90));
        }
        return Page();
    }
}
