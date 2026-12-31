using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages.Admin;

[Authorize(Policy=SiteAccess.AdminPolicy)]
public sealed class GamesModel(GameLibrary games,FootballDb db,SimulationGate gate,IHostApplicationLifetime lifetime,ILogger<GamesModel> logger):PageModel
{
    [TempData]public string? Message{get;set;}
    public IReadOnlyList<GameEntry> Entries=>games.Entries();
    public string ActiveId=>games.ActiveId;
    public string? PendingId=>games.PendingId;
    public bool RestartOnSwitch=>games.RestartOnSwitch;
    public bool Busy=>gate.Busy;
    public int Courses{get;private set;}
    public int? LastYear{get;private set;}
    public async Task<IActionResult> OnGetAsync(CancellationToken ct)
    {
        if(!games.Enabled)return NotFound();
        Courses=await db.Courses.CountAsync(ct);
        LastYear=await db.Courses.Select(c=>(int?)c.Year).MaxAsync(ct);
        return Page();
    }
    public async Task<IActionResult> OnPostCreateAsync(string expected,string? name,CancellationToken ct)
        =>await Mutate(expected,()=>games.Create(expected,name),"Partida vacía creada. Todavía no es la partida activa.",ct);
    public async Task<IActionResult> OnPostArchiveAsync(string expected,string id,bool archived,CancellationToken ct)
        =>await Mutate(expected,()=>games.Archive(expected,id,archived),archived?"Partida archivada; los datos se conservan.":"Partida recuperada del archivo.",ct);
    private async Task<IActionResult> Mutate(string expected,Action change,string success,CancellationToken ct)
    {
        if(!games.Enabled)return NotFound();
        if(!ModelState.IsValid||expected!=games.ActiveId)return BadRequest();
        using var lease=gate.TryEnter();
        if(lease is null){Message="Hay otra operación activa. Intenta nuevamente cuando termine.";return RedirectToPage();}
        try
        {
            if(await db.SimulationJobs.AnyAsync(x=>x.Status=="running"||x.Status=="queued",ct))
                throw new InvalidOperationException("Hay simulaciones pendientes o en curso.");
            change();Message=success;
        }
        catch(InvalidOperationException e){Message=e.Message;}
        catch(Exception e) when(e is IOException or UnauthorizedAccessException)
        {logger.LogError(e,"Error en gestor de partidas");Message="No se pudo modificar el registro. Revisa el almacenamiento.";}
        return RedirectToPage();
    }
    public async Task<IActionResult> OnPostActivateAsync(string expected,string id,string? confirmation,CancellationToken ct)
    {
        if(!games.Enabled)return NotFound();
        if(!ModelState.IsValid||expected!=games.ActiveId||confirmation!="CAMBIAR")
            return BadRequest("Escribe CAMBIAR para confirmar.");
        var lease=gate.TryEnter();
        if(lease is null){Message="Hay otra operación activa. Intenta nuevamente cuando termine.";return RedirectToPage();}
        bool transferred=false;
        try
        {
            if(await db.SimulationJobs.AnyAsync(x=>x.Status=="running"||x.Status=="queued",ct))
                throw new InvalidOperationException("Hay simulaciones pendientes o en curso.");
            // Register the graceful shutdown callback before committing the selection.
            if(games.RestartOnSwitch)Response.OnCompleted(()=>
            {
                if(transferred)lifetime.StopApplication();
                return Task.CompletedTask;
            });
            games.Activate(expected,id,lease);
            transferred=true;
            Message=games.RestartOnSwitch?"Cambio guardado. El servicio se está reiniciando. Espera unos segundos y actualiza."
                :"Cambio guardado. Reinicia el servicio para abrir la partida seleccionada.";
            return RedirectToPage();
        }
        catch(InvalidOperationException e){Message=e.Message;return RedirectToPage();}
        catch(Exception e) when(e is IOException or UnauthorizedAccessException)
        {logger.LogError(e,"Error al cambiar de partida");Message="No se pudo cambiar la partida. Revisa el almacenamiento.";return RedirectToPage();}
        finally{if(!transferred)lease.Dispose();}
    }
}
