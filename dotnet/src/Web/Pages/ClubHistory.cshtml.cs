using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;
using PokemonFootballSim.Infrastructure;

namespace PokemonFootballSim.Web.Pages;
public sealed record ClubSeason(Guid CourseId,int Year,int Division,string Group,int Rank,int Played,int Won,int Drawn,int Lost,int Points,string Movement);
public sealed record ClubInternational(Guid EditionId,int Year,string Tournament,string Result,int Played,int GoalsFor,int GoalsAgainst);
public sealed record ClubProfileLink(Guid CourseId,string Id,string Name,Gender Gender,int Division,string Label);
public sealed record ClubTrophy(Guid CourseId,int Year,string Competition,int? Sequence=null);
public sealed record ClubFinance(int SnapshotYear,int? SettledYear,long? Balance,long? Debt,string? Status,int? Founded,string? Owner,int? Academy,long? Income,long? Expenses,long? Result);
public sealed record ClubLife(int Year,string Kind,string Description,ClubProfileLink? Related);
public sealed class ClubHistoryModel(FootballDb db,Catalog catalog):PageModel
{
    public Guid CourseId {get;private set;}
    public string Club {get;private set;}="";
    public string Name {get;private set;}="";
    public string City {get;private set;}="";
    public string Region {get;private set;}="";
    public Gender Gender {get;private set;}
    public int Year {get;private set;}
    public int Division {get;private set;}
    public string Color {get;private set;}="#174a7c";
    public string View {get;private set;}="profile";
    public string? Stadium {get;private set;}
    public string? History {get;private set;}
    public string? Institution {get;private set;}
    public CatalogIdentity? Identity {get;private set;}
    public List<ClubSeason> Seasons {get;}=[];
    public List<ClubInternational> Entries {get;}=[];
    public List<ClubProfileLink> Sections {get;}=[];
    public List<ClubProfileLink> Rivals {get;}=[];
    public List<ClubProfileLink> Neighbours {get;}=[];
    public List<ClubTrophy> Trophies {get;}=[];
    public List<ClubFinance> Finances {get;}=[];
    public List<ClubLife> Lifecycle {get;}=[];
    public List<Player> Squad {get;}=[];
    public bool FinanceTruncated {get;private set;}
    // Rivalries explicitly supplied by the project author. No automatic rivalry
    // assignments based on geographic proximity, club names or league standings.
    private static readonly (string Label,string[] Ids)[] JohtoRivalries=[
        ("Clásicos de los tres grandes",["JHT-D1-G01-01","JHT-D1-G01-02","JHT-D1-G01-04"]),
        ("Derbi de Trigal",["JHT-D1-G01-01","JHT-D3-G02-08"]),
        ("Derbi de Malva",["JHT-D1-G01-09","JHT-D1-G01-10"]),
        ("Rivalidad de los legendarios de Iris",["JHT-D1-G01-08","JHT-D4-G03-04","JHT-D2-G01-09","JHT-D5-G02-07","JHT-D3-G01-03"])
    ];
    public async Task<IActionResult> OnGetAsync(Guid course,string club,string? view,CancellationToken ct)
    {
        CourseId=course;Club=club;
        View=view is "finance" or "international" or "squad"?view:"profile";
        var origin=await db.Courses.AsNoTracking().Where(c=>c.Id==course).Select(c=>new{c.Region,c.Gender,c.Year,c.Status}).SingleOrDefaultAsync(ct);
        if(origin is null)return NotFound();
        var team=await db.Teams.AsNoTracking().SingleOrDefaultAsync(t=>t.CourseId==course&&t.TeamId==club,ct);
        if(team is null)return NotFound();
        Name=team.Name;City=team.City;Region=origin.Region;Gender=origin.Gender;Year=origin.Year;Division=team.Division;
        Color=Catalog.Federations.FirstOrDefault(f=>f.Code==origin.Region)?.Color??"#174a7c";
        var info=catalog.Load(origin.Region).FirstOrDefault(t=>t.Id==club&&t.Gender==origin.Gender);
        Stadium=info?.Stadium;History=info?.History;Institution=info?.InstitutionName;Identity=info?.Identity;
        var snapshots=await (from t in db.Teams.AsNoTracking()
            join c in db.Courses.AsNoTracking() on t.CourseId equals c.Id
            where t.TeamId==club&&c.Region==origin.Region&&c.Gender==origin.Gender
            orderby c.Year descending
            select new{c.Id,c.Year,c.PreviousCourseId,t.Division,t.Group,c.Status}).ToListAsync(ct);
        var ids=snapshots.Select(s=>s.Id).ToArray();
        if(View=="squad")
        {
            Squad.AddRange(await db.Players.AsNoTracking().Where(p=>p.CourseId==course&&p.TeamId==club).OrderBy(p=>p.Position).ThenBy(p=>p.Number).ToListAsync(ct));
            return Page();
        }
        if(View=="international")
        {
            // Only this tab opens international payloads; one edition at a time.
            await foreach(var edition in db.FifpEditions.AsNoTracking().Where(e=>e.Kind=="clubs"&&e.Gender==origin.Gender).OrderByDescending(e=>e.Year).AsAsyncEnumerable().WithCancellation(ct))
            {
                var value=JsonSerializer.Deserialize<ClubEditionProjection>(edition.Payload);
                if(value is null)continue;
                foreach(var (key,t) in value.Tournaments.Where(x=>x.Value.Entrants.Any(e=>e.Id==club&&e.Region==origin.Region)))
                {
                    var games=t.Matches.Where(m=>m.HomeId==club||m.AwayId==club).ToArray();
                    string result=t.Champion==club?"Campeón":t.RunnerUp==club?"Subcampeón":games.LastOrDefault()?.Stage??"Participante";
                    Entries.Add(new(edition.Id,edition.Year,key,result,games.Length,games.Sum(m=>m.HomeId==club?m.HomeGoals:m.AwayGoals),games.Sum(m=>m.HomeId==club?m.AwayGoals:m.HomeGoals)));
                }
            }
            return Page();
        }
        if(View=="finance")
        {
            // Include the successor even when the club itself was dissolved.
            var available=await db.Courses.AsNoTracking().Where(c=>c.Region==Region&&c.Gender==Gender&&
                (ids.Contains(c.Id)||c.PreviousCourseId.HasValue&&ids.Contains(c.PreviousCourseId.Value)))
                .OrderByDescending(c=>c.Year).Select(c=>new{c.Id,c.Year}).ToListAsync(ct);
            FinanceTruncated=available.Count>12;
            foreach(var item in available.Take(12))
            {
                var json=await db.Courses.AsNoTracking().Where(c=>c.Id==item.Id).Select(c=>c.ManagementJson).SingleAsync(ct);
                if(json is null)continue;
                var state=ManagementEngine.Read(new Course{ManagementJson=json});
                state.Funds.TryGetValue(club,out var fund);
                state.Accounts.TryGetValue(club,out var account);
                if(fund is not null||account is not null)
                    Finances.Add(new(item.Year,state.SettledYear,fund?.Balance,fund?.Debt,fund?.Status,fund?.Founded>0?fund.Founded:null,fund?.OwnerName,fund?.AcademyLevel,account?.Income,account?.Expenses,account?.Result));
                foreach(var e in state.Events.Where(e=>e.TeamId==club||e.SuccessorId==club))
                {
                    string? related=e.TeamId==club?e.SuccessorId:e.TeamId;
                    ClubProfileLink? link=null;
                    if(related is not null)
                    {
                        link=await (from t in db.Teams.AsNoTracking() join c in db.Courses.AsNoTracking() on t.CourseId equals c.Id
                            where t.TeamId==related&&c.Region==Region&&c.Gender==Gender
                            orderby c.Year descending select new ClubProfileLink(c.Id,t.TeamId,t.Name,c.Gender,t.Division,"Entidad relacionada")).FirstOrDefaultAsync(ct);
                    }
                    Lifecycle.Add(new(item.Year,e.Kind,e.Description,link));
                }
            }
            return Page();
        }
        var rows=await db.Standings.AsNoTracking().Where(r=>ids.Contains(r.CourseId)&&r.TeamId==club).ToDictionaryAsync(r=>r.CourseId,ct);
        foreach(var s in snapshots)
        {
            var row=rows.GetValueOrDefault(s.Id);
            var next=snapshots.FirstOrDefault(n=>n.PreviousCourseId==s.Id);
            string movement=next is null?"—":next.Division<s.Division?"Ascenso":next.Division>s.Division?"Descenso":"Permanencia";
            Seasons.Add(new(s.Id,s.Year,s.Division,s.Group,row?.Rank??0,row?.Played??0,row?.Won??0,row?.Drawn??0,row?.Lost??0,row?.Points??0,movement));
            if(s.Status==CourseStatus.Completed&&row is {Rank:1,Played:>0})
                Trophies.Add(new(s.Id,s.Year,$"D{s.Division} · Primer puesto de {s.Group}"));
        }
        var completed=snapshots.Where(s=>s.Status==CourseStatus.Completed).ToDictionary(s=>s.Id,s=>s.Year);
        var closedIds=completed.Keys.ToArray();
        // Check all final rows in the group, not just those involving the club.
        var finals=await db.Fixtures.AsNoTracking().Where(f=>closedIds.Contains(f.CourseId)&&f.Division==0&&f.Stage=="Final"&&f.HomeGoals!=null&&f.AwayGoals!=null)
            .Select(f=>new Fixture{CourseId=f.CourseId,Sequence=f.Sequence,Group=f.Group,HomeId=f.HomeId,AwayId=f.AwayId,HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties}).ToListAsync(ct);
        foreach(var g in finals.GroupBy(f=>(f.CourseId,f.Group)).Where(g=>g.Count()==1))
        {
            var f=g.Single();if(SportArchive.FinalWinner(f)==club)Trophies.Add(new(f.CourseId,completed[f.CourseId],f.Group,f.Sequence));
        }
        var local=await (from t in db.Teams.AsNoTracking() join c in db.Courses.AsNoTracking() on t.CourseId equals c.Id
            where c.Region==Region&&c.Year==Year&&(t.InstitutionId==team.InstitutionId||t.CourseId==course&&t.City==team.City)&&!(t.CourseId==course&&t.TeamId==club)
            select new{c.Id,t.TeamId,t.Name,c.Gender,t.Division,t.InstitutionId,t.ParentId}).ToListAsync(ct);
        Sections.AddRange(local.Where(t=>!string.IsNullOrEmpty(team.InstitutionId)&&t.InstitutionId==team.InstitutionId)
            .Select(t=>new ClubProfileLink(t.Id,t.TeamId,t.Name,t.Gender,t.Division,t.ParentId is null?"Sección":"Filial")).OrderBy(t=>t.Gender).ThenBy(t=>t.Division));
        Neighbours.AddRange(local.Where(t=>t.Id==course&&t.InstitutionId!=team.InstitutionId&&!string.IsNullOrWhiteSpace(team.City))
            .Select(t=>new ClubProfileLink(t.Id,t.TeamId,t.Name,t.Gender,t.Division,"Misma ciudad")).OrderBy(t=>t.Division).ThenBy(t=>t.Name).Take(12));
        if(Region=="JHT"&&Gender==PokemonFootballSim.Domain.Gender.M)
        {
            var rivalries=JohtoRivalries.Where(r=>r.Ids.Contains(club)).ToArray();
            var rivalIds=rivalries.SelectMany(r=>r.Ids).Where(id=>id!=club).Distinct().ToArray();
            var rivals=await db.Teams.AsNoTracking().Where(t=>t.CourseId==course&&rivalIds.Contains(t.TeamId)).Select(t=>new{t.TeamId,t.Name,t.Division}).ToListAsync(ct);
            foreach(var r in rivalries)
                foreach(var t in rivals.Where(t=>r.Ids.Contains(t.TeamId)))Rivals.Add(new(course,t.TeamId,t.Name,Gender,t.Division,r.Label));
        }
        return Page();
    }
}

// A smaller read model skips every report and squad when summarizing a club.
public sealed class ClubEditionProjection
{
    public Dictionary<string,ClubTournamentProjection> Tournaments {get;set;}=[];
}
public sealed class ClubTournamentProjection
{
    public ArchiveEntrant[] Entrants {get;set;}=[];
    public string Champion {get;set;}="";
    public string? RunnerUp {get;set;}
    public List<ClubMatchProjection> Matches {get;set;}=[];
}
public sealed record ClubMatchProjection(string HomeId,string AwayId,int HomeGoals,int AwayGoals,string Stage);
