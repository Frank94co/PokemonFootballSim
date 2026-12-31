using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Engine;

public sealed record DomesticQualification(InternationalTeam[] Ranked,InternationalTeam[] Eligible,InternationalTeam? Cup,int? LeagueCap);

public sealed record QualificationPlan(Dictionary<string,double> Coefficients,Dictionary<string,Dictionary<string,int>> Slots,Dictionary<string,List<InternationalTeam>> Entrants,Dictionary<string,InternationalTeam> Holders);

public static class InternationalEngine
{
    public static readonly string[] Regions=["PAL","GAL","KAL","JHT","TES","KNT","SIN","HON","ALO"];
    public static readonly string[] Venues=["Estadio de Meseta","Estadio de Puntera","Estadio de Luminalia","Estadio de Porcelana","Estadio de Azulona","Estadio de Ciudad Trigal","Estadio de Jubileo","Estadio de Férrica","Estadio Manalo"];
    private static readonly int[] MaleBase=[99,98,90,87,86,84,81,77,48];
    private static readonly int[] FemaleBase=[98,87,92,76,99,80,74,70,51];
    private static readonly int[][] MaleSlots=[[5,4,3],[5,4,3],[4,4,3],[4,4,3],[4,4,4],[3,3,4],[3,3,4],[2,3,4],[2,3,4]];
    private static readonly int[][] FemaleSlots=[[4,3],[4,3],[4,3],[3,3],[3,3],[3,3],[1,2],[1,2],[1,2]];
    public static string[] Keys(Gender g)=>g==Gender.M?["CL","IL","CO"]:["CL","IL"];
    public static string Label(string k)=>k switch{"CL"=>"Champions League","IL"=>"International League","CO"=>"Conference League","SC"=>"Supercopa Mundial","WC"=>"Copa Mundial","NL"=>"Liga de Naciones",_=>k};
    public static string[][] InitialNations(Gender g)=>g==Gender.M?[["PAL","GAL","KAL"],["JHT","TES","KNT"],["SIN","HON","ALO"]]:[["PAL","TES","KAL"],["GAL","KNT","JHT"],["SIN","HON","ALO"]];

