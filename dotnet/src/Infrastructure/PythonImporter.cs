using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Infrastructure;

/// <summary>One-way SQLite migration. A consistent raw snapshot remains alongside the new database.</summary>
public static class PythonImporter
{
    private sealed class Row(Dictionary<string,object?> data)
    {
        public string? S(string k)=>data.TryGetValue(k,out var v)&&v is not null?Convert.ToString(v,CultureInfo.InvariantCulture):null;
        public long? N(string k)=>data.TryGetValue(k,out var v)&&v is not null?Convert.ToInt64(v,CultureInfo.InvariantCulture):null;
        public long L(string k,long fallback=0)=>N(k)??fallback;
        public int I(string k,int fallback=0)=>checked((int)L(k,fallback));
        public double D(string k,double fallback=0)=>data.TryGetValue(k,out var v)&&v is not null?Convert.ToDouble(v,CultureInfo.InvariantCulture):fallback;
        public bool B(string k)=>L(k)!=0;
        public long Id=>L("id");
    }
    private sealed class Source(SqliteConnection db)
    {
        public List<Row> Read(string sql,params (string,object)[] args)
        {
            using var cmd=db.CreateCommand();cmd.CommandText=sql;
            foreach(var (k,v) in args)cmd.Parameters.AddWithValue(k,v);
            using var r=cmd.ExecuteReader();var rows=new List<Row>();
            while(r.Read()){var d=new Dictionary<string,object?>(StringComparer.OrdinalIgnoreCase);for(int i=0;i<r.FieldCount;i++)d[r.GetName(i)]=r.IsDBNull(i)?null:r.GetValue(i);rows.Add(new(d));}
            return rows;
        }
        public bool Has(string table)=>Read("SELECT name FROM sqlite_master WHERE type='table' AND name=$name",("$name",table)).Count!=0;
        public List<Row> All(string table)=>Has(table)?Read("SELECT * FROM "+table):[];
        public List<Row> For(string table,string field,long id)=>Has(table)?Read($"SELECT * FROM {table} WHERE {field}=$id",("$id",id)):[];
    }
    private sealed record SeasonInfo(Row Row,Row Comp,string Region,Gender Gender,int Year)
    {
        public bool League=>Comp.S("type")?.Equals("LEAGUE",StringComparison.OrdinalIgnoreCase)==true;
    }
    public sealed record ImportedCourse(string Region,string Gender,int Year,int Teams,int Matches,int Played,int Players,bool ArchiveOnly,string Note);
    public sealed record MigrationReport(int Courses,int Teams,int Matches,int Players,int InternationalEditions,IReadOnlyList<ImportedCourse> Detail,string[] Warnings);
    private static Guid Stable(string kind,string key)=>new(SHA256.HashData(Encoding.UTF8.GetBytes("PythonFootballSim:"+kind+":"+key))[..16]);
    private static Gender GenderOf(string? s)=>s=="F"?Gender.F:s=="M"?Gender.M:throw new InvalidDataException("Rama de Python no reconocida: "+s);
    private static Position Pos(string? s)=>Enum.TryParse<Position>(s,true,out var p)&&Enum.IsDefined(p)?p:throw new InvalidDataException("Posición no reconocida: "+s);
    private static string EventKind(string? s)=>s?.ToLowerInvariant() switch {"goal"=>"Gol","own_goal"=>"Autogol","penalty"=>"Penalti","yellow_card"=>"Tarjeta amarilla","red_card"=>"Tarjeta roja","substitution"=>"Sustitución",_=>s??"Evento"};
    private static string PlayerId(long id)=>"PY-P-"+id;
    private static string PlayerName(Row? r)=>r is null?"Jugador no registrado":(r.S("first_name")+" "+r.S("last_name")).Trim();
    private static string? J(JsonElement e,string k)=>e.ValueKind==JsonValueKind.Object&&e.TryGetProperty(k,out var v)&&v.ValueKind!=JsonValueKind.Null?v.ToString():null;
    private static JsonElement Obj(JsonElement e,string k)=>e.ValueKind==JsonValueKind.Object&&e.TryGetProperty(k,out var v)?v:default;
    private static JsonElement[] ArrayOf(JsonElement e,string k)=>Obj(e,k).ValueKind==JsonValueKind.Array?Obj(e,k).EnumerateArray().ToArray():[];
    private static int Ji(JsonElement e,string k,int fallback=0)=>int.TryParse(J(e,k),out var v)?v:fallback;
    private static double Jd(JsonElement e,string k,double fallback=0)=>double.TryParse(J(e,k),NumberStyles.Float,CultureInfo.InvariantCulture,out var v)?v:fallback;
    private static int? Pair(JsonElement e,string key,int i){var values=ArrayOf(e,key);return values.Length>i&&values[i].TryGetInt32(out int v)?v:null;}

