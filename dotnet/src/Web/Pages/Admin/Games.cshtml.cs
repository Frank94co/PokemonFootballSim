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
    public string? TransitionTarget{get;private set;}
    public bool Busy=>gate.Busy;
    public int Courses{get;private set;}
    public int? LastYear{get;private set;}
    public async Task<IActionResult> OnGetAsync(CancellationToken ct)
    {
        if(!games.Enabled)return NotFound();
        TransitionTarget=games.PendingId;
        if(TransitionTarget is not null)return Page();
        Courses=await db.Courses.CountAsync(ct);
        LastYear=await db.Courses.Select(c=>(int?)c.Year).MaxAsync(ct);
        return Page();
    }
    public IActionResult OnGetSwitchStatus(string? target)
    {
        if(!games.Enabled)return NotFound();
        Response.Headers["Cache-Control"]="no-store";
        return new JsonResult(new{activeId=games.ActiveId,pendingId=games.PendingId,
            ready=target==games.ActiveId&&games.PendingId is null});
    }
    public async Task<IActionResult> OnPostCreateAsync(string expected,string? name,CancellationToken ct)
        =>await Mutate(expected,()=>games.Create(expected,name),"Partida vacía creada. Todavía no es la partida activa.",ct);
    public async Task<IActionResult> OnPostRenameAsync(string expected,string id,string? name,CancellationToken ct)
        =>await Mutate(expected,()=>games.Rename(expected,id,name),"Nombre de partida actualizado.",ct);
    public async Task<IActionResult> OnPostArchiveAsync(string expected,string id,bool archived,CancellationToken ct)
        =>await Mutate(expected,()=>games.Archive(expected,id,archived),archived?"Partida archivada; los datos se conservan.":"Partida recuperada del archivo.",ct);
    private async Task<IActionResult> Mutate(string expected,Action change,string success,CancellationToken ct)
    {
        if(!games.Enabled)return NotFound();
        if(!ModelState.IsValid||expected!=games.ActiveId)return BadRequest();
        using var lease=gate.TryEnter();
        if(lease is null){Message="Hay otra operación activa (simulación, copia de seguridad o cambio de partida). Intenta nuevamente cuando termine.";return RedirectToPage();}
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
        if(!ModelState.IsValid||confirmation!="CAMBIAR")
            return BadRequest("Escribe CAMBIAR para confirmar.");
        if(expected!=games.ActiveId){Message="La partida activa ya cambió. Confirma la selección desde la página actualizada.";return RedirectToPage();}
        var lease=gate.TryEnter();
        if(lease is null){Message="Hay otra operación activa (simulación, copia de seguridad o cambio de partida). Intenta nuevamente cuando termine.";return RedirectToPage();}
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
            // Deliver the complete wait page (including its polling script) before shutting down.
            // Do not redirect into a transient 502 or render stale data from the previous game.
            TransitionTarget=id;
            return Page();
        }
        catch(InvalidOperationException e){Message=e.Message;return RedirectToPage();}
        catch(Exception e) when(e is IOException or UnauthorizedAccessException)
        {logger.LogError(e,"Error al cambiar de partida");Message="No se pudo cambiar la partida. Revisa el almacenamiento.";return RedirectToPage();}
        finally{if(!transferred)lease.Dispose();}
    }
}