    public static Dictionary<string,double> Coefficients(Gender g,int year,IReadOnlyList<InternationalEdition> history)
    {
        var records=history.Where(p=>p.Year<year).ToDictionary(p=>p.Year);
        int first=records.Keys.DefaultIfEmpty(year).Min();
        return Regions.Select((c,i)=>(c,i)).ToDictionary(x=>x.c,x=>Math.Round(Enumerable.Range(year-5,5)
            .Sum(y=>records.TryGetValue(y,out var p)?p.Contribution.GetValueOrDefault(x.c):y<first?(g==Gender.M?MaleBase[x.i]:FemaleBase[x.i])/5d:0),3));
    }
    public static QualificationPlan ProjectClubs(Gender gender,int year,Dictionary<string,DomesticQualification> domestic,IReadOnlyList<InternationalEdition> history)
    {
        history=history.Where(p=>p.Year<year).ToArray();
        var keys=Keys(gender);var coeff=Coefficients(gender,year,history);var order=Regions.OrderByDescending(c=>coeff[c]).ToArray();
        var slots=order.Select((c,i)=>(c,i)).ToDictionary(x=>x.c,x=>keys.Select((k,j)=>(k,j)).ToDictionary(y=>y.k,y=>(gender==Gender.M?MaleSlots:FemaleSlots)[x.i][y.j]));
        var last=history.OrderBy(p=>p.Year).LastOrDefault();var holders=new Dictionary<string,InternationalTeam>();
        if(last is not null)foreach(var k in keys)
        {
            var t=last.Tournaments[k];holders[k]=t.Entrants.Single(x=>x.Id==t.Champion);
        }
        bool Active(string c,InternationalTeam t)=>domestic.TryGetValue(c,out var qualification)&&qualification.Eligible.Any(x=>x.Id==t.Id);
        int Demand(string c)=>holders.Where(x=>x.Key is "CL" or "IL").Count(x=>x.Value.Region==c&&Active(c,x.Value));
        foreach(var c in Regions)
            while(slots[c]["CL"]<Demand(c))
            {
                var donor=Regions.Where(x=>x!=c&&slots[x]["CL"]>Math.Max(1,Demand(x))).OrderByDescending(x=>slots[x]["CL"]).ThenBy(x=>coeff[x]).FirstOrDefault()
                    ??throw new InvalidOperationException("No hay plaza de Champions reasignable.");
                slots[donor]["CL"]--;slots[c]["CL"]++;
            }
        var points=history.OrderBy(p=>p.Year).TakeLast(5).SelectMany(p=>p.Tournaments.Values)
            .SelectMany(t=>t.ClubPoints).GroupBy(x=>x.Key).ToDictionary(g=>g.Key,g=>g.Sum(x=>x.Value));
        Dictionary<string,List<InternationalTeam>> Qualify()
        {
            var result=keys.ToDictionary(k=>k,k=>new List<InternationalTeam>());
            foreach(var c in Regions)
            {
                if(!domestic.TryGetValue(c,out var d))continue;
                var byId=d.Eligible.ToDictionary(t=>t.Id);var used=new HashSet<string>();int leagueCount=0;
                foreach(var k in keys)
                {
                    int count=0;
                    void Take(InternationalTeam? t,string reason)
                    {
                        if(t is null||count>=slots[c][k]||used.Contains(t.Id)||!byId.ContainsKey(t.Id))return;
                        if(reason=="Clasificación liguera"&&d.LeagueCap is int cap&&leagueCount>=cap)return;
                        used.Add(t.Id);count++;
                        if(reason=="Clasificación liguera")leagueCount++;
                        result[k].Add(t with{Qualification=reason,Seed=Math.Round(points.GetValueOrDefault(t.Id)+(t.Attack+t.Defense)/20,3)});
                    }
                    foreach(var h in holders)
                    {
                        string target=h.Key=="CO"?"IL":"CL";
                        if(target==k&&h.Value.Region==c&&byId.TryGetValue(h.Value.Id,out var current))Take(current,"Campeón internacional vigente");
                    }
                    if(k=="IL")Take(d.Cup,"Campeón de copa regional");
                    // Champions is allocated first; an overlapping cup/Conference entitlement
                    // cannot force a club into a lower competition. Take skips used IDs,
                    // so the freed International slot rolls down the league.
                    foreach(var t in d.Ranked)Take(t,"Clasificación liguera");
                }
            }
            return result;
        }
        List<(string Region,string Key)> Deficits(Dictionary<string,List<InternationalTeam>> q)=>keys.SelectMany(k=>Regions.SelectMany(c=>
            Enumerable.Repeat((c,k),Math.Max(0,slots[c][k]-q[k].Count(t=>t.Region==c))))).ToList();
        var qual=Qualify();var missing=Deficits(qual);
        while(missing.Count>0&&Regions.All(domestic.ContainsKey))
        {
            bool moved=false;
            foreach(var (donor,k) in missing)
            {
                int max=slots.Values.Sum(s=>s[k])/4;
                foreach(var receiver in order.Where(c=>c!=donor&&slots[c][k]<max))
                {
                    slots[donor][k]--;slots[receiver][k]++;
                    var trial=Qualify();var after=Deficits(trial);
                    if(after.Count<missing.Count){qual=trial;missing=after;moved=true;break;}
                    slots[donor][k]++;slots[receiver][k]--;
                }
                if(moved)break;
            }
            if(!moved)throw new InvalidOperationException("No hay suficientes clubes elegibles de Primera para cubrir todas las plazas FIFP.");
        }
        return new(coeff,slots,qual,holders);
    }

