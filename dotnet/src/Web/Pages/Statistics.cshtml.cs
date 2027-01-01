using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;

public sealed class StatisticsModel(FootballDb db):PageModel
{
    public CourseSummary? Course {get;private set;}
    public FifpEdition? Edition {get;private set;}
    public string Tournament {get;private set;}="";
    public Dictionary<string,string> Names {get;private set;}=[];
    public Dictionary<string,string> Regions {get;private set;}=[];
    public Dictionary<string,Guid> DomesticCourses {get;private set;}=[];
    public SportArchive Stats {get;}=new();
    public int? Division {get;private set;}
    public string? Group {get;private set;}
    public string? Club {get;private set;}
    public string Sort {get;private set;}="goals";
    public string Title {get;private set;}="";
    public string Color => Catalog.Federations.FirstOrDefault(f=>f.Code==Course?.Region)?.Color??"#174a7c";
    public int PageNumber {get;private set;}
    public int Total {get;private set;}
    public RecordedPlayer[] Rows {get;private set;}=[];
    public const int PageSize=50;
    public bool AwardsAvailable=>string.IsNullOrEmpty(Club)&&(Edition is not null||Course?.Status==CourseStatus.Completed&&(Division is >0||Division==0&&!string.IsNullOrEmpty(Group)));
    public async Task<IActionResult> OnGetAsync(Guid? course,Guid? edition,string? tournament,int? division,string? group,string? club,string? sort,int p=1,CancellationToken ct=default)
    {
        Division=division;Group=group;Club=club;
        Sort=sort is "appearances" or "yellow" or "red" or "assists" or "minutes" or "clean" or "per90"?sort:"goals";
        if(course is Guid id)
        {
            Course=await db.Courses.AsNoTracking().Where(c=>c.Id==id).Select(c=>new CourseSummary(c.Id,c.Region,c.Gender,c.Year,c.Seed,c.Status,c.PreviousCourseId,c.ArchiveOnly,c.ImportNote)).SingleOrDefaultAsync(ct);
            if(Course is null)return NotFound();
            Title=$"{FifpModel.RegionName(Course.Region)} · {Course.Year} · {(Course.Gender==Gender.M?"Masculina":"Femenina")}";
            Names=await db.Teams.AsNoTracking().Where(t=>t.CourseId==id).ToDictionaryAsync(t=>t.TeamId,t=>t.Name,ct);
            var query=db.Fixtures.AsNoTracking().Where(f=>f.CourseId==id&&f.HomeGoals!=null&&f.AwayGoals!=null);
            if(division.HasValue)query=query.Where(f=>f.Division==division.Value);
            if(!string.IsNullOrEmpty(group))query=query.Where(f=>f.Group==group);
            if(!string.IsNullOrEmpty(club))query=query.Where(f=>f.HomeId==club||f.AwayId==club);
            await foreach(var f in query.Select(f=>new{f.HomeGoals,f.AwayGoals,f.ReportJson}).AsAsyncEnumerable().WithCancellation(ct))
                Stats.Add(f.HomeGoals!.Value,f.AwayGoals!.Value,SportArchive.Read(f.ReportJson));
        }
        else if(edition is Guid eid)
        {
            Edition=await db.FifpEditions.AsNoTracking().SingleOrDefaultAsync(e=>e.Id==eid,ct);
            if(Edition is null)return NotFound();
            var decoded=FifpService.Decode(Edition);
            if(!decoded.Tournaments.TryGetValue(tournament??"",out var selected))return NotFound();
            Tournament=selected.Key;
            Title=$"{InternationalEngine.Label(Tournament)} · {Edition.Year} · {(Edition.Gender==Gender.M?"Masculina":"Femenina")}";
            Names=selected.Entrants.ToDictionary(t=>t.Id,t=>t.Name);
            Regions=selected.Entrants.ToDictionary(t=>t.Id,t=>t.Region);
            if(Edition.Kind=="clubs")DomesticCourses=selected.Entrants.ToDictionary(t=>t.Id,t=>t.DomesticCourseId);
            foreach(var m in selected.Matches)
            {
                ct.ThrowIfCancellationRequested();
                if(string.IsNullOrEmpty(club)||m.HomeId==club||m.AwayId==club)Stats.Add(m.HomeGoals,m.AwayGoals,m.Report);
            }
        }
        else return NotFound();
        var rows=Stats.Players.Where(r=>string.IsNullOrEmpty(club)||r.TeamId==club);
        var ordered=rows.OrderByDescending(r=>Sort switch{"appearances"=>r.Appearances,"yellow"=>r.Yellow,"red"=>r.Red,"assists"=>r.Assists,"minutes"=>r.Minutes,"clean"=>r.CleanSheets,"per90"=>r.GoalsPer90??-1,_=>r.Goals})
            .ThenByDescending(r=>r.Goals).ThenBy(r=>r.Name,StringComparer.Ordinal).ThenBy(r=>r.TeamId).ThenBy(r=>r.PlayerId);
        Total=rows.Count();
        PageNumber=Math.Clamp(p,1,Math.Max(1,(Total+PageSize-1)/PageSize));
        Rows=ordered.Skip((PageNumber-1)*PageSize).Take(PageSize).ToArray();
        return Page();
    }
}
