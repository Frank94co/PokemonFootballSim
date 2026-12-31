using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Application;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;
public sealed class MatchModel(FootballDb db):PageModel
{
    public Fixture Fixture {get;private set;}=null!;
    public CourseTeam Home {get;private set;}=null!;
    public CourseTeam Away {get;private set;}=null!;
    public string Color {get;private set;}="#174a7c";
    public MatchReport? Report {get;private set;}
    public MatchNarrative? Chronicle {get;private set;}
    public async Task<IActionResult> OnGetAsync(Guid course,int sequence,CancellationToken ct)
    {
        var fixture=await db.Fixtures.AsNoTracking().SingleOrDefaultAsync(x=>x.CourseId==course&&x.Sequence==sequence,ct);
        if(fixture is null)return NotFound();
        Fixture=fixture;
        Home=await db.Teams.AsNoTracking().SingleAsync(x=>x.CourseId==course&&x.TeamId==fixture.HomeId,ct);
        Away=await db.Teams.AsNoTracking().SingleAsync(x=>x.CourseId==course&&x.TeamId==fixture.AwayId,ct);
        if(fixture.ReportJson is not null)Report=JsonSerializer.Deserialize<MatchReport>(fixture.ReportJson);
        string region=await db.Courses.AsNoTracking().Where(c=>c.Id==course).Select(c=>c.Region).SingleAsync(ct);
        Color=Catalog.Federations.FirstOrDefault(f=>f.Code==region)?.Color??"#174a7c";
        if(fixture.Played)
        {
            Chronicle=MatchNarrativeEngine.Domestic(fixture,Home,Away,Report,region);
        }
        return Page();
    }
}