    public static InternationalEdition Clubs(Gender gender,int year,int seed,Dictionary<string,DomesticQualification> domestic,IReadOnlyList<InternationalEdition> history)
    {
        if(!Regions.All(domestic.ContainsKey))throw new InvalidOperationException("Faltan federaciones para la edición FIFP.");
        var plan=ProjectClubs(gender,year,domestic,history);
        var keys=Keys(gender);var holders=plan.Holders;var qual=plan.Entrants;
        var edition=new InternationalEdition{Gender=gender,Year=year,Seed=seed,Coefficients=plan.Coefficients,Slots=plan.Slots};
        foreach(var k in keys)edition.Tournaments[k]=PlayClub(k,qual[k].ToArray(),year,new RandomSource($"fifp:{seed}:{gender}:{year}:{k}"));
        if(holders.Count>0)
        {
            // Retain the sporting entitlement, not the historical roster (which may
            // be absent in a Python archive). Use the same domestic snapshots
            // as the other competitions of this edition.
            InternationalTeam CurrentHolder(string key)
            {
                var holder=holders[key];
                return domestic[holder.Region].Eligible.SingleOrDefault(t=>t.Id==holder.Id)
                    ??throw new InvalidOperationException($"Supercopa Mundial {year}: el campeón {holder.Name} ({holder.Region}, {holder.Id}) no está inscrito en el curso doméstico de referencia.");
            }
            var a=CurrentHolder("CL");var b=CurrentHolder("IL");
            var sc=new InternationalTournament{Key="SC",Entrants=[a,b]};
            var runner=new TournamentRunner(sc,new RandomSource($"supercup:{seed}:{gender}:{year}"));
            sc.Champion=runner.Single(a,b,"Final",new DateOnly(year,8,19),Venues[year%9]);sc.RunnerUp=sc.Champion==a.Id?b.Id:a.Id;
            edition.Tournaments["SC"]=sc;
        }
        foreach(var c in Regions)
        {
            var entrants=keys.SelectMany(k=>edition.Tournaments[k].Entrants.Where(t=>t.Region==c).Select(t=>(k,t))).ToArray();
            edition.Contribution[c]=entrants.Length==0?0:Math.Round(entrants.Average(x=>edition.Tournaments[x.k].ClubPoints.GetValueOrDefault(x.t.Id)),3);
        }
        return edition;
    }

