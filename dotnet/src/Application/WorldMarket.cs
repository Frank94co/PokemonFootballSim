using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;
public static class WorldMarket
{
    public static string Nation(Player p,string fallback)
    {
        if(p.Nationality is {} n&&Catalog.Federations.Any(f=>f.Code==n))return n;
        string prefix=p.Id.Split('-',2)[0];
        return Catalog.Federations.Any(f=>f.Code==prefix)?prefix:fallback;
    }
    private sealed record Club(Course Course,CourseTeam Team,ManagementState State,List<Player> Roster)
    {
        public ClubFund Fund=>State.Funds[Team.TeamId];
        public AnnualAccount Account=>State.Accounts[Team.TeamId];
        public long Wages {get;set;}
        public long Budget=>Math.Max(0,Math.Min(Fund.TransferLimit-Account.TransfersOut-Account.ForeignTransfersOut,Fund.Balance-Fund.CashReserve-(long)(Fund.Debt*.27)));
    }
    private static Player Copy(Player p,Club dest,int number,string origin)=>new(){CourseId=dest.Course.Id,Id=p.Id,TeamId=dest.Team.TeamId,Number=number,FirstName=p.FirstName,LastName=p.LastName,Nationality=Nation(p,origin),Position=p.Position,BirthYear=p.BirthYear,Overall=p.Overall};
    private static long Quote(Club c,Player p)=>Math.Max(120,(long)(c.Fund.PayrollLimit/25d*Math.Clamp(p.Overall/65,.45,1.5)*.88));
    private static bool Eligible(Club c)=>c.Team.ParentId is null&&c.Fund.Status=="Solvente"&&!(c.Course.Region=="PAL"&&c.Team.Name.StartsWith("Athletic Club Hozkailu",StringComparison.Ordinal));
    private static Dictionary<Guid,ManagementState> ReadyStates(IReadOnlyList<Course> courses,int year)
    {
        if(courses.Any(c=>c.Year!=year||c.Status!=CourseStatus.Ready||c.Fixtures.Any(f=>f.Played)||c.ManagementJson is null))
            throw new InvalidOperationException("Hay cursos iniciados o sin cierre de gestión; no se puede reabrir esta ventana.");
        var states=courses.ToDictionary(c=>c.Id,ManagementEngine.Read);
        if(states.Values.Any(s=>s.SettledYear!=year-1))
            throw new InvalidOperationException("Hay cursos iniciados o sin cierre de gestión; no se puede reabrir esta ventana.");
        return states;
    }
    public static WorldWindow Run(IReadOnlyList<Course> courses,int year,Gender gender,IReadOnlyDictionary<string,NamePool> names,CancellationToken ct=default)
    {
        var states=ReadyStates(courses,year);
        if(courses.Count!=9||courses.Any(c=>c.Gender!=gender)||courses.Select(c=>c.Region).Distinct().Count()!=9)throw new InvalidOperationException("Se necesitan las nueve federaciones de la rama.");
        var clubs=new List<Club>();
        foreach(var c in courses)
        {
            var s=states[c.Id];s.InternationalMarket=new MarketWindowAudit();
            var squads=c.Players.GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>g.ToList());
            // Include all contracts owned by the club, including loaned-out
            // players, exactly as the former payroll scan did.
            var payroll=s.Contracts.Values.GroupBy(x=>x.OwnerId).ToDictionary(g=>g.Key,g=>g.Sum(x=>x.Wage));
            clubs.AddRange(c.Teams.Where(t=>t.ParentId is null&&s.Accounts.ContainsKey(t.TeamId))
                .Select(t=>new Club(c,t,s,squads[t.TeamId]){Wages=payroll.GetValueOrDefault(t.TeamId)}));
        }
        var starters=clubs.ToDictionary(c=>c.Team.TeamId,c=>MatchEngine.Select(c.Team.TeamId,c.Roster).Starting.Select(p=>p.Id).ToHashSet());
        var traded=states.Values.SelectMany(s=>s.Movements.Where(m=>m.Kind is "Traspaso" or "Agente libre" or "Cantera" or "Retorno de cesión" or "Cesión").Select(m=>m.PlayerId)).ToHashSet();
        bool Owned(Club c,Player p)=>c.State.Contracts.TryGetValue(p.Id,out var contract)&&contract.OwnerId==c.Team.TeamId;
        var offers=clubs.SelectMany(c=>c.Roster.Where(p=>Owned(c,p)&&!traded.Contains(p.Id)&&year-p.BirthYear<=33).Select(p=>(Club:c,Player:p)))
            .GroupBy(x=>x.Player.Position).ToDictionary(g=>g.Key,g=>g.OrderByDescending(x=>x.Player.Overall).ThenBy(x=>x.Player.Id,StringComparer.Ordinal).ToArray());
        var agents=courses.SelectMany(c=>states[c.Id].FreeAgents.Select(a=>(Course:c,Agent:a))).GroupBy(x=>x.Agent.Player.Position)
            .ToDictionary(g=>g.Key,g=>g.OrderByDescending(x=>x.Agent.Player.Overall).ThenBy(x=>x.Agent.Player.Id,StringComparer.Ordinal).ToArray());
        var sold=new Dictionary<string,int>();
        var result=new WorldWindow{Year=year,Kind=gender.ToString()};
        static string Label(Player p)=>p.FirstName+" "+p.LastName;
        void Debit(Club c,long amount){c.Fund.Balance-=amount;c.Account.Closing=c.Account.CalculatedClosing;}
        void Credit(Club c,long amount){c.Fund.Balance+=amount;c.Account.Closing=c.Account.CalculatedClosing;}
        void Release(Club c,Player p,long severance)
        {
            c.Roster.Remove(p);c.Course.Players.Remove(p);c.Wages-=c.State.Contracts[p.Id].Wage;c.State.Contracts.Remove(p.Id);traded.Add(p.Id);
            c.State.FreeAgents.Add(new(new Player{Id=p.Id,FirstName=p.FirstName,LastName=p.LastName,Nationality=Nation(p,c.Course.Region),Position=p.Position,BirthYear=p.BirthYear,Overall=p.Overall,CourseId=c.Course.Id},year,c.Team.TeamId));
            c.Account.Severance+=severance;Debit(c,severance);
            c.State.Movements.Add(new(p.Id,Label(p),"Rescisión interregional",c.Team.TeamId,null));
        }
        void Hire(Club c,Player p,int number,string origin,long salary)
        {
            var n=Copy(p,c,number,origin);c.Course.Players.Add(n);c.Roster.Add(n);
            c.State.Contracts[n.Id]=new(n.Id,c.Team.TeamId,year,year+3,salary);c.Wages+=salary;traded.Add(n.Id);
        }
        void Adjust(Club c,double before)
        {
            double delta=Math.Clamp((c.Roster.Average(p=>p.Overall)-before)*.45,-2,2);
            c.Team.Attack=Math.Clamp(c.Team.Attack+delta,25,99);c.Team.Defense=Math.Clamp(c.Team.Defense+delta,25,99);
            starters[c.Team.TeamId]=MatchEngine.Select(c.Team.TeamId,c.Roster).Starting.Select(p=>p.Id).ToHashSet();
        }
        foreach(var c in clubs.OrderBy(c=>c.Team.Division).ThenBy(c=>c.Team.TeamId,StringComparer.Ordinal))
        {
            ct.ThrowIfCancellationRequested();
            var audit=c.State.InternationalMarket!;
            audit.Considered++;
            bool ambitious=c.Fund.OwnerType!="Asociación"||(c.Fund.Debt==0&&c.Fund.Balance>=1.8*c.Fund.ExpectedRevenue);
            bool promoted=c.Team.Division<c.Account.Division;
            if(!Eligible(c)||c.Team.Division>(ambitious?5:4))continue;
            audit.EligibleBuyers++;
            if(c.Budget<=0)audit.NoBudget++;
            int limit=c.Team.Division<=2?3:c.Team.Division<=3?2:1;
            if(ambitious||promoted)limit=Math.Min(4,limit+1);
            int arrivals=0;
            var rng=new RandomSource($"world-market:{c.Course.Seed}:{year}:{c.Team.TeamId}");
            for(int attempt=0;attempt<limit;attempt++)
            {
                ct.ThrowIfCancellationRequested();
                long payroll=c.Wages;int foreign=c.Roster.Count(p=>Nation(p,c.Course.Region)!=c.Course.Region);
                // Consider the weakest reserve at every position, not just one position.
                var currentXI=starters[c.Team.TeamId]; // Adjust refreshes after every roster change
                var needs=c.Roster.Where(p=>Owned(c,p)&&!currentXI.Contains(p.Id)&&!traded.Contains(p.Id))
                    .GroupBy(p=>p.Position).Select(g=>g.OrderBy(p=>p.Overall).ThenBy(p=>p.Id,StringComparer.Ordinal).First())
                    .OrderBy(p=>p.Overall).ThenBy(p=>p.Id,StringComparer.Ordinal).ToArray();
                bool bought=false;
                // The transfer strategy varies with club resources, but neither channel is mandatory.
                bool paidFirst=rng.NextDouble()<(ambitious ? .80 : .65);
                foreach(var paid in new[]{paidFirst,!paidFirst})
                {
                    foreach(var weak in needs)
                    {
                        var contract=c.State.Contracts[weak.Id];
                        long severance=contract.Wage*Math.Max(0,contract.EndYear-year)/4;
                        int improvement=c.Team.Division<=2?3:2;
                        bool CanHire(Player p,string origin)
                        {
                            if(p.Overall<weak.Overall+improvement||traded.Contains(p.Id))return false;
                            if(foreign-(Nation(weak,c.Course.Region)!=c.Course.Region?1:0)+(Nation(p,origin)!=c.Course.Region?1:0)>Math.Max(5,foreign))
                            {audit.ForeignLimitRejected++;return false;}
                            if(payroll-contract.Wage+Quote(c,p)>Math.Max(c.Fund.PayrollLimit,payroll))
                            {audit.PayrollRejected++;return false;}
                            return true;
                        }
                        if(severance>c.Budget){audit.LiquidityRejected++;continue;}
                        double before=c.Roster.Average(p=>p.Overall);
                        if(!paid)
                        {
                            var agent=(agents.GetValueOrDefault(weak.Position)??[]).FirstOrDefault(x=>x.Course.Region!=c.Course.Region&&year-x.Agent.Player.BirthYear<=33&&
                                !traded.Contains(x.Agent.Player.Id)&&states[x.Course.Id].FreeAgents.Contains(x.Agent)&&CanHire(x.Agent.Player,x.Course.Region));
                            if(agent.Agent is null)continue;
                            var p=agent.Agent.Player;states[agent.Course.Id].FreeAgents.Remove(agent.Agent);
                            Release(c,weak,severance);Hire(c,p,weak.Number,agent.Course.Region,Quote(c,p));
                            var move=new MarketMovement(p.Id,Label(p),"Agente libre interregional",agent.Agent.LastTeam,c.Team.TeamId);
                            c.State.Movements.Add(move);states[agent.Course.Id].Movements.Add(move);
                            result.FreeSignings++;audit.FreePurchases++;Adjust(c,before);bought=true;
                        }
                        else
                        {
                            foreach(var (seller,p) in offers.GetValueOrDefault(weak.Position)??[])
                            {
                                if(p.Overall<weak.Overall+improvement)break;
                                if(seller.Course.Region==c.Course.Region||sold.GetValueOrDefault(seller.Team.TeamId)>=2||traded.Contains(p.Id)||!seller.Roster.Contains(p))continue;
                                bool starter=starters[seller.Team.TeamId].Contains(p.Id);
                                var sc=seller.State.Contracts[p.Id];
                                // A starter is negotiable for a sufficiently stronger destination,
                                // an expiring contract, or a seller under financial pressure.
                                if(starter&&seller.Fund.Status=="Solvente"&&sc.EndYear>year+1&&c.Team.Attack<seller.Team.Attack+5)continue;
                                if(!CanHire(p,seller.Course.Region))continue;
                                long sellerBase=ManagementEngine.Tier(seller.Course.Region,gender,seller.Team.Division);
                                double relative=Math.Clamp(Math.Pow(sellerBase/1500000d,.35),.16,1.15);
                                double term=Math.Clamp(.55+.15*(sc.EndYear-year),.65,1.20);
                                double age=year-p.BirthYear>=30 ? .70 : 1;
                                long fee=Math.Max(250,(long)Math.Min(460*Math.Pow(Math.Max(15,p.Overall)/25,5)*relative*term*age*(starter?1.35:1)*(seller.Fund.Status=="Solvente"?1:.8),sellerBase*(starter ? .32 : .22)));
                                if(fee+severance>c.Budget){audit.LiquidityRejected++;continue;}
                                double sellerBefore=seller.Roster.Average(x=>x.Overall);
                                Release(c,weak,severance);seller.Roster.Remove(p);seller.Course.Players.Remove(p);seller.Wages-=sc.Wage;seller.State.Contracts.Remove(p.Id);
                                Hire(c,p,weak.Number,seller.Course.Region,Quote(c,p));
                                c.Account.ForeignTransfersOut+=fee;Debit(c,fee);seller.Account.ForeignTransfersIn+=fee;Credit(seller,fee);
                                var move=new MarketMovement(p.Id,Label(p),"Traspaso interregional",seller.Team.TeamId,c.Team.TeamId,fee);
                                c.State.Movements.Add(move);seller.State.Movements.Add(move);
                                int sale=sold.GetValueOrDefault(seller.Team.TeamId)+1;sold[seller.Team.TeamId]=sale;
                                var pool=names[seller.Course.Region];var replacementRng=new RandomSource($"international-replacement:{seller.Course.Seed}:{year}:{seller.Team.TeamId}:{sale}");
                                var junior=new Player{Id=$"{seller.Team.TeamId}:X{year}:{sale}",FirstName=replacementRng.Pick(gender==Gender.M?pool.Male:pool.Female),LastName=replacementRng.Pick(pool.Surnames),Nationality=seller.Course.Region,Position=p.Position,BirthYear=year-18,Overall=Math.Round(Math.Clamp(sellerBefore-5-replacementRng.NextDouble()*9,25,79),1)};
                                Hire(seller,junior,p.Number,seller.Course.Region,Math.Min(sc.Wage,Quote(seller,junior)));seller.State.Movements.Add(new(junior.Id,Label(junior),"Cantera",null,seller.Team.TeamId));
                                result.Transfers++;result.Volume+=fee;audit.PaidPurchases++;seller.State.InternationalMarket!.PaidSales++;
                                Adjust(c,before);Adjust(seller,sellerBefore);bought=true;break;
                            }
                        }
                        if(bought)break;
                    }
                    if(bought)break;
                }
                if(!bought){audit.NoCandidate++;break;}
                arrivals++;
            }
            if(arrivals>0)audit.BuyersActive++;else audit.NoDeal++;
        }
        foreach(var c in courses)
        {
            var s=states[c.Id];ManagementEngine.Validate(c,s);
            c.ManagementJson=ManagementEngine.Write(s);
        }
        foreach(var group in clubs.GroupBy(c=>c.Course.Id))
        {
            var payroll=states[group.Key].Contracts.Values.GroupBy(x=>x.OwnerId).ToDictionary(g=>g.Key,g=>g.Sum(x=>x.Wage));
            if(group.Any(c=>c.Wages!=payroll.GetValueOrDefault(c.Team.TeamId)))
                throw new InvalidOperationException("Nómina del mercado interregional descuadrada.");
        }
        var allIds=courses.SelectMany(c=>c.Players).Select(p=>p.Id).ToArray();
        var freeIds=states.Values.SelectMany(s=>s.FreeAgents).Select(a=>a.Player.Id).ToArray();
        if(allIds.Distinct().Count()!=allIds.Length||freeIds.Distinct().Count()!=freeIds.Length||allIds.Intersect(freeIds).Any())
            throw new InvalidOperationException("Futbolista duplicado entre regiones.");
        if(states.Values.SelectMany(s=>s.Accounts.Values).Sum(a=>a.ForeignTransfersIn)!=states.Values.SelectMany(s=>s.Accounts.Values).Sum(a=>a.ForeignTransfersOut))throw new InvalidOperationException("Mercado interregional descuadrado.");
        result.Detail=$"{result.Transfers} traspasos, {result.FreeSignings} agentes libres; {result.Volume:N0} créditos.";return result;
    }
    public static WorldWindow Consolidate(IReadOnlyList<Course> courses,int year,CancellationToken ct=default)
    {
        var states=ReadyStates(courses,year);
        if(courses.Count!=18||courses.Select(c=>(c.Region,c.Gender)).Distinct().Count()!=18)throw new InvalidOperationException("Se necesitan los 18 circuitos.");
        var result=new WorldWindow{Year=year,Kind="institutions"};
        foreach(var g in courses.SelectMany(c=>c.Teams.Where(t=>states[c.Id].Accounts.ContainsKey(t.TeamId)).Select(t=>(Course:c,Team:t,State:states[c.Id]))).GroupBy(x=>(x.Course.Region,x.Team.InstitutionId)).Where(g=>g.Count()>1))
        {
            ct.ThrowIfCancellationRequested();result.Reviews++;
            foreach(var target in g.OrderBy(x=>x.State.Funds[x.Team.TeamId].Balance))
            {
                var tf=target.State.Funds[target.Team.TeamId];
                if(tf.Balance>=0)continue;
                foreach(var donor in g.Where(d=>d.Team.TeamId!=target.Team.TeamId))
                {
                    var df=donor.State.Funds[donor.Team.TeamId];
                    if(df.Status!="Solvente"||df.Debt>0)continue;
                    long available=Math.Max(0,df.Balance-Math.Max(df.CashReserve*2,df.PayrollLimit));
                    long amount=Math.Min(-tf.Balance,Math.Min(available,df.ExpectedRevenue/4));
                    if(amount<=0)continue;
                    df.Balance-=amount;tf.Balance+=amount;
                    var da=donor.State.Accounts[donor.Team.TeamId];var ta=target.State.Accounts[target.Team.TeamId];da.InternalOut+=amount;ta.InternalIn+=amount;
                    da.Closing=da.CalculatedClosing;ta.Closing=ta.CalculatedClosing;
                    donor.State.Events.Add(new(donor.Team.TeamId,"Apoyo institucional",$"{amount:N0} créditos a {target.Team.Name}"));
                    target.State.Events.Add(new(target.Team.TeamId,"Apoyo institucional",$"{amount:N0} créditos de {donor.Team.Name}"));
                    result.Volume+=amount;
                }
            }
        }
        foreach(var c in courses)c.ManagementJson=ManagementEngine.Write(states[c.Id]);
        if(states.Values.SelectMany(s=>s.Accounts.Values).Sum(a=>a.InternalIn)!=states.Values.SelectMany(s=>s.Accounts.Values).Sum(a=>a.InternalOut))throw new InvalidOperationException("Apoyo institucional descuadrado.");
        result.Detail=$"{result.Reviews} instituciones con varias secciones revisadas, {result.Volume:N0} créditos de apoyo interno.";return result;
    }
}
