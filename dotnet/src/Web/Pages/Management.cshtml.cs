using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;
public sealed class ManagementModel(FootballDb db,ICourseStore store):PageModel
{
    public IReadOnlyList<CourseSummary> Courses {get;private set;}=[];
    public CourseSummary? Selected {get;private set;}
    public List<CourseTeam> Teams {get;private set;}=[];
    public ManagementState? State {get;private set;}
    public string Club {get;private set;}="";
    public int Division {get;private set;}
    public string Movement {get;private set;}="";
    public CourseTeam? Team {get;private set;}
    public List<Player> Players {get;private set;}=[];
    public Dictionary<string,string> Names {get;private set;}=[];
    public long Payroll(string team)
    {
        if(State is null)return 0;
        return State.Contracts.Values.Where(c=>c.OwnerId==team).Sum(c=>c.Wage)
            -State.Loans.Where(l=>l.LenderId==team).Sum(l=>l.WageShare)+State.Loans.Where(l=>l.BorrowerId==team).Sum(l=>l.WageShare);
    }
    public string Name(string? id)=>id is null?"—":Names.GetValueOrDefault(id,id);
    public async Task OnGetAsync(Guid? course,string? club,int? division,string? movement,CancellationToken ct)
    {
        Courses=await store.List(ct);
        Selected=Courses.FirstOrDefault(x=>x.Id==course)??Courses.OrderByDescending(x=>x.Year).FirstOrDefault();
        if(Selected is null)return;
        var id=Selected.Id;
        var json=await db.Courses.AsNoTracking().Where(c=>c.Id==id).Select(c=>c.ManagementJson).SingleAsync(ct);
        Teams=await db.Teams.AsNoTracking().Where(t=>t.CourseId==id).OrderBy(t=>t.Division).ThenBy(t=>t.Name).ToListAsync(ct);
        Names=Teams.ToDictionary(t=>t.TeamId,t=>t.Name);
        if(json is null)return;
        State=ManagementEngine.Read(new Course{ManagementJson=json});
        foreach(var a in State.Accounts.Values)Names.TryAdd(a.TeamId,a.TeamName);
        Division=division.HasValue&&Teams.Any(t=>t.Division==division.Value)?division.Value:0;
        Club=club??"";Movement=movement??"";Team=Teams.FirstOrDefault(t=>t.TeamId==Club);
        if(Team is not null)
        {
            var owned=State.Contracts.Values.Where(c=>c.OwnerId==Club).Select(c=>c.PlayerId).ToArray();
            Players=await db.Players.AsNoTracking().Where(p=>p.CourseId==id&&(p.TeamId==Club||owned.Contains(p.Id))).OrderBy(p=>p.Position).ThenByDescending(p=>p.Overall).ToListAsync(ct);
        }
    }
}