    private static Dictionary<string,InternationalTeam[]> Draw(InternationalTeam[] entrants,RandomSource rng)
    {
        int n=entrants.Length/4;
        if(entrants.Length%4!=0||entrants.GroupBy(t=>t.Region).Any(g=>g.Count()>n))throw new InvalidOperationException("Sorteo de grupos imposible.");
        var sorted=entrants.OrderByDescending(t=>t.Seed).ThenBy(t=>t.Id,StringComparer.Ordinal).ToArray();
        for(int attempt=0;attempt<200;attempt++)
        {
            var groups=Enumerable.Range(0,n).Select(_=>new List<InternationalTeam>()).ToArray();
            bool ok=true;
            for(int pot=0;pot<4;pot++)
            {
                var remaining=sorted.Skip(pot*n).Take(n).ToList();rng.Shuffle(remaining);
                bool Place(List<InternationalTeam> todo,List<int> free)
                {
                    if(todo.Count==0)return true;
                    var t=todo.OrderBy(x=>free.Count(i=>groups[i].All(a=>a.Region!=x.Region))).First();
                    var options=free.Where(i=>groups[i].All(a=>a.Region!=t.Region)).ToList();rng.Shuffle(options);
                    foreach(var i in options)
                    {
                        groups[i].Add(t);
                        if(Place(todo.Where(x=>x.Id!=t.Id).ToList(),free.Where(j=>j!=i).ToList()))return true;
                        groups[i].RemoveAt(groups[i].Count-1);
                    }
                    return false;
                }
                if(!Place(remaining,Enumerable.Range(0,n).ToList())){ok=false;break;}
            }
            if(ok)return groups.Select((g,i)=>(g,i)).ToDictionary(x=>((char)('A'+x.i)).ToString(),x=>x.g.ToArray());
        }
        throw new InvalidOperationException("No se encontró un sorteo válido con los bombos fijados.");
    }
    private static IEnumerable<Standing> Best(IEnumerable<Standing> rows)=>rows.OrderByDescending(t=>t.Points).ThenByDescending(t=>t.GoalDifference).ThenByDescending(t=>t.GoalsFor).ThenBy(t=>t.TeamId,StringComparer.Ordinal);
    private static InternationalTournament PlayClub(string key,InternationalTeam[] entrants,int year,RandomSource rng)
    {
        var tournament=new InternationalTournament{Key=key,Entrants=entrants};var runner=new TournamentRunner(tournament,rng);
        var groups=Draw(entrants,rng);int offset=key=="CL"?0:key=="IL"?1:2;
        runner.GroupPhase(groups,new DateOnly(year,9,8).AddDays(offset),14,2,false);
        var byId=entrants.ToDictionary(t=>t.Id);var groupOf=groups.SelectMany(g=>g.Value.Select(t=>(t.Id,g.Key))).ToDictionary(x=>x.Id,x=>x.Key);
        var first=tournament.Tables.Values.Select(t=>t[0]).ToList();var second=tournament.Tables.Values.Select(t=>t[1]).ToList();
        if(first.Count==6)
        {
            var ordered=Best(second).ToArray();first.AddRange(ordered.Take(2));second=ordered.Skip(2).Concat(Best(tournament.Tables.Values.Select(t=>t[2])).Take(4)).ToList();
        }
        List<(InternationalTeam,InternationalTeam)>? Pair(List<InternationalTeam> a,List<InternationalTeam> b,bool avoid)
        {
            if(a.Count==0)return [];
            bool Good(InternationalTeam x,InternationalTeam y)=>groupOf[x.Id]!=groupOf[y.Id]&&(!avoid||x.Region!=y.Region);
            var x=a.OrderBy(t=>b.Count(o=>Good(t,o))).First();var opts=b.Where(t=>Good(x,t)).ToList();rng.Shuffle(opts);
            foreach(var y in opts)if(Pair(a.Where(t=>t.Id!=x.Id).ToList(),b.Where(t=>t.Id!=y.Id).ToList(),avoid) is {} rest){rest.Insert(0,(x,y));return rest;}
            return null;
        }
        var high=first.Select(t=>byId[t.TeamId]).ToList();var low=second.Select(t=>byId[t.TeamId]).ToList();
        var pairs=Pair(high,low,true)??Pair(high,low,false)??throw new InvalidOperationException("No se pudo completar el sorteo de octavos.");
        var bonus=entrants.ToDictionary(t=>t.Id,_=>0d);foreach(var (a,b) in pairs){bonus[a.Id]+=4;bonus[b.Id]+=4;}
        foreach(var (stage,month,day) in new[]{("Octavos",2,9),("Cuartos",3,9),("Semifinales",4,6)})
        {
            var winners=pairs.Select(p=>byId[runner.Two(p.Item1,p.Item2,stage,new DateOnly(year+1,month,day).AddDays(offset))]).ToList();
            foreach(var w in winners)bonus[w.Id]+=2;rng.Shuffle(winners);
            pairs=Enumerable.Range(0,winners.Count/2).Select(i=>(winners[i*2],winners[i*2+1])).ToList();
        }
        var final=pairs.Single();tournament.Champion=runner.Single(final.Item1,final.Item2,"Final",new DateOnly(year+1,5,19).AddDays(offset),Venues[(year+offset)%9]);
        tournament.RunnerUp=tournament.Champion==final.Item1.Id?final.Item2.Id:final.Item1.Id;bonus[tournament.Champion]+=3;
        foreach(var m in tournament.Matches)
        {
            if(m.HomeGoals>=m.AwayGoals)bonus[m.HomeId]+=m.HomeGoals==m.AwayGoals?1:2;
            if(m.AwayGoals>=m.HomeGoals)bonus[m.AwayId]+=m.HomeGoals==m.AwayGoals?1:2;
        }
        double weight=key=="CL"?1.5:key=="IL"?1:.75;
        tournament.ClubPoints=bonus.ToDictionary(x=>x.Key,x=>Math.Round(x.Value*weight,3));
        return tournament;
    }

