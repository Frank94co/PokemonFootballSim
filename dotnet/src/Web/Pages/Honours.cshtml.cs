using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;

public sealed record Honour(int Year,string Competition,string WinnerId,string Winner,string Runner,Guid Link,int? Sequence=null,string? Tournament=null);
public sealed class HonoursModel(FootballDb db):PageModel
{
    public CourseSummary? Course {get;private set;}
    public Gender Gender {get;private set;}
    public bool International=>Course is null;
    public string Color=>Catalog.Federations.FirstOrDefault(f=>f.Code==Course?.Region)?.Color??"#174a7c";
    public List<Honour> Titles {get;}=[];
    public string? Competition {get;private set;}
    public string[] Competitions {get;private set;}=[];
    public async Task<IActionResult> OnGetAsync(Guid? course,Gender gender=Gender.M,string? competition=null,CancellationToken ct=default)
    {
        Gender=gender;
        if(course is Guid id)
        {
            Course=await db.Courses.AsNoTracking().Where(c=>c.Id==id).Select(c=>new CourseSummary(c.Id,c.Region,c.Gender,c.Year,c.Seed,c.Status,c.PreviousCourseId,c.ArchiveOnly,c.ImportNote)).SingleOrDefaultAsync(ct);
            if(Course is null)return NotFound();
            Gender=Course.Gender;
            string region=Course.Region;
            var courses=await db.Courses.AsNoTracking().Where(c=>c.Region==region&&c.Gender==Gender&&c.Status==CourseStatus.Completed)
                .Select(c=>new{c.Id,c.Year}).ToListAsync(ct);
            var ids=courses.Select(c=>c.Id).ToArray();
            var years=courses.ToDictionary(c=>c.Id,c=>c.Year);
            var teams=await db.Teams.AsNoTracking().Where(t=>ids.Contains(t.CourseId)).Select(t=>new{t.CourseId,t.TeamId,t.Name}).ToListAsync(ct);
            var names=teams.ToDictionary(t=>(t.CourseId,t.TeamId),t=>t.Name);
            string Name(Guid key,string team)=>names.GetValueOrDefault((key,team),team);
            var standings=await db.Standings.AsNoTracking().Where(r=>ids.Contains(r.CourseId)&&r.Division==1&&r.Rank>=1&&r.Rank<=2&&r.Played>0).ToListAsync(ct);
            foreach(var g in standings.GroupBy(r=>(r.CourseId,r.Group)))
            {
                var winners=g.Where(r=>r.Rank==1).ToArray();
                if(winners.Length!=1)continue;
                var winner=winners[0];var runner=g.FirstOrDefault(r=>r.Rank==2);
                string label=region=="ALO"?"Liga insular · "+g.Key.Group:
                    standings.Where(r=>r.CourseId==g.Key.CourseId).Select(r=>r.Group).Distinct().Count()>1?"Primera · Grupo "+g.Key.Group:"Primera División";
                Titles.Add(new(years[winner.CourseId],label,winner.TeamId,Name(winner.CourseId,winner.TeamId),runner is null?"—":Name(runner.CourseId,runner.TeamId),winner.CourseId));
            }
            var finals=await db.Fixtures.AsNoTracking().Where(f=>ids.Contains(f.CourseId)&&f.Division==0&&f.Stage=="Final"&&f.HomeGoals!=null&&f.AwayGoals!=null)
                .Select(f=>new Fixture{CourseId=f.CourseId,Sequence=f.Sequence,Group=f.Group,HomeId=f.HomeId,AwayId=f.AwayId,HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties}).ToListAsync(ct);
            foreach(var g in finals.GroupBy(f=>(f.CourseId,f.Group)))
            {
                if(g.Count()!=1)continue; // don't infer winners of ambiguous historic brackets
                var f=g.Single();var winner=SportArchive.FinalWinner(f);
                if(winner is null)continue;
                var runner=winner==f.HomeId?f.AwayId:f.HomeId;
                Titles.Add(new(years[f.CourseId],f.Group,winner,Name(f.CourseId,winner),Name(f.CourseId,runner),f.CourseId,f.Sequence));
            }
        }
        else
        {
            if(!Enum.IsDefined(gender))return BadRequest();
            await foreach(var edition in db.FifpEditions.AsNoTracking().Where(e=>e.Gender==gender).AsAsyncEnumerable().WithCancellation(ct))
            {
                var value=FifpService.Decode(edition);
                foreach(var t in value.Tournaments.Values)
                {
                    var winner=t.Entrants.FirstOrDefault(x=>x.Id==t.Champion);
                    if(winner is null)continue;
                    var runner=t.Entrants.FirstOrDefault(x=>x.Id==t.RunnerUp);
                    Titles.Add(new(edition.Year,InternationalEngine.Label(t.Key),winner.Id,winner.Name,runner?.Name??"—",edition.Id,Tournament:t.Key));
                }
            }
        }
        Competitions=Titles.Select(t=>t.Competition).Distinct().Order().ToArray();
        Competition=Competitions.Contains(competition??"")?competition:null;
        if(Competition is not null)Titles.RemoveAll(t=>t.Competition!=Competition);
        return Page();
    }
}
