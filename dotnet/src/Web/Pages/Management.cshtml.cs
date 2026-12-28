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
    public string? Region {get;private set;}
    public List<CourseTeam> Teams {get;private set;}=[];
    public ManagementState? State {get;private set;}
    public string Club {get;private set;}="";
    public int Division {get;private set;}
    public string Movement {get;private set;}="";
    public CourseTeam? Team {get;private set;}
    public List<Player> Players {get;private set;}=[];
    public Dictionary<string,string> Names {get;private set;}=[];
    public List<InstitutionSection> Sections {get;private set;}=[];
    public bool InstitutionReviewed {get;private set;}
    public bool OppositePresent {get;private set;}
    public sealed record InstitutionSection(string TeamId,string Name,Gender Gender,long Cash,long Debt,string Status);
    public long Payroll(string team)
    {
        if(State is null)return 0;
        return State.Contracts.Values.Where(c=>c.OwnerId==team).Sum(c=>c.Wage)
            -State.Loans.Where(l=>l.LenderId==team).Sum(l=>l.WageShare)+State.Loans.Where(l=>l.BorrowerId==team).Sum(l=>l.WageShare);
    }
    public string Name(string? id)=>id is null?"—":Names.GetValueOrDefault(id,id);
    public async Task OnGetAsync(Guid? course,string? region,Gender? gender,int? year,string? club,int? division,string? movement,CancellationToken ct)
    {
        var all=await store.List(ct);
        var selectedRegion=region??all.FirstOrDefault(x=>x.Id==course)?.Region??all.OrderByDescending(x=>x.Year).ThenBy(x=>x.Region).FirstOrDefault()?.Region;
        Region=selectedRegion;
        Courses=all.Where(x=>x.Region==selectedRegion).ToArray();
        if(selectedRegion is null)return;
        Selected=RegionalCourseSelector.Select(Courses,selectedRegion,course,gender,year);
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
        var externalIds=State.Movements.SelectMany(m=>new[]{m.From,m.To}).OfType<string>().Where(x=>!Names.ContainsKey(x)).Distinct().ToArray();
        if(externalIds.Length>0)
        {
            var external=await db.Teams.AsNoTracking().Where(t=>externalIds.Contains(t.TeamId)&&db.Courses.Any(c=>c.Id==t.CourseId&&c.Year==Selected.Year)).Select(t=>new{t.TeamId,t.Name}).Distinct().ToListAsync(ct);
            foreach(var t in external)Names.TryAdd(t.TeamId,t.Name);
        }
        if(Team is not null)
        {
            var institution=Team.InstitutionId;
            foreach(var section in Teams.Where(t=>t.InstitutionId==institution))
            {
                var f=State.Funds[section.TeamId];Sections.Add(new(section.TeamId,section.Name,Selected.Gender,f.Balance,f.Debt,f.Status));
            }
            var other=await db.Courses.AsNoTracking().Where(c=>c.Region==Selected.Region&&c.Year==Selected.Year&&c.Gender!=Selected.Gender)
                .Include(c=>c.Teams.Where(t=>t.InstitutionId==institution)).AsSplitQuery().SingleOrDefaultAsync(ct);
            OppositePresent=other?.ManagementJson is not null;
            if(OppositePresent&&other is not null)
            {
                var os=ManagementEngine.Read(other);
                foreach(var section in other.Teams)
                    if(os.Funds.TryGetValue(section.TeamId,out var f))Sections.Add(new(section.TeamId,section.Name,other.Gender,f.Balance,f.Debt,f.Status));
            }
            InstitutionReviewed=await db.WorldWindows.AnyAsync(w=>w.Year==Selected.Year&&w.Kind=="institutions",ct);
            var owned=State.Contracts.Values.Where(c=>c.OwnerId==Club).Select(c=>c.PlayerId).ToArray();
            Players=await db.Players.AsNoTracking().Where(p=>p.CourseId==id&&(p.TeamId==Club||owned.Contains(p.Id))).OrderBy(p=>p.Position).ThenByDescending(p=>p.Overall).ToListAsync(ct);
        }
    }
}
