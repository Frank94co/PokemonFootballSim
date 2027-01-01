using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Infrastructure;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Web.Pages;
public sealed record PortalRegion(Federation Federation,CourseSummary? Men,CourseSummary? Women);
public sealed record PortalChampion(Guid CourseId,string TeamId,string Name,string Region,Gender Gender,int Year);
public sealed record PortalClub(Guid CourseId,string TeamId,string Name,string City,int Division,string Region,Gender Gender,int Year);
public sealed record PortalPlayer(Guid CourseId,string PlayerId,string Name,string Team,string Region,Gender Gender,int Year,Position Position);
public sealed partial class IndexModel(FootballDb db, CourseService service, ICourseStore store, Catalog catalog, SimulationGate gate) : PageModel
{
    private FootballDb ArchiveDb=>db;
    private IReadOnlyList<CourseSummary> AllCourses { get; set; } = [];
    public List<PortalRegion> PortalRegions {get;private set;}=[];
    public HashSet<Guid> ActivePortalCourses {get;private set;}=[];
    public List<PortalChampion> PortalChampions {get;private set;}=[];
    public int RegisteredCourses=>AllCourses.Count;
    public int CompletedCourses=>AllCourses.Count(c=>c.Status==CourseStatus.Completed);
    public int InternationalEditions {get;private set;}
    public string HistoryYears=>AllCourses.Count==0?"Sin cursos":AllCourses.Min(c=>c.Year)==AllCourses.Max(c=>c.Year)?AllCourses.Min(c=>c.Year).ToString():$"{AllCourses.Min(c=>c.Year)}–{AllCourses.Max(c=>c.Year)}";
    public bool SearchActive {get;private set;}
    public bool SearchPerformed {get;private set;}
    public string SearchTerm {get;private set;}="";
    public string SearchRegion {get;private set;}="";
    public string SearchBranch {get;private set;}="";
    public int? SearchYear {get;private set;}
    public int[] SearchYears=>AllCourses.Select(c=>c.Year).Distinct().OrderDescending().ToArray();
    public string? SearchError {get;private set;}
    public List<PortalClub> ClubHits {get;private set;}=[];
    public List<PortalPlayer> PlayerHits {get;private set;}=[];
    public bool MoreClubs {get;private set;}
    public bool MorePlayers {get;private set;}
    public static string RegionName(string code)=>Catalog.Federations.FirstOrDefault(f=>f.Code==code)?.Name??code;
    public static string BranchName(Gender gender)=>gender==Gender.M?"Masculina":"Femenina";
    public static string PositionName(Position position)=>position switch{Position.GK=>"Portería",Position.DEF=>"Defensa",Position.MID=>"Centrocampo",Position.FWD=>"Delantera",_=>position.ToString()};
    public IReadOnlyList<CourseSummary> Courses { get; private set; } = [];
    public Federation? Federation { get; private set; }
    public CourseSummary? Selected { get; private set; }
    public List<CourseTeam> Teams { get; private set; } = [];
    public List<Standing> Table { get; private set; } = [];
    public List<Fixture> Fixtures { get; private set; } = [];
    public int Division { get; private set; }
    public string Group { get; private set; } = "";
    public int Day { get; private set; }
    public int? LatestPlayedDay {get;private set;}
    public bool HistoricalDay {get;private set;}
    public bool FutureDay=>Division>0&&Day>(LatestPlayedDay??0);
    public string? HistoricalNotice {get;private set;}
    public int Revision {get;private set;}
    public int LeaguePlayed {get;private set;}
    public int LeagueTotal {get;private set;}
    public int CupPlayed {get;private set;}
    public int? NextLeagueDay {get;private set;}
    public int[] Divisions { get; private set; } = [];
    public string[] Groups { get; private set; } = [];
    public int[] Days { get; private set; } = [];
    public CourseSummary? Successor {get;private set;}
    public CourseSummary? Previous {get;private set;}
    public Dictionary<string,int> Destinations {get;private set;}=[];
    public Dictionary<string,List<TableMark>> Marks {get;private set;}=[];
    public int PlayoffCount {get;private set;}
    public int PendingPlayoffCount {get;private set;}
    public string? DomesticNotice {get;private set;}
    public string? InternationalNotice {get;private set;}
    public bool InternationalProvisional {get;private set;}
    public Dictionary<string,List<string>> PendingPlayoffs {get;private set;}=[];
    public string RowCode(string id)=>Marks.TryGetValue(id,out var a)?new[]{"down","playoff-down","up","playoff","winner","CL","IL","CO"}.FirstOrDefault(k=>a.Any(m=>m.Code==k))??"":"";

