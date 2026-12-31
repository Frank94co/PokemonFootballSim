using System.Data;
using System.Globalization;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;
public sealed class JobsModel(FootballDb db,ICourseStore courses,IFifpStore fifp,SimulationGate gate):PageModel
{
    [TempData]public string? Message {get;set;}
    public List<SimulationJob> Jobs {get;private set;}=[];
    public SimulationJob? Selected {get;private set;}
    public LabReport? Lab {get;private set;}
    public PerformanceReport? Performance {get;private set;}
    public static string MiB(long? bytes)=>bytes is long b?(b/1048576d).ToString("N1"):"—";
    public List<WorldWindow> Windows {get;private set;}=[];
    public int SuggestedYear {get;private set;}=2026;
    public bool Active=>Jobs.Any(j=>j.Status is "queued" or "running");
    public static string StatusName(string s)=>s switch{"queued"=>"En cola","running"=>"En curso","completed"=>"Completado","failed"=>"Error","cancelled"=>"Cancelado","interrupted"=>"Interrumpido",_=>s};
    public async Task OnGetAsync(Guid? id,CancellationToken ct)
    {
        var all=await courses.List(ct);
        SuggestedYear=all.GroupBy(c=>(c.Region,c.Gender)).Select(g=>g.Max(c=>c.Year)).DefaultIfEmpty(2026).Min();
        Windows=await db.WorldWindows.AsNoTracking().OrderByDescending(w=>w.Year).ThenBy(w=>w.Kind).Take(9).ToListAsync(ct);
        Jobs=await db.SimulationJobs.AsNoTracking().OrderByDescending(j=>j.CreatedUtc).Take(30)
            .Select(j=>new SimulationJob{Id=j.Id,Kind=j.Kind,Status=j.Status,CreatedUtc=j.CreatedUtc,Done=j.Done,Total=j.Total}).ToListAsync(ct);
        var selectedId=id??Jobs.FirstOrDefault()?.Id;
        Selected=selectedId.HasValue?await db.SimulationJobs.AsNoTracking().SingleOrDefaultAsync(j=>j.Id==selectedId.Value,ct):null;
        if(Selected?.Kind=="lab"&&Selected.Report is { } report)Lab=JsonSerializer.Deserialize<LabReport>(report);
        if(Selected?.PerformanceJson is { } metrics)Performance=JsonSerializer.Deserialize<PerformanceReport>(metrics);
    }
    public Task<IActionResult> OnPostGlobalAsync(int year,int seed,CancellationToken ct)=>Enqueue("global",new(year,seed),ct);
    public Task<IActionResult> OnPostLabAsync(string region,Gender gender,int year,int seed,int seasons,int runs,CancellationToken ct)=>Enqueue("lab",new(year,seed,region,gender,seasons,runs),ct);
    public async Task<IActionResult> OnPostRetryAsync(Guid id,CancellationToken ct)
    {
        var prior=await db.SimulationJobs.AsNoTracking().Where(j=>j.Id==id).Select(j=>new{j.Kind,j.Status,j.Config}).SingleOrDefaultAsync(ct);
        if(prior is null)return NotFound();
        if(prior.Status is not ("interrupted" or "failed" or "cancelled")||prior.Kind is not ("global" or "lab"))return BadRequest();
        try
        {
            var options=JsonSerializer.Deserialize<JobOptions>(prior.Config)??throw new InvalidOperationException("Configuración inválida.");
            return await Enqueue(prior.Kind,options,ct);
        }
        catch(JsonException){Message="Configuración original inválida.";return RedirectToPage(new{id});}
        catch(InvalidOperationException ex){Message=ex.Message;return RedirectToPage(new{id});}
    }
    private async Task<IActionResult> Enqueue(string kind,JobOptions o,CancellationToken ct)
    {
        try
        {
            using var lease=gate.TryEnter();
            if(lease is null)throw new InvalidOperationException("Otra operación de simulación está activa.");
            if(!ModelState.IsValid)throw new InvalidOperationException("Configuración inválida.");
            if(kind=="lab")LabRunner.Validate(o);
            else
            {
                if(o.Year is <1900 or >9996)throw new InvalidOperationException("Año no válido.");
                GlobalRunner.Preflight(await courses.List(ct),o.Year);
                GlobalRunner.Plan(await fifp.List(ct),o.Year+1);
            }
            await using var tx=await db.Database.BeginTransactionAsync(IsolationLevel.Serializable,ct);
            if(await db.SimulationJobs.AnyAsync(j=>j.Status=="queued"||j.Status=="running",ct))throw new InvalidOperationException("Hay una ejecución activa. Espera a que finalice o cancélala.");
            var job=new SimulationJob{Id=Guid.NewGuid(),Kind=kind,Config=JsonSerializer.Serialize(o),CreatedUtc=DateTime.UtcNow,Phase="Esperando al trabajador"};
            db.SimulationJobs.Add(job);await db.SaveChangesAsync(ct);await tx.CommitAsync(ct);
            return RedirectToPage(new{id=job.Id});
        }
        catch(Exception ex) when(ex is InvalidOperationException or DbUpdateException){Message=ex.Message;return RedirectToPage();}
    }
    public async Task<IActionResult> OnPostCancelAsync(Guid id,CancellationToken ct)
    {
        if(!await db.SimulationJobs.AnyAsync(j=>j.Id==id,ct))return NotFound();
        int cancelled=await db.SimulationJobs.Where(j=>j.Id==id&&j.Status=="queued").ExecuteUpdateAsync(s=>s
            .SetProperty(j=>j.Status,"cancelled").SetProperty(j=>j.FinishedUtc,DateTime.UtcNow).SetProperty(j=>j.CancelRequested,true),ct);
        if(cancelled==0)await db.SimulationJobs.Where(j=>j.Id==id&&j.Status=="running").ExecuteUpdateAsync(s=>s.SetProperty(j=>j.CancelRequested,true),ct);
        return RedirectToPage(new{id});
    }
    // Export compact summaries from existing snapshots, without changing them or
    // loading historical match reports. Read one economic snapshot at a time.
    public async Task<IActionResult> OnGetMarketsAsync(CancellationToken ct)
    {
        using var lease=gate.TryEnter();
        if(lease is null||await db.SimulationJobs.AnyAsync(j=>j.Status=="running"||j.Status=="queued",ct))
            return BadRequest("Espera a que termine la simulación antes de exportar.");
        await using var tx=await db.Database.BeginTransactionAsync(IsolationLevel.Serializable,ct);
        var courses=await db.Courses.AsNoTracking().Where(c=>c.ManagementJson!=null&&!c.ArchiveOnly)
            .OrderBy(c=>c.Year).ThenBy(c=>c.Region).ThenBy(c=>c.Gender).Select(c=>new{c.Id,c.Year,c.Region,c.Gender}).ToListAsync(ct);
        var summaries=new List<CourseMarketMetrics>();
        foreach(var c in courses)
        {
            ct.ThrowIfCancellationRequested();
            var json=await db.Courses.AsNoTracking().Where(x=>x.Id==c.Id).Select(x=>x.ManagementJson).SingleAsync(ct);
            var state=JsonSerializer.Deserialize<ManagementState>(json!)!;
            var teams=await db.Teams.AsNoTracking().Where(t=>t.CourseId==c.Id).ToListAsync(ct);
            var births=await db.Players.AsNoTracking().Where(p=>p.CourseId==c.Id).Select(p=>new{p.Id,p.BirthYear}).ToDictionaryAsync(p=>p.Id,p=>p.BirthYear,ct);
            summaries.Add(MarketMetrics.Summarize(c.Region,c.Gender,c.Year,teams,state,births));
        }
        var windows=await db.WorldWindows.AsNoTracking().OrderBy(w=>w.Year).ThenBy(w=>w.Kind).ToListAsync(ct);
        await tx.CommitAsync(ct);
        var payload=JsonSerializer.Serialize(new{schemaVersion=1,generatedUtc=DateTime.UtcNow,
            scope="Movimientos registrados por curso de incorporación; excluye filiales de métricas por división; ventanas internacionales completas por año; auditoría solo alpha.8 en adelante.",
            courses=summaries,windows},new JsonSerializerOptions{WriteIndented=true});
        return File(Encoding.UTF8.GetBytes(payload),"application/json",$"mercados-{DateTime.UtcNow:yyyyMMdd-HHmmss}.json");
    }
    public async Task<IActionResult> OnGetDownloadAsync(Guid id,string format="json",CancellationToken ct=default)
    {
        var job=await db.SimulationJobs.AsNoTracking().SingleOrDefaultAsync(j=>j.Id==id,ct);if(job is null)return NotFound();
        if(format=="performance")
        {
            if(job.PerformanceJson is null)return NotFound();
            return File(Encoding.UTF8.GetBytes(job.PerformanceJson),"application/json",$"rendimiento-{id:N}.json");
        }
        if(format=="categories"&&job.Kind=="lab"&&job.Report is not null)
        {
            var report=JsonSerializer.Deserialize<LabReport>(job.Report)!;
            var sb=new StringBuilder("seed,year,division,clubs,players,matches,goals,overall,cash,debt,promotions,relegations,dissolutions\r\n");
            foreach(var r in report.Runs)foreach(var s in r.Seasons)foreach(var d in s.Categories??[])
                sb.AppendLine(string.Join(",",new object[]{r.Seed,s.Year,d.Division,d.Clubs,d.Players,d.Matches,d.Goals,d.Overall.ToString(CultureInfo.InvariantCulture),d.Cash,d.Debt,d.Promotions,d.Relegations,d.Dissolutions}));
            return File(Encoding.UTF8.GetBytes(sb.ToString()),"text/csv",$"categories-{id:N}.csv");
        }
        if(format=="csv"&&job.Kind=="lab"&&job.Report is not null)
        {
            var report=JsonSerializer.Deserialize<LabReport>(job.Report)!;
            var sb=new StringBuilder("seed,year,clubs,players,matches,goals,overall,cash,debt,vulnerable,intervention,retirements,transfers,loans,dissolutions,admissions,champions\r\n");
            foreach(var r in report.Runs)foreach(var s in r.Seasons)
                sb.AppendLine(string.Join(",",new object[]{r.Seed,s.Year,s.Clubs,s.Players,s.Matches,s.Goals,s.AverageOverall.ToString(CultureInfo.InvariantCulture),s.Cash,s.Debt,s.Vulnerable,s.Intervention,s.Retirements,s.Transfers,s.Loans,s.Dissolutions,s.Admissions,"\""+string.Join(" / ",s.Champions).Replace("\"","\"\"")+"\""}));
            return File(Encoding.UTF8.GetBytes(sb.ToString()),"text/csv",$"lab-{id:N}.csv");
        }
        var json=JsonSerializer.Serialize(new{config=JsonSerializer.Deserialize<JobOptions>(job.Config),job.Status,job.Phase,job.Done,job.Total,job.Error,job.Log,performance=job.PerformanceJson is null?(JsonElement?)null:JsonSerializer.Deserialize<JsonElement>(job.PerformanceJson),report=job.Report is null?(JsonElement?)null:JsonSerializer.Deserialize<JsonElement>(job.Report)},new JsonSerializerOptions{WriteIndented=true});
        return File(Encoding.UTF8.GetBytes(json),"application/json",$"{job.Kind}-{id:N}.json");
    }
}
