using System.Reflection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages.Admin;

[Authorize(Policy=SiteAccess.AdminPolicy)]
public sealed class ControlModel(FootballDb db,ServerControl control,SimulationGate gate):PageModel
{
    [TempData]public string? Message {get;set;}
    public string ApplicationVersion=>typeof(ControlModel).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion??typeof(ControlModel).Assembly.GetName().Version?.ToString()??"Desconocida";
    public ResourceStatus Resources {get;private set;}=null!;
    public IReadOnlyList<BackupEntry> Backups {get;private set;}=[];
    public List<SimulationJob> Jobs {get;private set;}=[];
    public bool Maintenance=>control.Maintenance;
    public bool CanMaintain=>control.CanMaintain;
    public bool Busy=>gate.Busy;
    public bool AutomaticBackups=>control.AutomaticBackups;
    public int BackupHours=>control.BackupHours;
    public int BackupKeep=>control.BackupKeep;
    public (DateTimeOffset? At,bool? Success) BackupAttempt=>control.BackupAttempt();
    public string Size(long? bytes)=>bytes is long b?$"{b/1048576d:N1} MiB":"No disponible";
    private async Task Load(CancellationToken ct)
    {
        Resources=control.Sample();
        Backups=control.Backups();
        Jobs=await db.SimulationJobs.AsNoTracking().OrderByDescending(j=>j.Status=="running"||j.Status=="queued")
            .ThenByDescending(j=>j.CreatedUtc).Take(12).Select(j=>new SimulationJob
            {Id=j.Id,Kind=j.Kind,Status=j.Status,Phase=j.Phase,Done=j.Done,Total=j.Total,CreatedUtc=j.CreatedUtc}).ToListAsync(ct);
    }
    public Task OnGetAsync(CancellationToken ct)=>Load(ct);
    public async Task<IActionResult> OnGetDiagnosticsAsync(CancellationToken ct)
    {
        await Load(ct);
        return new JsonResult(new{schemaVersion=1,applicationVersion=ApplicationVersion,maintenance=Maintenance,busy=Busy,resources=Resources,
            automaticBackups=AutomaticBackups,backupHours=BackupHours,backupKeep=BackupKeep,
            backupAttempt=new{at=BackupAttempt.At,success=BackupAttempt.Success},backups=Backups,
            jobs=Jobs.Select(j=>new{j.Id,j.Kind,j.Status,j.Phase,j.Done,j.Total,j.CreatedUtc})});
    }
    public IActionResult OnPostMaintenance(bool? enabled)
    {
        if(!ModelState.IsValid||enabled is null)return BadRequest();
        try{control.SetMaintenance(enabled.Value);Message=enabled.Value?"Mantenimiento activado. Las operaciones en curso no se cancelan.":"Consulta pública habilitada.";}
        catch(Exception e) when(e is IOException or UnauthorizedAccessException or InvalidOperationException){Message="No fue posible modificar el mantenimiento. Revisa el almacenamiento del servidor.";}
        return RedirectToPage();
    }
    public IActionResult OnGetBackup(string? name)
    {
        var stream=control.OpenBackup(name);
        return stream is null?NotFound():new FileStreamResult(stream,"application/octet-stream"){FileDownloadName=name!,EnableRangeProcessing=false};
    }
}