    public static Dictionary<string,double> NationalRanking(Gender gender,IEnumerable<InternationalEdition> history)
    {
        var rating=InitialNations(gender).SelectMany(x=>x).Select((c,i)=>(c,i)).ToDictionary(x=>x.c,x=>1800d-30*x.i);
        foreach(var (m,k) in history.SelectMany(e=>e.Tournaments.Values).Where(t=>t.Key is "WC" or "NL")
            .SelectMany(t=>t.Matches.Select(m=>(m,t.Key))).OrderBy(x=>x.m.Date))
        {
            var (a,b)=(m.HomeId,m.AwayId);
            double expected=1/(1+Math.Pow(10,(rating[b]-rating[a]-(m.Neutral?0:55))/400));
            double score=m.HomeGoals==m.AwayGoals?.5:m.HomeGoals>m.AwayGoals?1:0;
            var delta=(k=="WC"?40:25)*(score-expected);rating[a]+=delta;rating[b]-=delta;
        }
        return rating;
    }

    public static InternationalEdition Nations(string kind,Gender gender,int year,int seed,InternationalTeam[] teams,IReadOnlyList<InternationalEdition> history)
    {
        var rng=new RandomSource($"{kind}:{gender}:{year}:{seed}");
        var rating=NationalRanking(gender,history.Where(e=>e.Year<year));
        teams=teams.OrderByDescending(t=>rating[t.Id]).ThenBy(t=>t.Id,StringComparer.Ordinal).ToArray();
        var edition=new InternationalEdition{Kind=kind,Gender=gender,Year=year,Seed=seed};
        var t=new InternationalTournament{Key=kind=="worldcup"?"WC":"NL",Entrants=teams};
        var runner=new TournamentRunner(t,rng);var byId=teams.ToDictionary(t=>t.Id);
        if(kind=="worldcup")
        {
            var pots=Enumerable.Range(0,3).Select(i=>teams.Skip(i*3).Take(3).ToList()).ToArray();
            foreach(var pot in pots)rng.Shuffle(pot);
            var groups=Enumerable.Range(0,3).ToDictionary(i=>((char)('A'+i)).ToString(),i=>pots.Select(p=>p[i]).ToArray());
            var venue=Venues[year%9];
            runner.GroupPhase(groups,new DateOnly(year,6,10),4,1,true,venue);
            var best=Best(t.Tables.Values.Select(g=>g[1])).First();
            var other=t.Tables.Where(g=>g.Key!=best.Group).Select(g=>g.Value[0].TeamId).ToList();rng.Shuffle(other);
            var a=other[0];var rest=t.Tables.Values.Select(g=>g[0].TeamId).Where(id=>id!=a).ToArray();
            var x=runner.Single(byId[a],byId[best.TeamId],"Semifinal",new DateOnly(year,6,25),venue);
            var y=runner.Single(byId[rest[0]],byId[rest[1]],"Semifinal",new DateOnly(year,6,25),venue);
            t.Champion=runner.Single(byId[x],byId[y],"Final",new DateOnly(year,6,30),venue);t.RunnerUp=t.Champion==x?y:x;
        }
        else
        {
            var divisions=history.Where(e=>e.Kind=="nations"&&e.Year<year).OrderBy(e=>e.Year).LastOrDefault()?.NextLeagues??InitialNations(gender);
            runner.GroupPhase(divisions.Select((g,i)=>(g,i)).ToDictionary(x=>((char)('A'+x.i)).ToString(),x=>x.g.Select(c=>byId[c]).ToArray()),new DateOnly(year,9,2),14,2,false);
            var a=t.Tables["A"].Select(x=>x.TeamId).ToArray();var b=t.Tables["B"].Select(x=>x.TeamId).ToArray();var c=t.Tables["C"].Select(x=>x.TeamId).ToArray();
            edition.NextLeagues=[[a[0],a[1],b[0]],[a[2],b[1],c[0]],[b[2],c[1],c[2]]];t.Champion=a[0];t.RunnerUp=a[1];
        }
        edition.Tournaments[t.Key]=t;return edition;
    }

