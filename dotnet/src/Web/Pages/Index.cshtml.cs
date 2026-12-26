using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Web.Pages;
public sealed class IndexModel(FootballDb db, CourseService service, ICourseStore store) : PageModel
{
    public IReadOnlyList<CourseSummary> Courses { get; private set; } = [];
    public CourseSummary? Selected { get; private set; }
    public List<CourseTeam> Teams { get; private set; } = [];
    public List<Standing> Table { get; private set; } = [];
    public List<Fixture> Fixtures { get; private set; } = [];
    public int Division { get; private set; }
    public string Group { get; private set; } = "";
    public int Day { get; private set; }
    public int[] Divisions { get; private set; } = [];
    public string[] Groups { get; private set; } = [];
    public int[] Days { get; private set; } = [];
    public CourseSummary? Successor {get;private set;}
    public CourseSummary? Previous {get;private set;}
    public Dictionary<string,int> Destinations {get;private set;}=[];
    public HashSet<string> PlayoffTeams {get;private set;}=[];
    public Dictionary<int,string> DayLabels {get;private set;}=[];
    public int? ReformPhase {get;private set;}
    public bool SuccessorConflict {get;private set;}
    public int Admitted {get;private set;}
    public Dictionary<string,string> International {get;private set;}=[];
    [TempData] public string? Message { get; set; }
    public Dictionary<string,CourseTeam> Club { get; private set; } = [];
    public async Task OnGetAsync(Guid? course, int? division, string? group, int? day, CancellationToken ct)
    {
        Courses = await store.List(ct);
        Selected = Courses.FirstOrDefault(x => x.Id == course) ?? Courses.OrderByDescending(x=>x.Year).FirstOrDefault();
        if (Selected is null) return;
        var id = Selected.Id;
        var edition=await db.FifpEditions.AsNoTracking().SingleOrDefaultAsync(e=>e.Kind=="clubs"&&e.Gender==Selected.Gender&&e.Year==Selected.Year+1,ct);
        if(edition is not null)
        {
            var value=FifpService.Decode(edition);
            if(value.DomesticCourses.GetValueOrDefault(Selected.Region)==id)
                International=value.Tournaments.Where(t=>t.Key is "CL" or "IL" or "CO").SelectMany(kv=>kv.Value.Entrants.Where(t=>t.Region==Selected.Region).Select(t=>(t.Id,kv.Key))).ToDictionary(x=>x.Id,x=>x.Key);
        }
        Teams = await db.Teams.AsNoTracking().Where(x=>x.CourseId==id).ToListAsync(ct);
        Club = Teams.ToDictionary(x=>x.TeamId);
        if(Selected.Region=="JHT"&&Selected.Gender==Gender.M)ReformPhase=JohtoRules.Phase(Teams);
        Successor=Courses.FirstOrDefault(x=>x.PreviousCourseId==id);
        Previous=Courses.FirstOrDefault(x=>x.Id==Selected.PreviousCourseId);
        SuccessorConflict=Successor is null&&Courses.Any(x=>x.Region==Selected.Region&&x.Gender==Selected.Gender&&x.Year==Selected.Year+1);
        if(Successor is not null)
        {
            Destinations=await db.Teams.AsNoTracking().Where(x=>x.CourseId==Successor.Id).ToDictionaryAsync(x=>x.TeamId,x=>x.Division,ct);
            Admitted=Destinations.Keys.Count(k=>!Club.ContainsKey(k));
        }
        var playedPlayoffs=await db.Fixtures.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==-1).Select(x=>new{x.HomeId,x.AwayId}).ToListAsync(ct);
        PlayoffTeams=playedPlayoffs.SelectMany(x=>new[]{x.HomeId,x.AwayId}).ToHashSet();
        Divisions = Teams.Select(x=>x.Division).Distinct().Order().ToArray();
        if(await db.Fixtures.AnyAsync(x=>x.CourseId==id&&x.Division==0,ct))Divisions=[..Divisions,0];
        if(playedPlayoffs.Count>0)Divisions=[..Divisions,-1];
        Division = division.HasValue && Divisions.Contains(division.Value)?division.Value:Divisions[0];
        Groups = Division<=0?await db.Fixtures.Where(x=>x.CourseId==id&&x.Division==Division).Select(x=>x.Group).Distinct().Order().ToArrayAsync(ct):Teams.Where(x=>x.Division==Division).Select(x=>x.Group).Distinct().OrderBy(g=>int.TryParse(g,out int n)?n:0).ThenBy(g=>g).ToArray();
        Group = group is not null&&Groups.Contains(group)?group:Groups[0];
        Table = await db.Standings.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==Division&&x.Group==Group)
            .OrderBy(x=>x.Rank).ThenBy(x=>x.TeamId).ToListAsync(ct);
        var matches=db.Fixtures.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==Division&&x.Group==Group);
        Days=await matches.Select(x=>x.Matchday).Distinct().Order().ToArrayAsync(ct);
        if(Division<=0)
        {
            var labels=await matches.Select(x=>new{x.Matchday,x.Stage}).Distinct().ToListAsync(ct);
            DayLabels=labels.GroupBy(x=>x.Matchday).ToDictionary(g=>g.Key,g=>g.OrderBy(x=>x.Stage).First().Stage.Replace(" · Ida",""));
        }
        Day=day.HasValue&&Days.Contains(day.Value)?day.Value:Days.FirstOrDefault();
        Fixtures=await matches.Where(x=>x.Matchday==Day).OrderBy(x=>x.Sequence).ToListAsync(ct);
    }
    private Task<bool> GlobalActive(CancellationToken ct)=>db.SimulationJobs.AnyAsync(j=>j.Kind=="global"&&(j.Status=="queued"||j.Status=="running"),ct);
    public async Task<IActionResult> OnPostInitializeAsync(string region,Gender gender,int year,int seed,CancellationToken ct)
    {
        if(await GlobalActive(ct)){Message="Hay una simulación global activa.";return RedirectToPage();}
        if(!ModelState.IsValid || !Enum.IsDefined(gender)) { Message="Parámetros incorrectos."; return RedirectToPage(); }
        try { var course=await service.Initialize(region,gender,year,seed,ct); return RedirectToPage(new{course=course.Id}); }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or DbUpdateException)
        { Message="No se pudo crear el curso: "+ex.Message; return RedirectToPage(); }
    }
    public async Task<IActionResult> OnPostAdvanceAsync(Guid course,CancellationToken ct)
    {
        if(await GlobalActive(ct)){Message="Hay una simulación global activa.";return RedirectToPage(new{course});}
        try
        {
            var next=await service.Advance(course,ct);
            Message=$"Temporada {next.Year} preparada. Resultados anteriores conservados.";
            return RedirectToPage(new{course=next.Id});
        }
        catch(Exception ex) when(ex is InvalidOperationException or KeyNotFoundException or DbUpdateException)
        { Message="No se pudo cerrar el curso: "+ex.Message;return RedirectToPage(new{course}); }
    }
    public async Task<IActionResult> OnPostSimulateAsync(Guid course,CancellationToken ct)
    {
        if(await GlobalActive(ct)){Message="Hay una simulación global activa.";return RedirectToPage(new{course});}
        try { await service.Run(course,ct); Message="Simulación finalizada."; }
        catch(DbUpdateConcurrencyException) { Message="El curso ya se ha actualizado en otra sesión."; }
        catch(KeyNotFoundException) { Message="Curso no encontrado."; }
        return RedirectToPage(new{course});
    }
}
