using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages.Admin;

[Authorize(Policy=SiteAccess.AdminPolicy)]
public sealed class GamesModel(GameLibrary games,FootballDb db,SimulationGate gate,GameWork work,IHostApplicationLifetime lifetime,ILogger<GamesModel> logger):PageModel
{
    [TempData]public string? Message{get;set;}
    public IReadOnlyList<GameEntry> Entries{get;private set;}=[];
    public GameWorkState? Operation{get;private set;}
    public bool Working=>Operation?.Status is "queued" or "running";
    public long? FreeBytes{get;private set;}
    public IReadOnlyList<StagedGame> Staged{get;private set;}=[];
    public string ImportDirectory=>games.ImportDirectory;
    public long GamesBytes=>Entries.Sum(x=>x.Bytes);
    public long AutoBytes=>Entries.SelectMany(x=>x.Backups).Where(x=>x.Kind=="automatic").Sum(x=>x.Bytes);
    public long ManualBytes=>Entries.SelectMany(x=>x.Backups).Where(x=>x.Kind=="manual").Sum(x=>x.Bytes);
    public long StagedBytes=>Staged.Sum(x=>x.Bytes);
    public string Size(long bytes)=>$"{bytes/1073741824d:N2} GiB";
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
        Operation=work.State;
        Entries=games.Entries();Staged=games.Staged();FreeBytes=games.FreeBytes();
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

    public IActionResult OnGetDownloadBackup(string id,string? kind,string? name)
    {
        var stream=games.OpenBackup(id,kind,name);
        if(stream is null)return NotFound();
        Response.Headers["Cache-Control"]="no-store";
        return new FileStreamResult(stream,"application/octet-stream"){FileDownloadName=name!,EnableRangeProcessing=false};
    }
    public IActionResult OnGetOperationStatus()
    {
        if(!games.Enabled)return NotFound();
        Response.Headers["Cache-Control"]="no-store";
        return new JsonResult(work.State);
    }
    public Task<IActionResult> OnPostImportAsync(string expected,string? staged,string? name,CancellationToken ct)
    {
        var library=games;
        return Queue(expected,"Importando partida externa",()=>library.Import(expected,staged,name),ct);
    }
    public Task<IActionResult> OnPostBackupAsync(string expected,string id,CancellationToken ct)
    {
        var library=games;
        return Queue(expected,"Creando copia manual",()=>library.ManualBackup(expected,id),ct);
    }
    public Task<IActionResult> OnPostDuplicateAsync(string expected,string id,string? name,CancellationToken ct)
    {
        var library=games;
        return Queue(expected,"Duplicando partida",()=>library.Duplicate(expected,id,name),ct);
    }
    public Task<IActionResult> OnPostRestoreAsync(string expected,string id,string? name,string? kind,string? backup,CancellationToken ct)
    {
        var library=games;
        return Queue(expected,"Restaurando como nueva partida",()=>library.Restore(expected,id,name,kind,backup),ct);
    }
    public Task<IActionResult> OnPostDeleteAsync(string expected,string id,string? confirmName,string? confirmation,CancellationToken ct)
    {
        var library=games;
        return Queue(expected,"Eliminando partida archivada",()=>library.DeleteArchived(expected,id,confirmName,confirmation),ct);
    }
    private async Task<IActionResult> Queue(string expected,string label,Action action,CancellationToken ct)
    {
        if(!games.Enabled)return NotFound();
        if(!ModelState.IsValid||expected!=games.ActiveId)return BadRequest();
        var lease=gate.TryEnter();
        if(lease is null){Message="Hay otra operación activa. Intenta nuevamente cuando termine.";return RedirectToPage();}
        bool transferred=false;
        try
        {
            if(games.PendingId is not null||await db.SimulationJobs.AnyAsync(x=>x.Status=="running"||x.Status=="queued",ct))
                throw new InvalidOperationException("Hay un cambio de partida o simulaciones pendientes.");
            transferred=work.TryStart(label,action,lease);
            Message=transferred?"Operación enviada. Consulta el estado en esta página.":"No se pudo iniciar la operación.";
        }
        catch(InvalidOperationException e){Message=e.Message;}
        finally{if(!transferred)lease.Dispose();}
        return RedirectToPage();
    }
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
