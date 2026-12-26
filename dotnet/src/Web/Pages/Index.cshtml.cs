using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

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
    [TempData] public string? Message { get; set; }
    public Dictionary<string,CourseTeam> Club { get; private set; } = [];
    public async Task OnGetAsync(Guid? course, int? division, string? group, int? day, CancellationToken ct)
    {
        Courses = await store.List(ct);
        Selected = Courses.FirstOrDefault(x => x.Id == course) ?? Courses.FirstOrDefault();
        if (Selected is null) return;
        var id = Selected.Id;
        Teams = await db.Teams.AsNoTracking().Where(x=>x.CourseId==id).ToListAsync(ct);
        Club = Teams.ToDictionary(x=>x.TeamId);
        Divisions = Teams.Select(x=>x.Division).Distinct().Order().ToArray();
        if (Selected.Region=="JHT" && Selected.Status==CourseStatus.Completed) Divisions=[..Divisions,0];
        Division = division.HasValue && Divisions.Contains(division.Value)?division.Value:Divisions[0];
        Groups = Division==0?["Copa"]:Teams.Where(x=>x.Division==Division).Select(x=>x.Group).Distinct().Order().ToArray();
        Group = group is not null&&Groups.Contains(group)?group:Groups[0];
        Table = await db.Standings.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==Division&&x.Group==Group)
            .OrderBy(x=>x.Rank).ThenBy(x=>x.TeamId).ToListAsync(ct);
        var matches=db.Fixtures.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==Division&&x.Group==Group);
        Days=await matches.Select(x=>x.Matchday).Distinct().Order().ToArrayAsync(ct);
        Day=day.HasValue&&Days.Contains(day.Value)?day.Value:Days.FirstOrDefault();
        Fixtures=await matches.Where(x=>x.Matchday==Day).OrderBy(x=>x.Sequence).ToListAsync(ct);
    }
    public async Task<IActionResult> OnPostInitializeAsync(string region,Gender gender,int year,int seed,CancellationToken ct)
    {
        if(!ModelState.IsValid || !Enum.IsDefined(gender)) { Message="Parámetros incorrectos."; return RedirectToPage(); }
        try { var course=await service.Initialize(region,gender,year,seed,ct); return RedirectToPage(new{course=course.Id}); }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or DbUpdateException)
        { Message="No se pudo crear el curso: "+ex.Message; return RedirectToPage(); }
    }
    public async Task<IActionResult> OnPostSimulateAsync(Guid course,CancellationToken ct)
    {
        try { await service.Run(course,ct); Message="Simulación finalizada."; }
        catch(DbUpdateConcurrencyException) { Message="El curso ya se ha actualizado en otra sesión."; }
        catch(KeyNotFoundException) { Message="Curso no encontrado."; }
        return RedirectToPage(new{course});
    }
}