    private sealed class TournamentRunner(InternationalTournament tournament,RandomSource rng)
    {
        private readonly CompetitionMatchState _matchState=new(DisciplinePolicy.International(tournament.Key));
        private InternationalGame Play(InternationalTeam h,InternationalTeam a,string stage,DateOnly date,bool neutral,string? group=null,int leg=0,bool knockout=false,string? venue=null)
        {
            var f=new Fixture{HomeId=h.Id,AwayId=a.Id};
            static CourseTeam Team(InternationalTeam t)=>new(){TeamId=t.Id,Attack=t.Attack,Defense=t.Defense};
            var report=_matchState.Play(f,Team(h),Team(a),h.Squad,a.Squad,rng,knockout,neutral);
            var m=new InternationalGame(tournament.Matches.Count+1,h.Id,a.Id,f.HomeGoals!.Value,f.AwayGoals!.Value,f.HomePenalties,f.AwayPenalties,
                stage,group,leg,null,null,knockout?(f.HomeGoals>f.AwayGoals||(f.HomeGoals==f.AwayGoals&&f.HomePenalties>f.AwayPenalties)?h.Id:a.Id):null,neutral,date,report,venue);
            tournament.Matches.Add(m);return m;
        }
        public void GroupPhase(Dictionary<string,InternationalTeam[]> groups,DateOnly start,int interval,int legs,bool neutral,string? venue=null)
        {
            foreach(var (g,teams) in groups)
            {
                tournament.Groups[g]=teams.Select(t=>t.Id).ToArray();
                var rows=teams.ToDictionary(t=>t.Id,t=>new Standing{TeamId=t.Id,Group=g});
                var list=Fixtures.RoundRobin(Guid.Empty,teams.Select(t=>new CourseTeam{TeamId=t.Id,Group=g}).ToArray(),legs);
                var byId=teams.ToDictionary(t=>t.Id);
                foreach(var f in list)
                {
                    var m=Play(byId[f.HomeId],byId[f.AwayId],"Grupos",start.AddDays(interval*(f.Matchday-1)),neutral,g,venue:venue);
                    LeagueTable.Apply(rows[m.HomeId],rows[m.AwayId],m.HomeGoals,m.AwayGoals);
                }
                tournament.Tables[g]=LeagueTable.Rank(rows.Values).ToArray();
            }
        }
        public string Single(InternationalTeam a,InternationalTeam b,string stage,DateOnly date,string venue)=>Play(a,b,stage,date,true,knockout:true,venue:venue).Winner!;
        public string Two(InternationalTeam high,InternationalTeam low,string stage,DateOnly date)
        {
            var a=Play(low,high,stage,date,false,leg:1);var b=Play(high,low,stage,date.AddDays(7),false,leg:2);
            int h=a.AwayGoals+b.HomeGoals,l=a.HomeGoals+b.AwayGoals;int? hp=null,lp=null;
            if(h==l)
            {
                var result=MatchEngine.Shootout(b.Report,rng);
                hp=result.Home;lp=result.Away;b=b with{Report=result.Report};
            }
            string winner=h>l||(h==l&&hp>lp)?high.Id:low.Id;
            tournament.Matches[^1]=b with{AggregateHome=h,AggregateAway=l,HomePenalties=hp,AwayPenalties=lp,Winner=winner};
            return winner;
        }
    }
}
