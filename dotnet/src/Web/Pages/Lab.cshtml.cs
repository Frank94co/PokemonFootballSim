using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Web.Pages;

public sealed class LabModel(PublicLabService lab,SiteAccess access):PageModel
{
    public PublicLabResult? Result {get;private set;}
    public string? Message {get;private set;}
    public int MaxSeasons=>PublicLabService.MaxSeasons;
    public int InitialYear=>PublicLabService.InitialYear;
    private string? Key=>Request.Cookies[PublicLabService.CookieName];
    public IActionResult OnGet()
    {
        if(!lab.Enabled)return NotFound();
        Result=lab.Read(Key);
        if(Key is not null&&Result is null)Message="El informe ya no está disponible. Puedes iniciar otro laboratorio.";
        return Page();
    }
    public IActionResult OnPostStart(string region,Gender gender,int seasons,int seed)
    {
        if(!lab.Enabled)return NotFound();
        if(!ModelState.IsValid){Response.StatusCode=400;Message="Configuración inválida.";return Page();}
        try
        {
            var key=lab.TryStart(new JobOptions(InitialYear,seed,region,gender,seasons,1),
                HttpContext.Connection.RemoteIpAddress?.ToString()??"unknown",out var error);
            if(key is null){Response.StatusCode=429;Message=error;Result=lab.Read(Key);return Page();}
            Response.Cookies.Append(PublicLabService.CookieName,key,new CookieOptions
            {
                HttpOnly=true,Secure=!access.AllowInsecureLoopback||Request.IsHttps,SameSite=SameSiteMode.Strict,
                Path="/Lab",MaxAge=TimeSpan.FromMinutes(18),IsEssential=true
            });
            return RedirectToPage();
        }
        catch(InvalidOperationException){Response.StatusCode=400;Message="Configuración fuera de los límites del laboratorio público.";return Page();}
    }
    public IActionResult OnGetDownload()
    {
        if(!lab.Enabled||lab.Read(Key)?.Report is not {} report)return NotFound();
        return File(JsonSerializer.SerializeToUtf8Bytes(report),"application/json","laboratorio.json");
    }
}
