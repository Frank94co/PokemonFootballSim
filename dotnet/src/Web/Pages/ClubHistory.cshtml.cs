using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;
public sealed record ClubSeason(Guid CourseId,int Year,int Division,string Group,int Rank,int Played,int Won,int Drawn,int Lost,int Points,string Movement);
public sealed record ClubInternational(Guid EditionId,int Year,string Tournament,string Result,int Played,int GoalsFor,int GoalsAgainst);

public sealed class ClubHistoryModel(FootballDb db):PageModel
{
    public Guid CourseId {get;private set;}
    public string Club {get;private set;}="";
    public string Name {get;private set;}="";
    public string Color {get;private set;}="#174a7c";
    public List<ClubSeason> Seasons {get;}=[];
    public List<ClubInternational> Entries {get;}=[];
    public async Task<IActionResult> OnGetAsync(Guid course,string club,CancellationToken ct)
    {
        CourseId=course;Club=club;
        var origin=await db.Courses.AsNoTracking().Where(c=>c.Id==course).Select(c=>new{c.Region,c.Gender}).SingleOrDefaultAsync(ct);
        if(origin is null)return NotFound();
        var team=await db.Teams.AsNoTracking().SingleOrDefaultAsync(t=>t.CourseId==course&&t.TeamId==club,ct);
        if(team is null)return NotFound();
        Name=team.Name;Color=Catalog.Federations.FirstOrDefault(f=>f.Code==origin.Region)?.Color??"#174a7c";
        var snapshots=await (from t in db.Teams.AsNoTracking()
            join c in db.Courses.AsNoTracking() on t.CourseId equals c.Id
            where t.TeamId==club&&c.Region==origin.Region&&c.Gender==origin.Gender
            orderby c.Year descending
            select new{c.Id,c.Year,c.PreviousCourseId,t.Division,t.Group,c.Status}).ToListAsync(ct);
        var ids=snapshots.Select(s=>s.Id).ToArray();
        var rows=await db.Standings.AsNoTracking().Where(r=>ids.Contains(r.CourseId)&&r.TeamId==club).ToDictionaryAsync(r=>r.CourseId,ct);
        foreach(var s in snapshots)
        {
            var row=rows.GetValueOrDefault(s.Id);
            var next=snapshots.FirstOrDefault(n=>n.PreviousCourseId==s.Id);
            string movement=next is null?"—":next.Division<s.Division?"Ascenso":next.Division>s.Division?"Descenso":"Permanencia";
            Seasons.Add(new(s.Id,s.Year,s.Division,s.Group,row?.Rank??0,row?.Played??0,row?.Won??0,row?.Drawn??0,row?.Lost??0,row?.Points??0,movement));
        }
        await foreach(var edition in db.FifpEditions.AsNoTracking().Where(e=>e.Kind=="clubs"&&e.Gender==origin.Gender).OrderByDescending(e=>e.Year).AsAsyncEnumerable().WithCancellation(ct))
        {
            var value=FifpService.Decode(edition);
            foreach(var t in value.Tournaments.Values.Where(t=>t.Entrants.Any(x=>x.Id==club&&x.Region==origin.Region)))
            {
                var games=t.Matches.Where(m=>m.HomeId==club||m.AwayId==club).ToArray();
                string result=t.Champion==club?"Campeón":t.RunnerUp==club?"Subcampeón":games.LastOrDefault()?.Stage??"Participante";
                Entries.Add(new(edition.Id,edition.Year,t.Key,result,games.Length,games.Sum(m=>m.HomeId==club?m.HomeGoals:m.AwayGoals),games.Sum(m=>m.HomeId==club?m.AwayGoals:m.HomeGoals)));
            }
        }
        return Page();
    }
}
