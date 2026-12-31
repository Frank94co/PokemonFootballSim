using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;

namespace PokemonFootballSim.Web.Pages.Admin;
[Authorize(Policy=SiteAccess.AdminPolicy)]
public sealed class LogoutModel:PageModel
{
    public IActionResult OnGet()=>RedirectToPage("/Fifp");
    public async Task<IActionResult> OnPostAsync()
    {
        await HttpContext.SignOutAsync(SiteAccess.Scheme);
        return RedirectToPage("/Index");
    }
}
