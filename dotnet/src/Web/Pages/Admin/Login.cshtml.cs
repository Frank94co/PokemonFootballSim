using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.AspNetCore.RateLimiting;

namespace PokemonFootballSim.Web.Pages.Admin;

[AllowAnonymous]
[EnableRateLimiting("login")]
public sealed class LoginModel(SiteAccess access):PageModel
{
    [BindProperty] public string UserName {get;set;}="";
    [BindProperty] public string Password {get;set;}="";
    [BindProperty(SupportsGet=true)] public string? ReturnUrl {get;set;}
    public IActionResult OnGet()=>!access.Public||SiteAccess.IsAdmin(User)?RedirectToPage("/Fifp"):Page();
    public async Task<IActionResult> OnPostAsync()
    {
        if(!access.Public)return NotFound();
        if(!ModelState.IsValid||!access.Verify(UserName,Password))
        {
            ModelState.Clear();Password="";ModelState.AddModelError("","Credenciales incorrectas.");
            return Page();
        }
        await HttpContext.SignInAsync(SiteAccess.Scheme,access.Principal(SiteAccess.Scheme),new AuthenticationProperties{IsPersistent=false,AllowRefresh=false});
        return Url.IsLocalUrl(ReturnUrl)?LocalRedirect(ReturnUrl!):RedirectToPage("/Fifp");
    }
}
