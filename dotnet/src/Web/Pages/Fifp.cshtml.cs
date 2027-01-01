using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Web.Pages;
public sealed class FifpModel(IFifpStore store,FifpService service,ICourseStore domestic,PokemonFootballSim.Infrastructure.FootballDb db,SimulationGate gate):PageModel
{
    [TempData] public string? Message {get;set;}
    public IReadOnlyList<FifpSummary> Editions {get;private set;}=[];
    public IReadOnlyList<CourseSummary> Domestic {get;private set;}=[];
    public InternationalEdition? Edition {get;private set;}
    public FifpSelection? Selection {get;private set;}
    public string? SelectionNotice {get;private set;}
    public IEnumerable<CourseSummary> DomesticReference=>Domestic.Where(c=>c.Year==(Selection?.Edition?.Year-1??GlobalYear)).OrderBy(c=>c.Region).ThenBy(c=>c.Gender);
    public int DomesticReferenceYear=>Selection?.Edition?.Year-1??GlobalYear;
    public Guid EditionId {get;private set;}
    public InternationalTournament? Tournament {get;private set;}
    public string Stage {get;private set;}="";
    public string Group {get;private set;}="";
    public InternationalGame? Match {get;private set;}
    public InternationalTeam? Club {get;private set;}
    public Dictionary<string,InternationalTeam> Teams {get;private set;}=[];
    public int GlobalYear {get;private set;}=2026;
    public int DefaultYear {get;private set;}=2027;
    public static string KindName(string k)=>k switch{"clubs"=>"Clubes","worldcup"=>"Mundial","nations"=>"Liga de Naciones",_=>k};
    public static string RegionName(string r)=>Catalog.Federations.FirstOrDefault(f=>f.Code==r)?.Name??r;
    public async Task<IActionResult> OnGetAsync(Guid? id,string? scope,Gender? gender,string? tournament,int? year,string? stage,string? group,int? match,string? club,CancellationToken ct)
    {
        Domestic=await domestic.List(ct);
        GlobalYear=Domestic.GroupBy(c=>(c.Region,c.Gender)).Select(g=>g.Max(c=>c.Year)).DefaultIfEmpty(2026).Min();
        DefaultYear=Domestic.Where(c=>c.Status==CourseStatus.Completed).Select(c=>c.Year+1).DefaultIfEmpty(2027).Max();
        Editions=await store.List(ct);
        Selection=FifpNavigation.Select(Editions,id,scope,gender,tournament,year);
        var selected=Selection.Edition;
        if(selected is null){SelectionNotice="No hay ediciones archivadas para esta competición y rama.";return Page();}
        var archived=await store.Load(selected.Id,ct);
        if(archived is null)return NotFound();
        EditionId=archived.Id;Edition=FifpService.Decode(archived);
        Tournament=Edition.Tournaments.GetValueOrDefault(Selection.Competition);
        if(Tournament is null)
        {
            SelectionNotice=$"{InternationalEngine.Label(Selection.Competition)} no consta en la edición {Edition.Year}. Selecciona otra temporada o competición.";
            return Page();
        }
        Teams=Tournament.Entrants.ToDictionary(t=>t.Id);
        Stage=Tournament.Matches.Any(m=>m.Stage==stage)?stage!:Tournament.Matches.FirstOrDefault()?.Stage??"";
        Group=Tournament.Groups.ContainsKey(group??"")?group!:Tournament.Groups.Keys.FirstOrDefault()??"";
        if(match.HasValue)Match=Tournament.Matches.FirstOrDefault(m=>m.Number==match.Value);
        if(club is not null)Club=Teams.GetValueOrDefault(club);
        return Page();
    }
    public async Task<IActionResult> OnPostSimulateAsync(string kind,Gender gender,int year,int seed,CancellationToken ct)
    {
        try
        {
            using var lease=gate.TryEnter();
            if(lease is null)throw new InvalidOperationException("Otra operación de simulación está activa.");
            if(await db.SimulationJobs.AnyAsync(j=>j.Status=="queued"||j.Status=="running",ct))throw new InvalidOperationException("Hay una ejecución en cola o activa.");
            if(!ModelState.IsValid)throw new InvalidOperationException("Parámetros inválidos.");
            var edition=await service.Run(kind,gender,year,seed,ct);
            Message="Edición archivada. Los resultados domésticos no se han modificado.";
            return RedirectToPage(new{id=edition.Id});
        }
        catch(Exception ex) when(ex is InvalidOperationException or DbUpdateException)
        {Message="No se pudo iniciar: "+ex.Message;return RedirectToPage();}
    }
}