    public Dictionary<int,string> DayLabels {get;private set;}=[];
    public int? ReformPhase {get;private set;}
    public bool SuccessorConflict {get;private set;}
    public int Admitted {get;private set;}
    public Dictionary<string,string> International {get;private set;}=[];
    [TempData] public string? Message { get; set; }
    public Dictionary<string,CourseTeam> Club { get; private set; } = [];
    // Portal queries never select report or management payload columns.
    private async Task LoadPortalAsync(CancellationToken ct)
    {
        var latestReady=AllCourses.Where(c=>c.Status==CourseStatus.Ready&&!c.ArchiveOnly)
            .GroupBy(c=>new{c.Region,c.Gender}).Select(g=>g.OrderByDescending(c=>c.Year).First().Id).ToArray();
        ActivePortalCourses=latestReady.Length==0?[]:(await db.Courses.AsNoTracking()
            .Where(c=>latestReady.Contains(c.Id)&&c.Fixtures.Any(f=>f.HomeGoals!=null&&f.AwayGoals!=null))
            .Select(c=>c.Id).ToListAsync(ct)).ToHashSet();
        CourseSummary? Preferred(string region,Gender gender)=>AllCourses.Where(c=>c.Region==region&&c.Gender==gender)
            .OrderByDescending(c=>c.Status==CourseStatus.Completed||ActivePortalCourses.Contains(c.Id))
            .ThenByDescending(c=>c.Year).FirstOrDefault();
        PortalRegions=Catalog.Federations.Select(f=>new PortalRegion(f,Preferred(f.Code,Gender.M),Preferred(f.Code,Gender.F))).ToList();
        InternationalEditions=await db.FifpEditions.AsNoTracking().CountAsync(ct);
        var latest=AllCourses.Where(c=>c.Status==CourseStatus.Completed&&c.Region!="ALO")
            .GroupBy(c=>new{c.Region,c.Gender}).Select(g=>g.OrderByDescending(c=>c.Year).First()).ToArray();
        var ids=latest.Select(c=>c.Id).ToArray();
        if(ids.Length==0)return;
        var candidates=await (from r in db.Standings.AsNoTracking()
            join t in db.Teams.AsNoTracking() on new{r.CourseId,r.TeamId} equals new{t.CourseId,t.TeamId}
            where ids.Contains(r.CourseId)&&r.Division==1&&r.Rank==1&&r.Played>0
            select new{r.CourseId,r.TeamId,t.Name}).ToListAsync(ct);
        var lookup=latest.ToDictionary(c=>c.Id);
        // Multiple first-place groups may mean no single champion; don't infer one.
        var champions=candidates.GroupBy(c=>c.CourseId).Where(g=>g.Count()==1).Select(g=>g.Single())
            .Select(r=>new PortalChampion(r.CourseId,r.TeamId,r.Name,lookup[r.CourseId].Region,lookup[r.CourseId].Gender,lookup[r.CourseId].Year));
        PortalChampions=champions.GroupBy(c=>c.Gender).OrderBy(g=>g.Key)
            .SelectMany(g=>g.OrderByDescending(c=>c.Year).ThenBy(c=>c.Region).Take(3)).ToList();
    }
    private static string LiteralLike(string value)=>"%"+value.Replace("\\","\\\\").Replace("%","\\%").Replace("_","\\_")+"%";
    public async Task<IActionResult> OnGetSearchAsync(string? q,string? scope,string? branch,int? year,CancellationToken ct)
    {
        SearchActive=true;
        AllCourses=await store.List(ct);
        SearchTerm=(q??"").Trim();
        SearchRegion=scope??"";SearchBranch=branch??"";SearchYear=year;
        if(!ModelState.IsValid||SearchRegion.Length>0&&!Catalog.Federations.Any(f=>f.Code==SearchRegion)||
            SearchBranch is not ("" or "M" or "F")||year.HasValue&&!SearchYears.Contains(year.Value))
        {SearchError="Selecciona una región, rama y temporada válidas.";return Page();}
        if(SearchTerm.Length==0)return Page();
        if(SearchTerm.Length<2||SearchTerm.Length>60)
        {SearchError="Escribe entre 2 y 60 caracteres.";return Page();}
        SearchPerformed=true;
        var scopeCourses=AllCourses.Where(c=>(SearchRegion==""||c.Region==SearchRegion)&&
            (SearchBranch==""||c.Gender.ToString()==SearchBranch)&&(!year.HasValue||c.Year==year.Value));
        // Default: one recent snapshot per regional branch, never the entire historical player table.
        var ids=scopeCourses.GroupBy(c=>new{c.Region,c.Gender})
            .Select(g=>g.OrderByDescending(c=>c.Year).First().Id).ToArray();
        if(ids.Length==0)return Page();
        var pattern=LiteralLike(SearchTerm);
        var clubs=await (from t in db.Teams.AsNoTracking()
            join c in db.Courses.AsNoTracking() on t.CourseId equals c.Id
            where ids.Contains(t.CourseId)&&(EF.Functions.Like(t.Name,pattern,"\\")||EF.Functions.Like(t.City,pattern,"\\"))
            orderby t.Name,c.Region,c.Gender,t.TeamId
            select new PortalClub(c.Id,t.TeamId,t.Name,t.City,t.Division,c.Region,c.Gender,c.Year)).Take(41).ToListAsync(ct);
        var players=await (from p in db.Players.AsNoTracking()
            join c in db.Courses.AsNoTracking() on p.CourseId equals c.Id
            join t in db.Teams.AsNoTracking() on new{p.CourseId,p.TeamId} equals new{t.CourseId,t.TeamId}
            where ids.Contains(p.CourseId)&&(EF.Functions.Like(p.FirstName+" "+p.LastName,pattern,"\\")||
                EF.Functions.Like(p.LastName+" "+p.FirstName,pattern,"\\"))
            orderby p.LastName,p.FirstName,c.Region,c.Gender,p.Id
            select new PortalPlayer(c.Id,p.Id,p.FirstName+" "+p.LastName,t.Name,c.Region,c.Gender,c.Year,p.Position)).Take(41).ToListAsync(ct);
        MoreClubs=clubs.Count>40;MorePlayers=players.Count>40;
        ClubHits=clubs.Take(40).ToList();PlayerHits=players.Take(40).ToList();
        return Page();
    }
    public async Task OnGetAsync(Guid? course, string? region, int? division, string? group, int? day, Gender? gender, int? year, CancellationToken ct)
    {
        AllCourses = await store.List(ct);
        var requested=AllCourses.FirstOrDefault(x=>x.Id==course);
        var federation=Catalog.Federations.FirstOrDefault(f=>f.Code==(region??requested?.Region));
        Federation=federation;
        if(federation is null){await LoadPortalAsync(ct);return;}
        Courses=AllCourses.Where(c=>c.Region==federation.Code).ToArray();
        Selected=RegionalCourseSelector.Select(Courses,federation.Code,course,gender,year);
        if (Selected is null) return;
        var id = Selected.Id;
        if(Selected.Status!=CourseStatus.Completed)
        {
            Revision=await db.Courses.Where(c=>c.Id==id).Select(c=>c.Revision).SingleAsync(ct);
            var league=db.Fixtures.AsNoTracking().Where(f=>f.CourseId==id&&f.Stage=="Liga"&&f.Division>0);
            var progress=await league.GroupBy(f=>f.CourseId).Select(g=>new{
                Total=g.Count(),Played=g.Count(f=>f.HomeGoals!=null&&f.AwayGoals!=null),
                Next=g.Min(f=>f.HomeGoals==null||f.AwayGoals==null?(int?)f.Matchday:null)}).SingleOrDefaultAsync(ct);
            LeagueTotal=progress?.Total??0;LeaguePlayed=progress?.Played??0;NextLeagueDay=progress?.Next;
            CupPlayed=await db.Fixtures.CountAsync(f=>f.CourseId==id&&f.Division==0&&f.HomeGoals!=null&&f.AwayGoals!=null,ct);
        }
        Teams = await db.Teams.AsNoTracking().Where(x=>x.CourseId==id).ToListAsync(ct);
        Club = Teams.ToDictionary(x=>x.TeamId);
        if(Selected.Region=="JHT"&&Selected.Gender==Gender.M){try{ReformPhase=JohtoRules.Phase(Teams);}catch(InvalidOperationException) when(Selected.ArchiveOnly){}}
        Successor=Courses.FirstOrDefault(x=>x.PreviousCourseId==id);
        Previous=Courses.FirstOrDefault(x=>x.Id==Selected.PreviousCourseId);
        SuccessorConflict=Successor is null&&Courses.Any(x=>x.Region==Selected.Region&&x.Gender==Selected.Gender&&x.Year==Selected.Year+1);
        if(Successor is not null)
        {
            Destinations=await db.Teams.AsNoTracking().Where(x=>x.CourseId==Successor.Id).ToDictionaryAsync(x=>x.TeamId,x=>x.Division,ct);
            Admitted=Destinations.Keys.Count(k=>!Club.ContainsKey(k));
        }
        var playedPlayoffs=await db.Fixtures.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==-1)
            .Select(x=>new Fixture{CourseId=x.CourseId,Sequence=x.Sequence,Division=x.Division,Group=x.Group,Matchday=x.Matchday,Stage=x.Stage,HomeId=x.HomeId,AwayId=x.AwayId}).ToListAsync(ct);
        PlayoffCount=playedPlayoffs.Count;
        Divisions = Teams.Select(x=>x.Division).Distinct().Order().ToArray();
        if(await db.Fixtures.AnyAsync(x=>x.CourseId==id&&x.Division==0,ct))Divisions=[..Divisions,0];
        if(playedPlayoffs.Count>0)Divisions=[..Divisions,-1];
        Division = division.HasValue && Divisions.Contains(division.Value)?division.Value:Divisions[0];
        Groups = Division<=0?await db.Fixtures.Where(x=>x.CourseId==id&&x.Division==Division).Select(x=>x.Group).Distinct().Order().ToArrayAsync(ct):Teams.Where(x=>x.Division==Division).Select(x=>x.Group).Distinct().OrderBy(g=>int.TryParse(g,out int n)?n:0).ThenBy(g=>g).ToArray();
        Group = group is not null&&Groups.Contains(group)?group:Groups[0];
        var matches=db.Fixtures.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==Division&&x.Group==Group);
        // A single small round summary provides both navigation and the latest score.
        var rounds=await matches.GroupBy(f=>f.Matchday).Select(g=>new{
            Day=g.Key,Played=g.Count(f=>f.HomeGoals!=null&&f.AwayGoals!=null)}).OrderBy(r=>r.Day).ToListAsync(ct);
        Days=rounds.Select(r=>r.Day).ToArray();
        LatestPlayedDay=rounds.Where(r=>r.Played>0).Select(r=>(int?)r.Day).LastOrDefault();
        if(Division<=0)
        {
            var labels=await matches.Select(x=>new{x.Matchday,x.Stage}).Distinct().ToListAsync(ct);
            DayLabels=labels.GroupBy(x=>x.Matchday).ToDictionary(g=>g.Key,g=>g.OrderBy(x=>x.Stage).First().Stage.Replace(" · Ida",""));
        }
        if(Division==-1){Days=[0,..Days];DayLabels[0]="Todos los playoffs";}
        Day=day.HasValue&&Days.Contains(day.Value)?day.Value:Division>0?LatestPlayedDay??Days.FirstOrDefault():Division==-1?0:LatestPlayedDay??Days.FirstOrDefault();
        HistoricalDay=Division>0&&LatestPlayedDay.HasValue&&Day<LatestPlayedDay.Value;
        if(Division>0)
        {
            var groupRows=await db.Standings.AsNoTracking().Where(x=>x.CourseId==id&&x.Division==Division&&x.Group==Group)
                .OrderBy(x=>x.Rank).ThenBy(x=>x.TeamId).ToListAsync(ct);
            if(HistoricalDay)
            {
                // At most the selected group's scores; no historical report blobs.
                var scores=await matches.Where(f=>f.Stage=="Liga"&&f.HomeGoals!=null&&f.AwayGoals!=null)
                    .Select(f=>new Fixture{Division=f.Division,Group=f.Group,Matchday=f.Matchday,Stage=f.Stage,
                        HomeId=f.HomeId,AwayId=f.AwayId,HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals}).ToListAsync(ct);
                Table=LeagueTable.AtMatchday(groupRows,scores,Day).ToList();
                var check=LeagueTable.AtMatchday(groupRows,scores,int.MaxValue).ToDictionary(r=>r.TeamId);
                if(groupRows.Any(r=>!check.TryGetValue(r.TeamId,out var q)||q.Played!=r.Played||q.Points!=r.Points||q.GoalsFor!=r.GoalsFor||q.GoalsAgainst!=r.GoalsAgainst))
                    HistoricalNotice="Reconstrucción con los marcadores conservados. El archivo no reproduce exactamente la tabla oficial actual (pueden faltar partidos o ajustes de puntos).";
                DomesticNotice="Clasificación al cierre de la jornada seleccionada. No se muestran los movimientos ni las plazas confirmados después.";
                Marks=TableConventions.Domestic(new Course{Id=id,Region=Selected.Region,Gender=Selected.Gender,Teams=Teams,Table=Table},null,[],true);
            }
            else
            {
                Table=groupRows;
                var snapshot=new Course{Id=id,Region=Selected.Region,Gender=Selected.Gender,Year=Selected.Year,Seed=Selected.Seed,Status=Selected.Status,Teams=Teams,
                    Table=(SiteAccess.IsAdmin(User)&&Selected.Status==CourseStatus.Completed&&Successor is null&&!Selected.ArchiveOnly&&playedPlayoffs.Count==0)
                        ?await db.Standings.AsNoTracking().Where(x=>x.CourseId==id).ToListAsync(ct)
                        :groupRows};
                if(Selected.Status==CourseStatus.Completed)snapshot.Fixtures=await QualificationFixtures([id],ct);
                IReadOnlyDictionary<string,int>? projected=Successor is null?null:Destinations;
                IReadOnlyList<Fixture> displayPlayoffs=playedPlayoffs;
                bool provisional=false;
                HashSet<string>? uncertain=null;
                if(SiteAccess.IsAdmin(User)&&!Selected.ArchiveOnly&&Successor is null&&playedPlayoffs.Count==0&&Selected.Status==CourseStatus.Completed)
                {
                    try
                    {
                        var plan=TableConventions.Project(snapshot,catalog,ct);
                        projected=plan.Destinations;uncertain=plan.Uncertain;
                        displayPlayoffs=plan.Playoffs;provisional=true;
                        PendingPlayoffs=plan.Playoffs.GroupBy(f=>f.Stage.Split(" · ")[0])
                            .ToDictionary(g=>g.Key,g=>g.SelectMany(f=>new[]{f.HomeId,f.AwayId}).Distinct().ToList());
                        PendingPlayoffCount=PendingPlayoffs.Values.SelectMany(x=>x).Distinct().Count();
                        DomesticNotice="Previsión reglamentaria: los playoffs y los ajustes por filiales se confirman al preparar el curso siguiente.";
                    }
                    catch(InvalidOperationException){DomesticNotice="No se pudo calcular la previsión de movimientos de este curso. Los resultados guardados no se modificaron.";}
                }
                else if(Selected.ArchiveOnly)DomesticNotice="Curso histórico importado: solo se muestran los movimientos conservados en el historial.";
                else if(Selected.Status==CourseStatus.Completed&&Successor is null&&playedPlayoffs.Count==0&&!SiteAccess.IsAdmin(User))DomesticNotice="La previsión de movimientos se confirma al preparar el siguiente curso.";
                else if(Selected.Status!=CourseStatus.Completed)DomesticNotice="Las zonas se calculan al finalizar la liga. Todavía no hay posiciones deportivas confirmadas.";
                Marks=TableConventions.Domestic(snapshot,projected,displayPlayoffs,provisional,uncertain);
                if(Selected.Status==CourseStatus.Completed)await AddInternational(snapshot,ct);
            }
        }
        Fixtures=await matches.Where(x=>(Division==-1&&Day==0)||x.Matchday==Day).OrderBy(x=>x.Sequence).Select(x=>new Fixture{CourseId=x.CourseId,Sequence=x.Sequence,Division=x.Division,Group=x.Group,Matchday=x.Matchday,Stage=x.Stage,HomeId=x.HomeId,AwayId=x.AwayId,HomeGoals=x.HomeGoals,AwayGoals=x.AwayGoals,HomePenalties=x.HomePenalties,AwayPenalties=x.AwayPenalties}).ToListAsync(ct);

    }
    private Task<List<Fixture>> QualificationFixtures(Guid[] ids,CancellationToken ct)=>db.Fixtures.AsNoTracking()
        .Where(f=>ids.Contains(f.CourseId)&&f.Division==0&&(f.Stage=="Final"||(f.Group=="Campeonato de Alola"&&f.Stage=="Semifinales")))
        .Select(f=>new Fixture{CourseId=f.CourseId,Sequence=f.Sequence,Division=f.Division,Group=f.Group,Stage=f.Stage,HomeId=f.HomeId,AwayId=f.AwayId,
            HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties}).ToListAsync(ct);

    private async Task AddInternational(Course snapshot,CancellationToken ct)
    {
        var edition=await db.FifpEditions.AsNoTracking().SingleOrDefaultAsync(e=>e.Kind=="clubs"&&e.Gender==snapshot.Gender&&e.Year==snapshot.Year+1,ct);
        IEnumerable<(InternationalTeam Team,string Key)> entries;
        if(edition is not null)
        {
            var value=FifpService.Decode(edition);
            if(value.DomesticCourses.GetValueOrDefault(snapshot.Region)!=snapshot.Id)
            {InternationalNotice="La edición FIFP archivada corresponde a otro curso doméstico; no se imputan sus plazas a esta tabla.";return;}
            entries=value.Tournaments.Where(t=>InternationalEngine.Keys(snapshot.Gender).Contains(t.Key)).SelectMany(kv=>kv.Value.Entrants.Select(t=>(t,kv.Key)));
            InternationalNotice=$"Plazas confirmadas · edición FIFP {snapshot.Year+1}.";
        }
        else
        {
            if(!SiteAccess.IsAdmin(User)){InternationalNotice="Las plazas FIFP se mostrarán cuando se archive la edición.";return;}
            if(snapshot.ArchiveOnly||Selected?.ArchiveOnly==true){InternationalNotice="Historial Python: no se proyectan plazas nuevas sin una edición archivada.";return;}
            try
            {
                // Only the projection (not an already archived FIFP edition) needs other groups.
                if(snapshot.Table.Count(r=>r.Division==1)!=snapshot.Teams.Count(t=>t.Division==1))
                    snapshot.Table=await db.Standings.AsNoTracking().Where(r=>r.CourseId==snapshot.Id&&r.Division==1).ToListAsync(ct);
                var domestic=new Dictionary<string,DomesticQualification>{{snapshot.Region,FifpService.Qualification(snapshot,projection:true)}};
                var others=AllCourses.Where(c=>c.Id!=snapshot.Id&&c.Gender==snapshot.Gender&&c.Year==snapshot.Year&&c.Status==CourseStatus.Completed&&!c.ArchiveOnly).ToArray();
                var ids=others.Select(c=>c.Id).ToArray();
                var teams=await db.Teams.AsNoTracking().Where(t=>ids.Contains(t.CourseId)).ToListAsync(ct);
                var rows=await db.Standings.AsNoTracking().Where(t=>ids.Contains(t.CourseId)&&t.Division==1).ToListAsync(ct);
                var finals=await QualificationFixtures(ids,ct);
                var byTeam=teams.ToLookup(t=>t.CourseId);var byRow=rows.ToLookup(t=>t.CourseId);var byFinal=finals.ToLookup(t=>t.CourseId);
                foreach(var c in others)
                {
                    try {domestic[c.Region]=FifpService.Qualification(new Course{Id=c.Id,Region=c.Region,Year=c.Year,Gender=c.Gender,Status=c.Status,
                        Teams=byTeam[c.Id].ToList(),Table=byRow[c.Id].ToList(),Fixtures=byFinal[c.Id].ToList()},projection:true);}
                    catch(InvalidOperationException){/* Old courses without a completed cup cannot qualify yet. */}
                }
                var history=(await db.FifpEditions.AsNoTracking().Where(e=>e.Kind=="clubs"&&e.Gender==snapshot.Gender&&e.Year<snapshot.Year+1).OrderByDescending(e=>e.Year).Take(5).ToListAsync(ct)).Select(FifpService.Decode).ToArray();
                var plan=InternationalEngine.ProjectClubs(snapshot.Gender,snapshot.Year+1,domestic,history);
                entries=plan.Entrants.SelectMany(kv=>kv.Value.Select(t=>(t,kv.Key)));
                InternationalProvisional=true;
                InternationalNotice=$"Proyección FIFP {snapshot.Year+1} · {domestic.Count}/{InternationalEngine.Regions.Length} federaciones con resultados válidos. Las plazas pueden variar hasta registrar la edición.";
            }
            catch(InvalidOperationException){InternationalNotice="No hay proyección FIFP disponible: faltan resultados válidos de copa o plazas suficientes.";return;}
        }
        foreach(var (t,key) in entries.Where(x=>x.Team.Region==snapshot.Region))
        {
            International[t.Id]=key;
            if(!Marks.TryGetValue(t.Id,out var marks))Marks[t.Id]=marks=[];
            marks.Add(new(key,key,InternationalProvisional,Detail:t.Qualification));
        }
    }
    private Task<bool> GlobalActive(CancellationToken ct)=>db.SimulationJobs.AnyAsync(j=>j.Status=="queued"||j.Status=="running",ct);
    public async Task<IActionResult> OnPostInitializeAsync(string region,Gender gender,int year,int seed,CancellationToken ct)
    {
        using var lease=gate.TryEnter();
        if(lease is null){Message="Otra operación de simulación está activa.";return RedirectToPage(new{region});}
        if(await GlobalActive(ct)){Message="Hay una ejecución en cola o activa.";return RedirectToPage(new{region});}
        if(!ModelState.IsValid || !Enum.IsDefined(gender)) { Message="Parámetros incorrectos."; return RedirectToPage(new{region}); }
        try { var course=await service.Initialize(region,gender,year,seed,ct); return RedirectToPage(new{course=course.Id}); }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or DbUpdateException)
        { Message="No se pudo crear el curso: "+ex.Message; return RedirectToPage(new{region}); }
    }
    public async Task<IActionResult> OnPostAdvanceAsync(Guid course,CancellationToken ct)
    {
        using var lease=gate.TryEnter();
        if(lease is null){Message="Otra operación de simulación está activa.";return RedirectToPage(new{course});}
        if(await GlobalActive(ct)){Message="Hay una ejecución en cola o activa.";return RedirectToPage(new{course});}
        try
        {
            var next=await service.Advance(course,ct);
            Message=$"Temporada {next.Year} preparada. Resultados anteriores conservados.";
            return RedirectToPage(new{course=next.Id});
        }
        catch(Exception ex) when(ex is InvalidOperationException or KeyNotFoundException or DbUpdateException)
        { Message="No se pudo cerrar el curso: "+ex.Message;return RedirectToPage(new{course}); }
    }
    public async Task<IActionResult> OnPostStepAsync(Guid course,int? revision,int division,string? group,CancellationToken ct)
    {
        using var lease=gate.TryEnter();
        if(lease is null){Message="Otra operación de simulación está activa.";return RedirectToPage(new{course});}
        if(await GlobalActive(ct)){Message="Hay una ejecución en cola o activa.";return RedirectToPage(new{course});}
        if(!ModelState.IsValid||!revision.HasValue){Message="Actualiza el formulario antes de simular.";return RedirectToPage(new{course});}
        try
        {
            var result=await service.Step(course,revision.Value,ct);
            Message=$"{result.Played} partidos guardados. "+(result.Completed?"Curso finalizado.":"El resto del curso permanece pendiente.");
            if(result.Division==0)return RedirectToPage(new{course,division=0,group=result.Group,day=result.Matchday});
            return RedirectToPage(new{course,division=division>0?division:result.Division,group,day=result.Matchday});
        }
        catch(DbUpdateConcurrencyException){Message="El curso ya se ha actualizado en otra sesión.";}
        catch(Exception ex) when(ex is InvalidOperationException or KeyNotFoundException){Message=ex.Message;}
        return RedirectToPage(new{course,division,group});
    }
    public async Task<IActionResult> OnPostSimulateAsync(Guid course,CancellationToken ct)
    {
        using var lease=gate.TryEnter();
        if(lease is null){Message="Otra operación de simulación está activa.";return RedirectToPage(new{course});}
        if(await GlobalActive(ct)){Message="Hay una ejecución en cola o activa.";return RedirectToPage(new{course});}
        try { await service.Run(course,ct); Message="Simulación finalizada."; }
        catch(DbUpdateConcurrencyException) { Message="El curso ya se ha actualizado en otra sesión."; }
        catch(KeyNotFoundException) { Message="Curso no encontrado."; }
        return RedirectToPage(new{course});
    }
}