    public static async Task<MigrationReport> Run(string source,string target,Catalog catalog,bool dryRun=false,int seed=2026,CancellationToken ct=default)
    {
        source=Path.GetFullPath(source);target=Path.GetFullPath(target);
        string archive=target+".python-archive.db",report=target+".import-report.json";
        if(!File.Exists(source))throw new FileNotFoundException("No existe la base Python.",source);
        if(new[]{target,archive,report}.Any(File.Exists))throw new InvalidOperationException("El destino o sus archivos asociados ya existen. Elige un nombre nuevo.");
        Directory.CreateDirectory(Path.GetDirectoryName(target)!);
        string temp=target+".tmp-"+Guid.NewGuid().ToString("N"),raw=temp+".archive",rep=temp+".json";
        bool movedArchive=false,movedDb=false;
        try
        {
            var cs=new SqliteConnectionStringBuilder{DataSource=source,Mode=SqliteOpenMode.ReadOnly,Pooling=false}.ToString();
            using(var input=new SqliteConnection(cs))
            using(var backup=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=raw,Pooling=false}.ToString()))
            {input.Open();backup.Open();input.BackupDatabase(backup);}
            using var snap=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=raw,Mode=SqliteOpenMode.ReadOnly,Pooling=false}.ToString());snap.Open();
            var src=new Source(snap);
            foreach(var table in new[]{"countries","competitions","seasons","teams","team_seasons","matches","standings","players"})
                if(!src.Has(table)||src.Read("PRAGMA table_info("+table+")").Count==0)throw new InvalidDataException("No es una base SQLite del simulador Python: falta "+table);
            var options=new DbContextOptionsBuilder<FootballDb>().UseSqlite(new SqliteConnectionStringBuilder{DataSource=temp,Pooling=false}.ToString()).Options;
            MigrationReport result;
            await using(var dest=new FootballDb(options))
            {
                await dest.Database.EnsureCreatedAsync(ct);
                result=await ConvertAll(src,dest,catalog,seed,ct);
            }
            snap.Close();
            if(result.Courses==0)throw new InvalidDataException("La base Python no contiene temporadas regionales. No se creó un destino vacío.");
            if(!dryRun)
            {
                File.WriteAllText(rep,JsonSerializer.Serialize(result,new JsonSerializerOptions{WriteIndented=true}));
                File.Move(raw,archive);movedArchive=true;
                File.Move(temp,target);movedDb=true;
                File.Move(rep,report);
            }
            return result;
        }
        catch{if(movedDb)File.Delete(target);if(movedArchive)File.Delete(archive);throw;}
        finally{foreach(var f in new[]{temp,raw,rep,temp+"-wal",temp+"-shm",raw+"-wal",raw+"-shm"})if(File.Exists(f))File.Delete(f);}
    }

    private static async Task<MigrationReport> ConvertAll(Source src,FootballDb db,Catalog catalog,int seed,CancellationToken ct)
    {
        var warnings=new List<string>();var detail=new List<ImportedCourse>();
        var countries=src.All("countries").ToDictionary(r=>r.Id,r=>r.S("code")!);
        var comps=src.All("competitions").ToDictionary(r=>r.Id);
        var teams=src.All("teams").ToDictionary(r=>r.Id);
        var clubs=src.All("clubs").ToDictionary(r=>r.Id);
        var players=src.All("players").ToDictionary(r=>r.Id);
        var catalogRows=Catalog.Federations.SelectMany(f=>catalog.Load(f.Code)).ToDictionary(t=>t.Id);
        string Tid(long id)=>teams.TryGetValue(id,out var t)?t.S("catalog_key")??$"PY-{countries[t.L("country_id")]}-T-{id}":throw new InvalidDataException("Equipo Python ausente: "+id);
        if(teams.Keys.Select(Tid).Distinct().Count()!=teams.Count)throw new InvalidDataException("Identificadores de equipo duplicados.");
        var seasons=new List<SeasonInfo>();
        foreach(var r in src.All("seasons"))
        {
            var comp=comps[r.L("competition_id")];var region=countries[comp.L("country_id")];
            if(!Catalog.Federations.Any(x=>x.Code==region)){warnings.Add("Región no soportada, conservada solo en el archivo bruto: "+region);continue;}
            if(!int.TryParse(r.S("name"),out int year)||year is <1900 or >9998){warnings.Add("Temporada no anual conservada solo en el archivo bruto: "+r.S("name"));continue;}
            seasons.Add(new(r,comp,region,GenderOf(comp.S("gender")??"M"),year));
        }
        var circuits=seasons.GroupBy(s=>(s.Region,s.Gender,s.Year)).Where(g=>g.Any(s=>s.League)).OrderBy(g=>g.Key.Region).ThenBy(g=>g.Key.Gender).ThenBy(g=>g.Key.Year).ToArray();
        var ids=circuits.ToDictionary(g=>g.Key,g=>Stable("course",$"{g.Key.Region}:{g.Key.Gender}:{g.Key.Year}"));
        var latest=circuits.GroupBy(g=>(g.Key.Region,g.Key.Gender)).ToDictionary(g=>g.Key,g=>g.Max(x=>x.Key.Year));
        var editionRows=src.All("fifp_editions");
        var editionIds=editionRows.ToDictionary(r=>r.Id,r=>Stable("edition",$"{r.S("kind")}:{r.S("gender")}:{r.I("year")}"));
        // Current snapshots are shared by courses but must never be copied to historical years.
        var finances=src.All("team_finances").ToDictionary(r=>r.L("team_id"));
        var owners=src.All("institution_finances").ToDictionary(r=>r.L("club_id"));
        var contracts=src.All("player_contracts").Where(r=>r.S("status")=="active").ToDictionary(r=>r.L("player_id"));
        var loans=src.All("player_loans").Where(r=>r.S("status")=="active").ToList();
        var banks=src.All("bank_loans").Where(r=>r.S("status")!="paid").ToLookup(r=>r.L("team_id"));
        var budgets=src.All("season_budgets").ToDictionary(r=>(r.L("team_id"),r.I("year")));
        var profiles=src.All("commercial_profiles").ToDictionary(r=>r.L("team_id"));
        var academy=src.All("academy_prospects").Where(r=>r.S("status")=="academy").ToLookup(r=>r.L("team_id"));
        var agents=src.All("free_agents").Where(r=>r.S("status")=="available").ToArray();
        var payments=src.All("fifp_club_settlements");
        var movements=src.All("player_movements").ToLookup(r=>r.I("year"));
        foreach(var group in circuits)
        {
            ct.ThrowIfCancellationRequested();
            var (region,gender,year)=group.Key;var id=ids[group.Key];
            var c=new Course{Id=id,Region=region,Gender=gender,Year=year,Seed=seed,ArchiveOnly=true};
            if(ids.TryGetValue((region,gender,year-1),out var previous))c.PreviousCourseId=previous;
            var membership=new Dictionary<long,CourseTeam>();
            
            var leagueMatches=new Dictionary<long,List<Row>>();
            foreach(var s in group.Where(x=>x.League))
            {
                int div=s.Comp.I("division",1);
                var enrolled=src.For("team_seasons","season_id",s.Row.Id).OrderBy(r=>r.Id).ToArray();
                var ms=src.For("matches","season_id",s.Row.Id);leagueMatches[s.Row.Id]=ms;
                var tagged=new Dictionary<long,int>();
                foreach(var m in ms.Where(m=>m.N("matchday")!=null))
                {
                    var tag=Regex.Match(m.S("notes")??"", @"^div\d+_grupo(\d+)$",RegexOptions.IgnoreCase);
                    if(tag.Success){int n=int.Parse(tag.Groups[1].Value,CultureInfo.InvariantCulture);tagged[m.L("home_team_id")]=n;tagged[m.L("away_team_id")]=n;}
                }
                foreach(var e in enrolled)
                {
                    long tid=e.L("team_id");var t=teams[tid];var cat=catalogRows.GetValueOrDefault(Tid(tid));var club=clubs.GetValueOrDefault(t.L("club_id"));
                    string g=region=="ALO"&&gender==Gender.M?t.S("territory")??cat?.Group??s.Comp.S("name")!:tagged.TryGetValue(tid,out var tagg)?tagg.ToString():e.N("group_number")?.ToString()??cat?.Group??"1";
                    var team=new CourseTeam{CourseId=id,TeamId=Tid(tid),Name=t.S("name")!,City=t.S("city")??"",Division=div,Group=g,
                        ParentId=t.N("parent_team_id") is long p?Tid(p):null,InstitutionId=club?.S("catalog_key")??(club is not null?"PY-CLUB-"+club.Id:cat?.InstitutionId??Tid(tid)),
                        CupEligible=t.N("parent_team_id") is null,Attack=t.D("attack",50),Defense=t.D("defense",50),Territory=t.S("territory")??cat?.Territory,
                        Side=e.S("side") is "W" or "E"?e.S("side"):cat?.Side};
                    if(!membership.TryAdd(tid,team))throw new InvalidDataException($"Equipo {tid} inscrito dos veces en {region} {gender} {year}.");
                    c.Teams.Add(team);
                }
                var standings=src.For("standings","season_id",s.Row.Id).ToDictionary(r=>r.L("team_id"));
                foreach(var e in enrolled)
                {
                    long tid=e.L("team_id");var t=membership[tid];var r=standings.GetValueOrDefault(tid);
                    c.Table.Add(new Standing{CourseId=id,TeamId=t.TeamId,Division=div,Group=t.Group,Split=e.S("side") is "A" or "B"?e.S("side"):null,
                        Rank=0,Played=r?.I("played")??0,Won=r?.I("won")??0,Drawn=r?.I("drawn")??0,Lost=r?.I("lost")??0,GoalsFor=r?.I("goals_for")??0,GoalsAgainst=r?.I("goals_against")??0,Points=r?.I("points")??0});
                }
            }
            foreach(var g in c.Table.GroupBy(r=>(r.Division,r.Group)))
                if(g.Any(r=>r.Played>0)){int rank=0;foreach(var r in g.OrderBy(r=>r.Split=="B"?1:0).ThenByDescending(r=>r.Points).ThenByDescending(r=>r.GoalDifference).ThenByDescending(r=>r.GoalsFor).ThenBy(r=>membership.First(x=>x.Value.TeamId==r.TeamId).Key))r.Rank=++rank;}
            var matchRows=group.SelectMany(s=>(leagueMatches.TryGetValue(s.Row.Id,out var m)?m:src.For("matches","season_id",s.Row.Id)).Select(r=>(Season:s,Match:r))).OrderBy(x=>x.Match.Id).ToArray();
            var playoffDays=new Dictionary<long,int>();var cupDays=new Dictionary<string,Dictionary<string,int>>();
            var matchById=matchRows.ToDictionary(x=>x.Match.Id,x=>x.Match);
            var allEvents=src.Has("match_events")?src.Read("SELECT e.* FROM match_events e JOIN matches m ON e.match_id=m.id JOIN seasons s ON m.season_id=s.id WHERE s.id IN ("+string.Join(",",group.Select(x=>x.Row.Id))+") ORDER BY e.minute,e.id").ToLookup(e=>e.L("match_id")):Array.Empty<Row>().ToLookup(e=>e.Id);
            foreach(var (s,m) in matchRows)
            {
                long h=m.L("home_team_id"),a=m.L("away_team_id");
                if(!membership.TryGetValue(h,out var home)||!membership.TryGetValue(a,out var away))throw new InvalidDataException($"Partido {m.Id}: participante sin inscripción liguera en {region} {year}.");
                bool po=m.S("round")?.Equals("PLAYOFF_ROUND",StringComparison.OrdinalIgnoreCase)==true||s.Comp.S("type")?.Equals("PLAYOFF",StringComparison.OrdinalIgnoreCase)==true;
                bool league=s.League&&!po&&m.N("matchday")!=null;
                string name=league?home.Group:po?"Playoffs":CupName(s);
                string stage=league?"Liga":Stage(m);
                if(!league&&name=="Campeonato de Alola"&&m.S("round")?.ToUpperInvariant()=="SEMIFINAL")stage="Semifinales";
                int day=m.I("matchday",1);
                if(po)
                {
                    long key=m.N("first_leg_match_id")??m.Id;
                    if(!playoffDays.TryGetValue(key,out day))playoffDays[key]=day=playoffDays.Count+1;
                    if(m.N("first_leg_match_id") is long first)
                    {
                        stage+=" · Vuelta";
                        if(matchById.TryGetValue(first,out var leg)&&leg.N("home_score")!=null&&m.N("home_score")!=null)
                            stage+=$" (global {leg.I("away_score")+m.I("home_score")}:{leg.I("home_score")+m.I("away_score")})";
                    }
                    else if(matchRows.Any(x=>x.Match.N("first_leg_match_id")==m.Id))stage+=" · Ida";
                }
                else if(!league){if(!cupDays.TryGetValue(name,out var days))cupDays[name]=days=[];if(!days.TryGetValue(stage,out day))days[stage]=day=days.Count+1;}
                var pen=Regex.Match(m.S("notes")??"", @"\|pen\|(\d+)-(\d+)");
                bool finished=m.S("status")?.Equals("FINISHED",StringComparison.OrdinalIgnoreCase)==true&&m.N("home_score")!=null&&m.N("away_score")!=null;
                var f=new Fixture{CourseId=id,Sequence=c.Fixtures.Count+1,Division=league?home.Division:po?-1:0,Group=name,Matchday=day,Stage=stage,HomeId=home.TeamId,AwayId=away.TeamId,
                    HomeGoals=finished?m.I("home_score"):null,AwayGoals=finished?m.I("away_score"):null,HomePenalties=pen.Success?int.Parse(pen.Groups[1].Value):null,AwayPenalties=pen.Success?int.Parse(pen.Groups[2].Value):null,
                    LegacyMatchId=m.Id,LegacyDate=m.S("scheduled_at"),LegacyStatus=m.S("status")};
                if(finished)
                {
                    var report=DomesticReport(m,home.TeamId,away.TeamId,allEvents[m.Id],players,Tid);
                    if(report is not null)f.ReportJson=JsonSerializer.Serialize(report);
                }
                c.Fixtures.Add(f);
            }
            c.Status=group.Where(s=>s.League).All(s=>s.Row.B("is_finished"))&&c.Fixtures.Where(f=>f.Division>0).All(f=>f.Played)&&c.Fixtures.Any(f=>f.Division>0&&f.Played)?CourseStatus.Completed:CourseStatus.Ready;
            c.ImportNote="Archivo Python · resultados y tablas conservados; nombres y datos institucionales según el registro de origen actual, sin plantillas/saldos históricos reconstruidos.";
            if(year==latest[(region,gender)]&&c.Fixtures.All(f=>!f.Played)&&c.Status==CourseStatus.Ready)
            {
                try
                {
                    if(membership.Keys.Any(t=>teams[t].L("is_active",1)==0))throw new InvalidOperationException("Hay equipos inactivos inscritos en el último curso.");
                    ValidateCalendar(c,catalog);
                    foreach(var p in players.Values.Where(p=>p.L("is_active",1)!=0&&p.N("team_id") is long t&&membership.ContainsKey(t)))
                    {
                        var player=MapPlayer(p,id,membership[p.L("team_id")].TeamId,region,year);c.Players.Add(player);
                    }
                    var state=ManagementEngine.Initial(c);
                    int missingBalances=0,missingContracts=0,missingBirth=c.Players.Count(p=>players[long.Parse(p.Id[5..])].S("birth_date")==null);
                    foreach(var (tid,t) in membership)
                    {
                        var f=state.Funds[t.TeamId];
                        if(finances.TryGetValue(tid,out var fin))f.Balance=fin.L("balance");else missingBalances++;
                        f.Debt=banks[tid].Sum(b=>b.L("outstanding")+b.L("interest_arrears"));
                        if(owners.TryGetValue(teams[tid].L("club_id"),out var owner))
                        {
                            f.OwnerType=owner.S("owner_type") switch{"association"=>"Asociación","magnate"=>"Magnate",_=>"Privado"};
                            f.OwnerName=owner.S("owner_name")??f.OwnerName;f.OwnerReserve=t.ParentId is null&&teams.Values.Where(x=>x.B("is_active")&&x.L("club_id")==teams[tid].L("club_id")&&x.N("parent_team_id")==null).Select(x=>x.Id).DefaultIfEmpty(tid).Min()==tid?owner.L("owner_reserve"):0;
                            f.DistressYears=owner.I("deficit_years");f.Status=owner.S("status") switch{"solvent"=>"Solvente","administration"=>"Intervenido",_=>"En riesgo"};
                        }
                        if(budgets.TryGetValue((tid,year),out var b)){f.ExpectedRevenue=b.L("expected_revenue");f.PayrollLimit=b.L("payroll_limit");f.TransferLimit=b.L("transfer_limit");f.CashReserve=b.L("cash_reserve");}
                        if(profiles.TryGetValue(tid,out var pr)){f.AcademyLevel=pr.I("academy_level",f.AcademyLevel);f.Founded=pr.I("first_year",year);}
                        foreach(var prospect in academy[tid])state.Academy.Add(new("PY-A-"+prospect.Id,t.TeamId,prospect.S("first_name")??"",prospect.S("last_name")??"",Pos(prospect.S("position")),prospect.I("birth_year"),prospect.D("overall"),prospect.D("potential"),prospect.I("intake_year")));
                    }
                    foreach(var p in c.Players)
                    {
                        long pid=long.Parse(p.Id[5..]);
                        if(contracts.TryGetValue(pid,out var contract))
                            state.Contracts[p.Id]=new(p.Id,Tid(contract.L("team_id")),contract.I("start_year"),contract.I("end_year"),contract.L("annual_wage"));
                        else missingContracts++;
                    }
                    foreach(var l in loans.Where(l=>membership.ContainsKey(l.L("borrower_id"))||membership.ContainsKey(l.L("lender_id"))))
                        state.Loans.Add(new(PlayerId(l.L("player_id")),Tid(l.L("lender_id")),Tid(l.L("borrower_id")),l.I("start_year"),l.I("end_year"),l.L("borrower_wage"),l.I("original_number",1)));
                    foreach(var a in agents.Where(a=>a.S("region")==region&&a.S("gender")==gender.ToString()))
                        if(players.TryGetValue(a.L("player_id"),out var agent)&&a.N("last_team_id") is long last)
                            state.FreeAgents.Add(new(MapPlayer(agent,id,Tid(last),region,year),a.I("available_year"),Tid(last)));
                    foreach(var m in movements[year].Where(m=>membership.ContainsKey(m.L("from_team_id"))||membership.ContainsKey(m.L("to_team_id"))))
                        state.Movements.Add(new(PlayerId(m.L("player_id")),m.S("name")??"",m.S("kind")??"Movimiento Python",m.N("from_team_id") is long from?Tid(from):null,m.N("to_team_id") is long to?Tid(to):null,m.L("fee")));
                    // Python settlements are per club. A fully/partially paid legacy edition is not paid again.
                    state.SettledInternationalEditions=payments.Where(p=>membership.ContainsKey(p.L("team_id"))&&editionIds.ContainsKey(p.L("edition_id"))).Select(p=>editionIds[p.L("edition_id")]).Distinct().ToList();
                    // Imported opening snapshot is not a .NET settled course: do not re-run an already completed market window.
                    state.SettledYear=null;
                    ManagementEngine.Validate(c,state);
                    if(c.Teams.Any(t=>!c.Players.Any(p=>p.TeamId==t.TeamId)))throw new InvalidOperationException("Hay clubes sin plantilla actual.");
                    c.ManagementJson=ManagementEngine.Write(state);c.ArchiveOnly=false;
                    c.ImportNote=$"Importado de Python · curso preparado para continuar. Saldos sin origen: {missingBalances}; contratos nuevos por ausencia de datos: {missingContracts}; edades inicializadas: {missingBirth}. La gestión usa el motor .NET desde este curso.";
                }
                catch(Exception ex) when(ex is InvalidOperationException or InvalidDataException or ArgumentException or KeyNotFoundException)
                {c.Players.Clear();c.ManagementJson=null;c.ImportNote="Archivo Python · no se puede continuar sin ajustes: "+ex.Message;}
            }
            else if(year==latest[(region,gender)])c.ImportNote+=" Para continuar, cierra el curso en Python y prepara el siguiente sin jugar.";
            db.Courses.Add(c);await db.SaveChangesAsync(ct);db.ChangeTracker.Clear();
            detail.Add(new(region,gender.ToString(),year,c.Teams.Count,c.Fixtures.Count,c.Fixtures.Count(f=>f.Played),c.Players.Count,c.ArchiveOnly,c.ImportNote));
            Console.WriteLine($"{region} {gender} {year}: {c.Teams.Count} clubes, {c.Fixtures.Count} partidos, {(c.ArchiveOnly?"archivo":"continuable")}");
        }
        int editions=0;
        foreach(var row in editionRows)
        {
            ct.ThrowIfCancellationRequested();
            var edition=ConvertEdition(row,Tid,ids);
            db.FifpEditions.Add(new(){Id=editionIds[row.Id],Kind=edition.Kind,Gender=edition.Gender,Year=edition.Year,Seed=edition.Seed,Payload=JsonSerializer.Serialize(edition)});
            await db.SaveChangesAsync(ct);db.ChangeTracker.Clear();editions++;
        }
        warnings.Add("Se conserva una copia SQLite íntegra de Python: fechas, atributos, economía histórica, recibos, propietarios, contratos terminados, deudas detalladas y datos no equivalentes al modelo .NET.");
        warnings.Add("Los flujos contables históricos y los calendarios de amortización permanecen en el archivo bruto. La deuda activa se consolida en el modelo .NET; los premios FIFP con pagos Python registrados no se duplican a nivel circuito.");
        warnings.Add("La semilla doméstica original no se conserva en Python; la nueva simulación usa "+seed+". Las edades/saldos/contratos ausentes se inicializan únicamente en los cursos continuables.");
        return new(detail.Count,detail.Sum(c=>c.Teams),detail.Sum(c=>c.Matches),detail.Sum(c=>c.Players),editions,detail,warnings.ToArray());
    }

    private static string CupName(SeasonInfo s)
    {
        string name=s.Comp.S("name")??"Copa";string key=s.Comp.S("short_name")??"";
        if(s.Comp.S("type")?.Equals("SUPERCOPA",StringComparison.OrdinalIgnoreCase)==true)return name;
        if(key.StartsWith("territorial:")||s.Region=="ALO")return name;
        return s.Region switch{"GAL"=>"FA Cup","KAL"=>"Coupe de Kalos","PAL"=>"Copa de Paldea",_=>"Copa"};
    }
    private static string Stage(Row m)
    {
        var tags=(m.S("notes")??"").Split('|',StringSplitOptions.RemoveEmptyEntries);
        string raw=tags.FirstOrDefault(t=>!Regex.IsMatch(t,@"^\d{2}$|^\d{8}$"))??"";
        var round=m.S("round")?.ToUpperInvariant();
        if(round=="FINAL")return "Final";
        if(raw.StartsWith("playoff_")){
            string key=raw[8..].Replace("_vuelta","");
            return key switch{"pen_div3"=>"Permanencia en Tercera","sub_div3_pro"=>"Ascenso a Segunda","prom_2nd_1st"=>"Ascenso a Primera",_=>key};}
        if(raw.Length>0&&!Regex.IsMatch(raw,@"^(copa_|grupo_|div\d|neutral$|pen$)",RegexOptions.IgnoreCase))return Regex.Replace(raw,@" \((ida|vuelta)\)$","");
        return round switch{"ROUND_OF_128"=>"Ronda de 128","ROUND_OF_64"=>"Ronda de 64","ROUND_OF_32"=>"Ronda de 32","ROUND_OF_16"=>"Octavos de final","QUARTERFINAL"=>"Cuartos de final","SEMIFINAL"=>"Semifinales","PLAYOFF_ROUND"=>"Promoción",_=>"Partido"};
    }
    private static Player MapPlayer(Row p,Guid course,string team,string region,int year)
    {
        int birth=int.TryParse((p.S("birth_date")??"").Split('-')[0],out int b)?b:year-25;
        string? nation=p.S("nationality");string code=Catalog.Federations.FirstOrDefault(f=>f.Name.Equals(nation,StringComparison.OrdinalIgnoreCase)||f.Code==nation)?.Code??region;
        return new(){CourseId=course,Id=PlayerId(p.Id),TeamId=team,FirstName=p.S("first_name")??"",LastName=p.S("last_name")??"",Nationality=code,Position=Pos(p.S("position")),Number=p.I("dorsal"),BirthYear=birth,Overall=p.D("overall",50)};
    }
    private static PlayerSnapshot Snap(JsonElement p)=>new(PlayerId(long.Parse(J(p,"id")!)),J(p,"name")??"Jugador no registrado",Pos(J(p,"position")),Ji(p,"number"),Jd(p,"overall"));
    private static SideReport Empty(string id)=>new(id,"No registrada",[],[]);
    private static MatchReport? DomesticReport(Row m,string h,string a,IEnumerable<Row> events,Dictionary<long,Row> players,Func<long,string> tid)
    {
        SideReport home=Empty(h),away=Empty(a);
        if(m.S("lineup_payload") is string json&&!string.IsNullOrWhiteSpace(json))
        {
            using var doc=JsonDocument.Parse(json);
            if(doc.RootElement.ValueKind==JsonValueKind.Array)foreach(var side in doc.RootElement.EnumerateArray())
            {
                string team=tid(long.Parse(J(side,"team_id")!));
                var value=new SideReport(team,J(side,"formation")??"No registrada",ArrayOf(side,"starters").Select(Snap).ToArray(),ArrayOf(side,"bench").Select(Snap).ToArray());
                if(team==h)home=value;else if(team==a)away=value;
            }
        }
        var names=home.Starting.Concat(home.Bench).Concat(away.Starting).Concat(away.Bench).GroupBy(p=>p.Id).ToDictionary(g=>g.Key,g=>g.First().Name);
        string Name(long pid)=>names.GetValueOrDefault(PlayerId(pid))??PlayerName(players.GetValueOrDefault(pid));
        var ev=events.Select(e=>new MatchEvent(e.I("minute"),tid(e.L("team_id")),PlayerId(e.L("player_id")),Name(e.L("player_id"))+(e.N("player_out_id") is long outgoing?" (sale "+Name(outgoing)+")":""),EventKind(e.S("type")))).ToArray();
        return home.Starting.Count==0&&away.Starting.Count==0&&ev.Length==0?null:new(home,away,ev);
    }
    private static void ValidateCalendar(Course c,Catalog catalog)
    {
        var cups=c.Fixtures.Where(f=>f.Division<=0).ToArray();
        bool validInitialCup=c.Region=="JHT"&&cups.All(f=>f.Division==0&&f.Group=="Copa"&&f.Matchday==1&&(f.Stage.StartsWith("Ronda de ")||f.Stage is "Cuartos de final" or "Octavos de final" or "Semifinales" or "Final"))&&
            cups.SelectMany(f=>new[]{f.HomeId,f.AwayId}).Distinct().Count()==cups.Length*2&&cups.All(f=>c.Teams.Any(t=>t.TeamId==f.HomeId&&t.CupEligible)&&c.Teams.Any(t=>t.TeamId==f.AwayId&&t.CupEligible));
        if(validInitialCup&&cups.Length>0&&c.Gender==Gender.F)
        {
            int n=c.Teams.Count(t=>t.CupEligible),power=1;while(power*2<n)power*=2;
            validInitialCup=cups.Length==n-power;
        }
        if(c.Teams.Count==0||(cups.Length>0&&!validInitialCup)||c.Table.Any(r=>r.Played>0)||c.Fixtures.Any(f=>f.LegacyStatus?.ToUpperInvariant()!="SCHEDULED"))
            throw new InvalidOperationException("Solo se reanuda una liga preparada, sin partidos empezados ni copas parcialmente generadas.");
        if(c.Teams.Any(t=>t.ParentId is {} p&&!c.Teams.Any(parent=>parent.TeamId==p&&parent.Division<t.Division)))throw new InvalidOperationException("Filiaciones incompatibles con la pirámide .NET.");
        int phase=c.Region=="JHT"&&c.Gender==Gender.M?JohtoRules.Phase(c.Teams):-1;
        if(phase>=0)
        {
            foreach(var d in c.Teams.GroupBy(t=>t.Division))
            {
                if(!d.GroupBy(t=>t.Group).OrderBy(g=>int.Parse(g.Key)).Select(g=>g.Count()).SequenceEqual(JohtoRules.Capacity(phase,d.Key)))
                    throw new InvalidOperationException("Grupos de Johto incompatibles con la reforma.");
            }
        }
        else if(c.Region=="JHT"&&c.Gender==Gender.F)
        {
            var divs=c.Teams.GroupBy(t=>t.Division).OrderBy(g=>g.Key).ToArray();
            if(divs.Length>6||divs.Any(d=>d.Select(t=>t.Group).Distinct().Count()!=1||d.Count() is <8 or >12)||!divs.Select(d=>d.Key).SequenceEqual(Enumerable.Range(1,divs.Length)))throw new InvalidOperationException("Pirámide femenina de Johto incompatible.");
        }
        else if(c.Region!="JHT")
        {
            var expected=catalog.Load(c.Region).Where(t=>t.Gender==c.Gender).GroupBy(t=>(t.Division,t.Group)).ToDictionary(g=>g.Key,g=>g.Count());
            var actual=c.Teams.GroupBy(t=>(t.Division,t.Group)).ToDictionary(g=>g.Key,g=>g.Count());
            if(c.Region=="SIN")
            {
                // The final tier absorbs east/west relegation imbalances. Both
                // the Python and .NET season transitions redistribute its groups
                // within each side, rather than resetting them to the catalogue.
                int last=expected.Keys.Max(k=>k.Division);
                if(!expected.Keys.ToHashSet().SetEquals(actual.Keys)||
                    expected.Any(kv=>kv.Key.Division!=last&&actual[kv.Key]!=kv.Value)||
                    actual.Where(kv=>kv.Key.Division==last).Sum(kv=>kv.Value)!=expected.Where(kv=>kv.Key.Division==last).Sum(kv=>kv.Value))
                    throw new InvalidOperationException("Pirámide de Sinnoh incompatible: categorías, grupos o cupo total incorrectos.");
                foreach(var d in c.Teams.GroupBy(t=>t.Division))
                {
                    int n=expected.Keys.Count(k=>k.Division==d.Key);
                    if(d.Any(t=>t.Side is not ("W" or "E")))
                        throw new InvalidOperationException($"Sinnoh D{d.Key}: falta adscripción Este/Oeste.");
                    if(n==1)continue;
                    if(d.Any(t=>t.Side!=(int.Parse(t.Group,CultureInfo.InvariantCulture)<=n/2?"W":"E")))
                        throw new InvalidOperationException($"Sinnoh D{d.Key}: un grupo mezcla adscripciones Este/Oeste.");
                    if(d.Key==last)
                    {
                        foreach(var side in new[]{"W","E"})
                        {
                            int count=d.Count(t=>t.Side==side),half=n/2,offset=side=="W"?0:half;
                            for(int i=0;i<half;i++)
                            {
                                int cap=count/half+(i<count%half?1:0);
                                if(cap<2||actual[(d.Key,(offset+i+1).ToString(CultureInfo.InvariantCulture))]!=cap)
                                    throw new InvalidOperationException($"Sinnoh D{last}: reparto territorial de última categoría incompatible.");
                            }
                        }
                    }
                }
            }
            else if(!actual.OrderBy(k=>k.Key).SequenceEqual(expected.OrderBy(k=>k.Key)))
                throw new InvalidOperationException("Pirámide o grupos distintos del reglamento .NET.");
        }
        foreach(var g in c.Teams.GroupBy(t=>(t.Division,t.Group)))
        {
            int legs=phase>=0?JohtoRules.Format(phase,g.Key.Division).Legs:c.Region=="JHT"?(g.Count()==12?3:4):2;
            var fs=c.Fixtures.Where(f=>f.Division==g.Key.Division&&f.Group==g.Key.Group).ToArray();
            var members=g.Select(t=>t.TeamId).ToHashSet();
            if(fs.Length!=g.Count()*(g.Count()-1)*legs/2||fs.Any(f=>!members.Contains(f.HomeId)||!members.Contains(f.AwayId)||f.HomeId==f.AwayId)||
                fs.GroupBy(f=>string.CompareOrdinal(f.HomeId,f.AwayId)<0?(f.HomeId,f.AwayId):(f.AwayId,f.HomeId)).Any(x=>x.Count()!=legs))
                throw new InvalidOperationException($"Calendario incompatible o incompleto D{g.Key.Division} grupo {g.Key.Group}.");
        }
    }

    private static InternationalEdition ConvertEdition(Row row,Func<long,string> teamId,Dictionary<(string Region,Gender Gender,int Year),Guid> courses)
    {
        using var doc=JsonDocument.Parse(row.S("payload")??throw new InvalidDataException("Edición FIFP sin contenido."));
        var root=doc.RootElement;
        var edition=new InternationalEdition{Kind=row.S("kind")!,Gender=GenderOf(row.S("gender")),Year=row.I("year"),Seed=Ji(root,"seed")};
        string Id(string raw)=>long.TryParse(raw,out long n)?teamId(n):raw;
        if(Obj(root,"coefficients").ValueKind==JsonValueKind.Object)foreach(var r in Obj(root,"coefficients").EnumerateObject())edition.Coefficients[r.Name]=r.Value.GetDouble();
        if(Obj(root,"slots").ValueKind==JsonValueKind.Object)foreach(var r in Obj(root,"slots").EnumerateObject())edition.Slots[r.Name]=r.Value.EnumerateObject().ToDictionary(x=>x.Name,x=>x.Value.GetInt32());
        if(Obj(root,"contribution").ValueKind==JsonValueKind.Object)foreach(var r in Obj(root,"contribution").EnumerateObject())edition.Contribution[r.Name]=r.Value.GetDouble();
        if(Obj(root,"domestic_seasons").ValueKind==JsonValueKind.Object)foreach(var r in Obj(root,"domestic_seasons").EnumerateObject())
            if(int.TryParse(r.Value.ToString(),out int y)&&courses.TryGetValue((r.Name,edition.Gender,y),out var id))edition.DomesticCourses[r.Name]=id;
        if(Obj(root,"next_leagues").ValueKind==JsonValueKind.Array)edition.NextLeagues=Obj(root,"next_leagues").EnumerateArray().Select(g=>g.EnumerateArray().Select(x=>x.ToString()).ToArray()).ToArray();
        foreach(var kv in Obj(root,"tournaments").EnumerateObject())
        {
            var t=kv.Value;var key=kv.Name;
            var tr=new InternationalTournament{Key=key,Champion=Id(J(t,"champion")??throw new InvalidDataException("Campeón FIFP ausente.")),RunnerUp=J(t,"runner_up") is string ru?Id(ru):null};
            tr.Entrants=ArrayOf(t,"entrants").Select(e=>
            {
                string id=Id(J(e,"id")!);string region=J(e,"region")!;
                Guid course=edition.DomesticCourses.GetValueOrDefault(region,courses.GetValueOrDefault((region,edition.Gender,edition.Year-1)));
                var squad=ArrayOf(e,"squad").Select(p=>new Player{Id=PlayerId(long.Parse(J(p,"id")!)),TeamId=id,CourseId=course,FirstName=J(p,"name")??"",LastName="",Position=Pos(J(p,"position")),Number=Ji(p,"number"),Overall=Jd(p,"overall")}).ToArray();
                return new InternationalTeam(id,J(e,"name")??id,region,Ji(e,"division"),Jd(e,"attack",50),Jd(e,"defense",50),squad,course,J(e,"qualification")??J(e,"reason")??"",Jd(e,"seed"));
            }).ToArray();
            var entrants=tr.Entrants.ToDictionary(t=>t.Id);
            if(!entrants.ContainsKey(tr.Champion))throw new InvalidDataException("Campeón FIFP no inscrito.");
            if(Obj(t,"groups").ValueKind==JsonValueKind.Object)foreach(var g in Obj(t,"groups").EnumerateObject())tr.Groups[g.Name]=g.Value.EnumerateArray().Select(v=>Id(v.ToString())).ToArray();
            if(Obj(t,"tables").ValueKind==JsonValueKind.Object)foreach(var g in Obj(t,"tables").EnumerateObject())
            {
                int rank=0;tr.Tables[g.Name]=g.Value.EnumerateArray().Select(r=>new Standing{TeamId=Id(J(r,"id")!),Group=g.Name,Rank=++rank,Played=Ji(r,"played"),Won=Ji(r,"won"),Drawn=Ji(r,"drawn"),Lost=Ji(r,"lost"),GoalsFor=Ji(r,"gf"),GoalsAgainst=Ji(r,"ga"),Points=Ji(r,"points")}).ToArray();
            }
            if(Obj(t,"club_points").ValueKind==JsonValueKind.Object)foreach(var p in Obj(t,"club_points").EnumerateObject())tr.ClubPoints[Id(p.Name)]=p.Value.GetDouble();
            foreach(var m in ArrayOf(t,"matches"))
            {
                string h=Id(J(m,"home")!),a=Id(J(m,"away")!);
                var tech=Obj(m,"technical");
                SideReport Line(string side,string id)
                {
                    var s=Obj(Obj(tech,"lineups"),side);
                    if(s.ValueKind!=JsonValueKind.Object)return Empty(id);
                    var squad=entrants[id].Squad.ToDictionary(p=>p.Id);
                    PlayerSnapshot[] Group(string name)=>ArrayOf(s,name).Select(p=>PlayerId(long.Parse(p.ToString()))).Where(squad.ContainsKey).Select(p=>squad[p]).Select(p=>new PlayerSnapshot(p.Id,p.FirstName,p.Position,p.Number,p.Overall)).ToArray();
                    return new(id,J(s,"formation")??"No registrada",Group("starters"),Group("bench"));
                }
                var ev=ArrayOf(tech,"events").Select(e=>new MatchEvent(Ji(e,"minute"),Id(J(e,"team_id")!),"", (J(e,"player")??"Jugador no registrado")+(J(e,"player_out") is string po?" (sale "+po+")":""),EventKind(J(e,"type")))).ToArray();
                var report=new MatchReport(Line("home",h),Line("away",a),ev);
                if(!DateOnly.TryParse(J(m,"date"),CultureInfo.InvariantCulture,DateTimeStyles.None,out var date))throw new InvalidDataException("Fecha FIFP no válida.");
                tr.Matches.Add(new(tr.Matches.Count+1,h,a,Ji(m,"home_score"),Ji(m,"away_score"),Pair(m,"penalties",0),Pair(m,"penalties",1),J(m,"stage")??"Partido",J(m,"group"),Ji(m,"leg"),Pair(m,"aggregate",0),Pair(m,"aggregate",1),J(m,"winner") is string w?Id(w):null,J(m,"neutral")?.Equals("True",StringComparison.OrdinalIgnoreCase)==true,date,report,J(m,"venue")));
            }
            if(tr.Matches.Count==0)throw new InvalidDataException("Edición FIFP sin partidos.");
            edition.Tournaments[key]=tr;
        }
        return edition;
    }
}
