using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Core.Infrastructure;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.AspNetCore.Mvc.Routing;

namespace PokemonFootballSim.Web;

// Only login's rejected antiforgery POST gets a fresh GET. Other rejected
// mutations retain their 400 response; the login handler never runs on failure.
public sealed class LoginAntiforgeryRecovery : IAlwaysRunResultFilter
{
    public void OnResultExecuting(ResultExecutingContext context)
    {
        var http = context.HttpContext;
        if (context.Result is not IAntiforgeryValidationFailedResult ||
            !HttpMethods.IsPost(http.Request.Method) ||
            !string.Equals(http.Request.Path.Value, "/Admin/Login", StringComparison.OrdinalIgnoreCase))
            return;

        var urlHelper = http.RequestServices.GetRequiredService<IUrlHelperFactory>().GetUrlHelper(context);
        var returnUrl = http.Request.Query["ReturnUrl"].ToString();
        var query = QueryString.Create("sessionChanged", "1");
        if (urlHelper.IsLocalUrl(returnUrl))
            query = query.Add("ReturnUrl", returnUrl);
        http.Response.Headers["Cache-Control"] = "no-store";
        http.Response.Headers["Location"] = "/Admin/Login" + query.ToUriComponent();
        context.Result = new StatusCodeResult(StatusCodes.Status303SeeOther);
    }

    public void OnResultExecuted(ResultExecutedContext context) { }
}
