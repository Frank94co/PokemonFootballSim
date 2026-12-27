using System.Text.Json;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

public static class ManagementEngine
{
    private static readonly Dictionary<string,double> Factors=new(){{"PAL",1.25},{"GAL",1.25},{"KAL",1.05},{"TES",1.05},{"JHT",.90},{"KNT",.90},{"SIN",.85},{"HON",.80},{"ALO",.45}};
    public static long Tier(string region,Gender gender,int d)=>Math.Max(20000,(long)(2800000*Factors[region]*(gender==Gender.M?1:region=="TES"?1:region=="PAL"?.80:.70)*Math.Pow(.47,d-1)));
    private static long Wage(Course c,CourseTeam t,Player p)=>Math.Max(120,(long)(Tier(c.Region,c.Gender,t.Division)*(t.Division>=5?.018:.022)*(.5+p.Overall/100)));
    public static ManagementState Read(Course c)=>c.ManagementJson is null?Initial(c):JsonSerializer.Deserialize<ManagementState>(c.ManagementJson)??throw new InvalidDataException("Gestión inválida.");
    public static string Write(ManagementState state)=>JsonSerializer.Serialize(state);
    private static ClubFund Fund(Course c,CourseTeam t)
    {
        var r=new RandomSource($"fund:{c.Seed}:{t.TeamId}");
        long b=Tier(c.Region,c.Gender,t.Division);
        double support=Math.Clamp(.70+t.Attack/160+r.NextDouble()*.35,.75,1.65);
        bool magnate=t.ParentId is null&&t.Name.Contains("Corona Dorada",StringComparison.OrdinalIgnoreCase);
        bool privateOwner=t.ParentId is null&&(t.Name is "SC Porygon d'Illumis" or "JS Mozheim" or "Dragapult City FC" or "Coalossal Wanderers FC" or "Circhester Rovers FC");
        double capital=magnate?2.8:.75+r.NextDouble()*.7;
        bool fragile=r.NextDouble()<.09;
        if(fragile&&!magnate)capital=.12+r.NextDouble()*.18;
        return new ClubFund{Balance=(long)(b*capital),Founded=c.Year,Support=support,AcademyLevel=t.City=="Malva"?5:r.Next(1,5),
            CommercialEfficiency=fragile?.58+r.NextDouble()*.17:.86+r.NextDouble()*.30,CostPressure=fragile?1.24+r.NextDouble()*.23:.88+r.NextDouble()*.25,
            OwnerType=magnate?"Magnate":privateOwner?"Privado":"Asociación",OwnerName=magnate?"Consorcio de Pown Hills":t.Name=="SC Porygon d'Illumis"&&privateOwner?"Naria":privateOwner?"Propiedad privada (simulada)":"Asamblea de socios",
            OwnerReserve=magnate?b*8:privateOwner?b*3:0,
            ExpectedRevenue=b,PayrollLimit=(long)(b*.64),TransferLimit=(long)(b*.17),CashReserve=(long)(b*.35)};
    }
    private static Employment Sign(Course c,CourseTeam t,Player p,ClubFund fund,int? start=null)
    {
        var yr=start??c.Year;var rng=new RandomSource($"contract:{c.Seed}:{yr}:{p.Id}:{t.TeamId}");
        var reference=Wage(c,t,p);
        long rate=Math.Max((long)(reference*.55),Math.Min((long)(reference*2.6),(long)(fund.PayrollLimit/25d*Math.Clamp(p.Overall/65,.45,1.5)*(p.Number<=11?1.12:.88))));
        return new(p.Id,t.TeamId,yr,yr+rng.Next(2,5),Math.Max(120,rate));
    }
    public static ManagementState Initial(Course c)
    {
        var s=new ManagementState{Year=c.Year,LastWomenIntake=c.Year};
        foreach(var t in c.Teams.OrderBy(t=>t.TeamId,StringComparer.Ordinal))s.Funds[t.TeamId]=Fund(c,t);
        var teams=c.Teams.ToDictionary(t=>t.TeamId);
        foreach(var p in c.Players.OrderBy(p=>p.Id,StringComparer.Ordinal))
            s.Contracts[p.Id]=Sign(c,teams[p.TeamId],p,s.Funds[p.TeamId]);
        return s;
    }

    public static void Advance(Course previous,Course next,NamePool names,Action<Course,CourseTeam> generate,Course? male=null,CancellationToken ct=default,IReadOnlyList<FifpEdition>? international=null)
    {
        var old=Read(previous);
        var state=new ManagementState{Year=next.Year,SettledYear=previous.Year,LastWomenIntake=old.LastWomenIntake,SettledInternationalEditions=[..old.SettledInternationalEditions]};
        var intlIncome=InternationalIncome(previous,state,international??[]);
        var oldTeams=previous.Teams.ToDictionary(t=>t.TeamId);
        var priorQuality=previous.Players.GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>g.Average(p=>p.Overall));
        var rows=previous.Table.ToDictionary(t=>t.TeamId);
        // Wages follow employment, not registration; the borrower pays its share.
        var payroll=oldTeams.Keys.ToDictionary(id=>id,_=>0L);
        foreach(var p in previous.Players)
        {
            var contract=old.Contracts[p.Id];payroll[contract.OwnerId]+=contract.Wage;
        }
        foreach(var l in old.Loans){payroll[l.LenderId]-=l.WageShare;payroll[l.BorrowerId]+=l.WageShare;}
        var homeGames=previous.Fixtures.GroupBy(m=>m.HomeId).ToDictionary(g=>g.Key,g=>g.Count());
        var allGames=previous.Fixtures.SelectMany(m=>new[]{m.HomeId,m.AwayId}).GroupBy(id=>id).ToDictionary(g=>g.Key,g=>g.Count());
        var rankSizes=previous.Teams.GroupBy(t=>(t.Division,t.Group)).ToDictionary(g=>g.Key,g=>g.Count());
        var cupWinners=previous.Fixtures.Where(m=>m.Division==0&&m.Stage=="Final"&&m.Played).Select(m=>m.HomeGoals>m.AwayGoals||(m.HomeGoals==m.AwayGoals&&m.HomePenalties>m.AwayPenalties)?m.HomeId:m.AwayId).ToHashSet();
        var dest=next.Teams.ToDictionary(t=>t.TeamId);
        foreach(var t in previous.Teams.OrderBy(t=>t.TeamId,StringComparer.Ordinal))
        {
            ct.ThrowIfCancellationRequested();
            var f=old.Funds[t.TeamId];var b=Tier(previous.Region,previous.Gender,t.Division);
            var r=new RandomSource($"economy:{next.Seed}:{previous.Year}:{t.TeamId}");
            double rank=1-(rows[t.TeamId].Rank-1d)/Math.Max(1,rankSizes[(t.Division,t.Group)]-1);
            long M(double x)=>(long)(b*x);
            double demand=Math.Clamp(f.Support*(.76+.33*rank),.55,1.6);
            // Recurring revenue and expenditure are independent of transfer sales and borrowing.
            var a=new AnnualAccount{TeamId=t.TeamId,TeamName=t.Name,Division=t.Division,Opening=f.Balance,OpeningDebt=f.Debt,
                Gate=M(.40*demand*f.CommercialEfficiency*Math.Clamp(homeGames.GetValueOrDefault(t.TeamId)/18d,.55,1.45)),
                TV=M(.30+(t.Division<=2?.08:0)),Sponsors=M(.25*demand*f.CommercialEfficiency*(.85+.30*r.NextDouble())),Commercial=M(.12*demand*f.CommercialEfficiency),
                Prizes=M((rows[t.TeamId].Rank==1?.10:0)+(cupWinners.Contains(t.TeamId)?.14:0)),International=intlIncome.GetValueOrDefault(t.TeamId),
                Wages=payroll[t.TeamId],Operations=M((t.Division<=2?.28:.22)*f.CostPressure*(f.Status=="Intervenido"?.86:1)+(r.NextDouble()<.045?.15+r.NextDouble()*.20:0)),
                Facilities=M(.085+.007*f.AcademyLevel),Travel=M(.065*Math.Clamp(allGames.GetValueOrDefault(t.TeamId)/34d,.5,1.5)),
                Academy=M((t.City=="Malva"?.07:.04)+.006*f.AcademyLevel),Interest=(long)(f.Debt*.07+Math.Max(0,-f.Balance)*.05)};
            // Capital expenditure is discretionary, never funded by a rescue loan.
            int level=f.AcademyLevel;
            if(f.Balance>M(1.7)&&f.Debt==0&&a.Result>0)
            {
                a.CapitalExpenditure=Math.Min(Math.Max(0,a.Result/2),M(.25));
                if(level<6&&a.CapitalExpenditure>M(.10))level++;
            }
            long ownerReserve=f.OwnerReserve;
            if(f.OwnerType!="Asociación"&&a.CalculatedClosing<M(.30))
            {
                a.OwnerFunding=Math.Min(ownerReserve,Math.Min(M(.50),M(.30)-a.CalculatedClosing));
                ownerReserve-=a.OwnerFunding;
                if(a.OwnerFunding>0)state.Events.Add(new(t.TeamId,"Aporte del propietario",$"{a.OwnerFunding:N0} créditos de capital externo."));
            }
            a.Principal=Math.Min(f.Debt,Math.Min(Math.Max(0,a.Opening+a.Result+a.OwnerFunding),Math.Max(0,(long)(f.Debt*.20))));
            // Bank financing is capped; it is cash inflow but never revenue.
            long liquidity=a.CalculatedClosing;
            if(liquidity<M(.10)&&t.ParentId is null&&f.Status!="Intervenido"&&a.Result>-M(.35)&&liquidity>-M(.50))
                a.Borrowing=Math.Min(Math.Max(0,M(.85)-f.Debt+a.Principal),Math.Max(0,M(.10)-liquidity));
            if(f.OwnerType!="Asociación"&&f.Status=="Solvente"&&f.Debt==0&&a.Borrowing==0&&a.OwnerFunding==0&&a.CalculatedClosing>M(2))
            {
                a.Dividends=Math.Min(Math.Max(0,a.Result/10),a.CalculatedClosing-M(2));
                ownerReserve+=a.Dividends;
            }
            a.Closing=a.CalculatedClosing;a.ClosingDebt=f.Debt+a.Borrowing-a.Principal;
            state.Accounts[t.TeamId]=a;
            if(!dest.TryGetValue(t.TeamId,out var successor))continue;
            long nb=Tier(next.Region,next.Gender,successor.Division);
            bool warning=a.Closing<0||a.ClosingDebt>nb*.65||(a.Result<-b*.14&&a.Closing<b*.20)||(a.Wages>a.Recurring*.85&&a.Closing<b*.30);
            int distress=warning?f.DistressYears+1:Math.Max(0,f.DistressYears-1);
            var status=distress>=2?"Intervenido":distress>0||a.Closing<nb*.15?"Vulnerable":"Solvente";
            long projected=(long)Math.Clamp(.65*a.Recurring*Math.Clamp(Math.Pow((double)nb/b,.55),.45,2)+.35*nb,.45*nb,2.1*nb);
            long reserve=Math.Max((long)(.35*projected),(long)(.35*nb));
            long cash=Math.Max(0,a.Closing-reserve-(long)(a.ClosingDebt*.27));
            long nonpay=a.Operations+a.Academy+a.Facilities+a.Travel;
            long forecast=(long)(.55*nonpay*Math.Clamp((double)nb/b,.4,2.5)+.45*nb*.37);
            long cap=Math.Max((long)(projected*.30),Math.Min((long)(projected*.68),projected-forecast-(long)(projected*.06)));
            if(status=="Intervenido")cap=Math.Min(cap,(long)(projected*.48));else cap+=Math.Min((long)(projected*.08),cash/12);
            state.Funds[t.TeamId]=new ClubFund{Balance=a.Closing,Debt=a.ClosingDebt,DistressYears=distress,Status=status,Founded=f.Founded,
                Support=Math.Clamp(.96*f.Support+.04*(.85+.45*rank),.60,1.8),AcademyLevel=level,
                CommercialEfficiency=f.CommercialEfficiency,CostPressure=f.CostPressure,OwnerType=f.OwnerType,OwnerName=f.OwnerName,OwnerReserve=ownerReserve,
                ExpectedRevenue=projected,PayrollLimit=cap,CashReserve=reserve,
                TransferLimit=status=="Solvente"?Math.Min(cash,Math.Min((long)(nb*.40+cash*.12),(long)(projected*.65))):0};
            if(status!=f.Status)state.Events.Add(new(t.TeamId,"Estado económico",status));
        }
        // Financial dissolution only at the bottom, and only a stand-alone club.
        // Cap replacements at one per group per season; preserves sporting allocations.
        int bottom=next.Teams.Max(t=>t.Division);
        foreach(var group in next.Teams.Where(t=>t.Division==bottom).GroupBy(t=>t.Group).ToArray())
        {
            var bad=group.Where(t=>bottom>=2&&state.Funds.TryGetValue(t.TeamId,out var f)&&f.DistressYears>=3&&f.Balance<0&&
                t.ParentId is null&&!next.Teams.Any(x=>x.ParentId==t.TeamId||x.TeamId!=t.TeamId&&x.InstitutionId==t.InstitutionId)&&!(male?.Teams.Any(x=>x.InstitutionId==t.InstitutionId)??false))
                .OrderBy(t=>state.Funds[t.TeamId].Balance).ThenBy(t=>t.TeamId,StringComparer.Ordinal).FirstOrDefault();
            if(bad is null)continue;
            bool lugia=next.Region=="JHT"&&next.Gender==Gender.M&&!previous.Teams.Concat(next.Teams).Any(t=>t.Name=="Lugia FC");
            string id=$"{next.Region}-REF-{next.Gender}-{next.Year}-{state.Events.Count+1:0000}";
            var replacement=new CourseTeam{CourseId=next.Id,TeamId=id,InstitutionId=id,Name=lugia?"Lugia FC":$"{bad.Name} (refundación {next.Year})",City=bad.City,
                Division=bad.Division,Group=bad.Group,Territory=bad.Territory,Side=bad.Side,CupEligible=true,Attack=Math.Max(25,bad.Attack-8),Defense=Math.Max(25,bad.Defense-8)};
            next.Teams.Remove(bad);next.Teams.Add(replacement);state.Funds.Remove(bad.TeamId);
            state.Events.Add(new(bad.TeamId,"Disolución financiera",$"{bad.Name}: cierre por insolvencia; nueva institución con capital fundador externo.",id));
        }
        ExpandWomen(previous,next,state,male);
        foreach(var t in next.Teams)
        {
            if(!state.Funds.ContainsKey(t.TeamId)){state.Funds[t.TeamId]=Fund(next,t);state.Events.Add(new(t.TeamId,"Admisión",$"{t.Name}: capital fundador externo."));}
        }
        var teams=next.Teams.ToDictionary(t=>t.TeamId);
        var rosters=teams.Keys.ToDictionary(id=>id,_=>new List<Player>());
        var traded=new HashSet<string>();var free=new List<FreePlayer>();
        var priorAgents=old.FreeAgents.Where(p=>next.Year-p.Player.BirthYear<35&&next.Year-p.ReleasedYear<=3).OrderBy(p=>p.Player.Id,StringComparer.Ordinal).ToList();
        var loanById=old.Loans.ToDictionary(l=>l.PlayerId);
        void Log(Player p,string kind,string? from,string? to,long fee=0)=>state.Movements.Add(new(p.Id,p.FirstName+" "+p.LastName,kind,from,to,fee));
        static Player Copy(Player p,Guid id,string team,int number,double overall)=>new(){CourseId=id,Id=p.Id,TeamId=team,Number=number,FirstName=p.FirstName,LastName=p.LastName,Nationality=p.Nationality,BirthYear=p.BirthYear,Position=p.Position,Overall=overall};
        void Release(Player p,string reason,string owner)
        {
            state.Contracts.Remove(p.Id);traded.Add(p.Id);
            Log(p,reason,owner,null);
            if(reason!="Retiro")free.Add(new(Copy(p,next.Id,"",0,p.Overall),next.Year,owner));
        }
        foreach(var p in previous.Players.OrderBy(p=>p.Id,StringComparer.Ordinal))
        {
            var c=old.Contracts[p.Id];string owner=c.OwnerId;
            int age=next.Year-p.BirthYear;
            var rng=new RandomSource($"age:{next.Seed}:{next.Year}:{p.Id}");
            double delta=age<=23?.5+rng.NextDouble()*1.9:age<31?-.35+rng.NextDouble()*.9:-2.3+rng.NextDouble()*1.7;
            var player=Copy(p,next.Id,owner,loanById.TryGetValue(p.Id,out var loan)?loan.OriginalNumber:p.Number,Math.Round(Math.Clamp(p.Overall+delta,25,97),1));
            if(loan is not null){Log(player,"Retorno de cesión",loan.BorrowerId,owner);traded.Add(p.Id);}
            if(age>=35||!teams.ContainsKey(owner)){Release(player,age>=35?"Retiro":"Liberado",owner);continue;}
            var roster=rosters[owner];
            if(roster.Any(x=>x.Number==player.Number))player.Number=Enumerable.Range(1,99).First(n=>roster.All(x=>x.Number!=n));
            if(c.EndYear<=next.Year)
            {
                if(player.Number>11&&rng.NextDouble()<.14){Release(player,"Fin de contrato",owner);continue;}
                c=Sign(next,teams[owner],player,state.Funds[owner]);Log(player,"Renovación",owner,owner);
            }
            state.Contracts[p.Id]=c;roster.Add(player);
        }
        var runningWages=rosters.ToDictionary(k=>k.Key,k=>k.Value.Sum(p=>state.Contracts[p.Id].Wage));
        var academy=old.Academy.Where(p=>teams.ContainsKey(p.TeamId)).GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>g.ToList());
        var sequences=new Dictionary<string,int>();
        AcademyPlayer Intake(CourseTeam t,Position pos,int age)
        {
            int n=sequences.GetValueOrDefault(t.TeamId)+1;sequences[t.TeamId]=n;
            var rng=new RandomSource($"academy:{next.Seed}:{next.Year}:{t.TeamId}:{n}");
            double rating=Math.Max(27,(next.Gender==Gender.M?80:74)-8*(t.Division-1));
            var overall=Math.Round(Math.Clamp(rating*.65+t.Attack*.35-9-rng.NextDouble()*12,23,79),1);
            return new($"{t.TeamId}:A{next.Year}:{n}",t.TeamId,rng.Pick(next.Gender==Gender.M?names.Male:names.Female),rng.Pick(names.Surnames),pos,next.Year-age,
                overall,Math.Round(Math.Min(96,overall+6+rng.NextDouble()*15+(t.City=="Malva"?3:0)+state.Funds[t.TeamId].AcademyLevel*.35),1),next.Year);
        }
        int Number(List<Player> roster)=>Enumerable.Range(1,99).First(n=>roster.All(x=>x.Number!=n));
        void Add(CourseTeam t,Player p,string kind,string? from=null)
        {
            p.TeamId=t.TeamId;p.CourseId=next.Id;p.Number=Number(rosters[t.TeamId]);
            var c=Sign(next,t,p,state.Funds[t.TeamId]);state.Contracts[p.Id]=c;runningWages[t.TeamId]+=c.Wage;rosters[t.TeamId].Add(p);traded.Add(p.Id);Log(p,kind,from,t.TeamId);
        }
        void Graduate(CourseTeam t,AcademyPlayer a)=>Add(t,new Player{Id=a.Id,FirstName=a.FirstName,LastName=a.LastName,Nationality=next.Region,Position=a.Position,BirthYear=a.BirthYear,Overall=a.Overall},"Cantera");
        bool Recruitable(CourseTeam t)=>t.ParentId is null&&state.Funds[t.TeamId].Status=="Solvente"&&!(next.Region=="PAL"&&t.Name.StartsWith("Athletic Club Hozkailu",StringComparison.Ordinal));
        void Fill(CourseTeam t,Position pos)
        {
            var f=state.Funds[t.TeamId];
            if(Recruitable(t))
            {
                var a=priorAgents.FirstOrDefault(x=>x.Player.Position==pos&&x.LastTeam!=t.TeamId&&Math.Abs(x.Player.Overall-t.Attack)<15&&
                    runningWages[t.TeamId]+Sign(next,t,x.Player,f).Wage<=f.PayrollLimit);
                if(a is not null){priorAgents.Remove(a);Add(t,Copy(a.Player,next.Id,t.TeamId,0,a.Player.Overall),"Agente libre",a.LastTeam);return;}
            }
            Graduate(t,Intake(t,pos,18));
        }
        // Maintain a valid pool after retirements and contract expirations, by position.
        var counts=new Dictionary<Position,int>{{Position.GK,2},{Position.DEF,7},{Position.MID,10},{Position.FWD,6}};
        foreach(var t in next.Teams.OrderBy(t=>t.TeamId,StringComparer.Ordinal))
        {
            ct.ThrowIfCancellationRequested();var roster=rosters[t.TeamId];var f=state.Funds[t.TeamId];
            if(!oldTeams.ContainsKey(t.TeamId))
            {
                int start=next.Players.Count;generate(next,t);
                foreach(var p in next.Players.Skip(start)){roster.Add(p);var c=Sign(next,t,p,f);state.Contracts[p.Id]=c;runningWages[t.TeamId]+=c.Wage;}
                next.Players.RemoveRange(start,next.Players.Count-start);
            }
            var juniors=academy.GetValueOrDefault(t.TeamId)??[];
            foreach(var j in juniors.OrderBy(j=>j.Id,StringComparer.Ordinal))
            {
                var r=new RandomSource($"junior:{next.Seed}:{next.Year}:{j.Id}");var a=j with{Overall=Math.Round(Math.Min(j.Potential,j.Overall+1+r.NextDouble()*3+f.AcademyLevel*.08),1)};
                if(next.Year-a.BirthYear<18){state.Academy.Add(a);continue;}
                if(roster.Count(p=>p.Position==a.Position)<counts[a.Position])Graduate(t,a);
                else
                {
                    // Graduates can enter the free-agent pool rather than terminate their career.
                    var p=new Player{CourseId=next.Id,Id=a.Id,FirstName=a.FirstName,LastName=a.LastName,Nationality=next.Region,Position=a.Position,BirthYear=a.BirthYear,Overall=a.Overall};
                    free.Add(new(p,next.Year,t.TeamId));Log(p,"Canterano liberado",t.TeamId,null);
                }
            }
            foreach(var (pos,count) in counts)
                while(roster.Count(p=>p.Position==pos)<count)Fill(t,pos);
            int target=t.City=="Malva"?3:t.Division<=2?2:1;
            var r2=new RandomSource($"intake:{next.Seed}:{next.Year}:{t.TeamId}");
            for(int i=0;i<target&&state.Academy.Count(p=>p.TeamId==t.TeamId)<6;i++)state.Academy.Add(Intake(t,(Position)r2.Next(0,4),r2.Next(15,18)));
        }
        // Domestic transfers: offers only from reserves, at most one purchase and two sales per section.
        var starters=rosters.ToDictionary(k=>k.Key,k=>MatchEngine.Select(k.Key,k.Value).Starting.Select(p=>p.Id).ToHashSet());
        var offers=rosters.SelectMany(k=>k.Value.Where(p=>!starters[k.Key].Contains(p.Id)&&next.Year-p.BirthYear<=30&&!traded.Contains(p.Id)).Select(p=>(Seller:k.Key,Player:p)))
            .GroupBy(x=>x.Player.Position).ToDictionary(g=>g.Key,g=>g.OrderByDescending(x=>x.Player.Overall).ThenBy(x=>x.Player.Id,StringComparer.Ordinal).ToArray());
        var sold=new Dictionary<string,int>();
        var audit=new MarketWindowAudit();state.DomesticMarket=audit;
        foreach(var t in next.Teams.OrderBy(t=>t.Division).ThenBy(t=>t.TeamId,StringComparer.Ordinal))
        {
            ct.ThrowIfCancellationRequested();audit.Considered++;
            if(!Recruitable(t)||!state.Accounts.TryGetValue(t.TeamId,out var account))continue;
            audit.EligibleBuyers++;var f=state.Funds[t.TeamId];var roster=rosters[t.TeamId];
            var weak=roster.Where(p=>!starters[t.TeamId].Contains(p.Id)&&!traded.Contains(p.Id)).OrderBy(p=>p.Overall).FirstOrDefault();
            if(weak is null){audit.NoCandidate++;audit.NoDeal++;continue;}
            long budget=Math.Max(0,Math.Min(f.TransferLimit,f.Balance-f.CashReserve-(long)(f.Debt*.27)));
            if(budget<=0)audit.NoBudget++;bool bought=false;
            foreach(var (seller,p) in offers.GetValueOrDefault(weak.Position)??[])
            {
                if(p.Overall<weak.Overall+3)break;
                var st=teams[seller];if(seller==t.TeamId||st.ParentId is not null||st.InstitutionId==t.InstitutionId||st.Division<t.Division-1||
                    traded.Contains(p.Id)||sold.GetValueOrDefault(seller)>=2||!state.Accounts.TryGetValue(seller,out var sale)||!rosters[seller].Contains(p))continue;
                long sellerBase=Tier(next.Region,next.Gender,st.Division);
                long fee=Math.Max(250,(long)Math.Min(460*Math.Pow(Math.Max(15,p.Overall)/25,5)*Math.Clamp(Math.Pow(sellerBase/1500000d,.35),.16,1.15),sellerBase*.22));
                var wc=state.Contracts[weak.Id];long severance=wc.Wage*Math.Max(0,wc.EndYear-next.Year)/4;
                if(fee+severance>budget){audit.LiquidityRejected++;continue;}
                if(runningWages[t.TeamId]-wc.Wage+Sign(next,t,p,f).Wage>Math.Max(f.PayrollLimit,runningWages[t.TeamId])){audit.PayrollRejected++;continue;}
                roster.Remove(weak);runningWages[t.TeamId]-=wc.Wage;Release(weak,"Rescisión",t.TeamId);
                account.Severance+=severance;account.TransfersOut+=fee;f.Balance-=fee+severance;
                sale.TransfersIn+=fee;state.Funds[seller].Balance+=fee;
                runningWages[seller]-=state.Contracts[p.Id].Wage;rosters[seller].Remove(p);
                Add(t,p,"Traspaso",seller);state.Movements[^1]=state.Movements[^1] with{Fee=fee};Fill(st,p.Position);
                sold[seller]=sold.GetValueOrDefault(seller)+1;audit.PaidPurchases++;audit.PaidSales++;audit.BuyersActive++;bought=true;break;
            }
            if(!bought){audit.NoDeal++;audit.NoCandidate++;}
        }
        // One full-season loan per participating club, owner remains contract holder.
        var used=new HashSet<string>();
        var candidates=rosters.SelectMany(k=>k.Value.Where(p=>next.Year-p.BirthYear<=23&&p.Position!=Position.GK&&!traded.Contains(p.Id)&&!starters[k.Key].Contains(p.Id)&&state.Contracts[p.Id].EndYear>next.Year+1)
            .Select(p=>(Lender:k.Key,Player:p))).OrderByDescending(x=>x.Player.Overall).ThenBy(x=>x.Player.Id,StringComparer.Ordinal).ToArray();
        foreach(var t in next.Teams.OrderBy(t=>t.Division).ThenBy(t=>t.TeamId,StringComparer.Ordinal))
        {
            if(t.Division<2||used.Contains(t.TeamId)||!Recruitable(t))continue;
            var f=state.Funds[t.TeamId];var roster=rosters[t.TeamId];
            foreach(var (lender,p) in candidates)
            {
                var lt=teams[lender];if(used.Contains(lender)||lt.Division>=t.Division||lt.Division>3||lt.ParentId is not null||lt.InstitutionId==t.InstitutionId||!rosters[lender].Contains(p))continue;
                long share=state.Contracts[p.Id].Wage/2;
                if(f.Balance-f.CashReserve<share||runningWages[t.TeamId]+share>f.PayrollLimit)continue;
                if(!roster.Any(x=>x.Position==p.Position&&x.Overall+5<=p.Overall))continue;
                state.Loans.Add(new(p.Id,lender,t.TeamId,next.Year,next.Year+1,share,p.Number));
                used.Add(lender);used.Add(t.TeamId);rosters[lender].Remove(p);p.TeamId=t.TeamId;p.Number=Number(roster);roster.Add(p);Log(p,"Cesión",lender,t.TeamId);break;
            }
        }
        foreach(var t in next.Teams)
        {
            next.Players.AddRange(rosters[t.TeamId].OrderBy(p=>p.Number));
            if(oldTeams.ContainsKey(t.TeamId))
            {
                var quality=rosters[t.TeamId].Average(p=>p.Overall);
                var prior=priorQuality[t.TeamId];
                double delta=Math.Clamp((quality-prior)*.45,-3,3);
                // A small pull toward divisional standards prevents indefinite rating inflation.
                double anchor=Math.Max(27,(next.Gender==Gender.M?80:74)-8*(t.Division-1));
                t.Attack=Math.Clamp(t.Attack+delta+.015*(anchor-t.Attack),25,99);
                t.Defense=Math.Clamp(t.Defense+delta+.015*(anchor-3-t.Defense),25,99);
            }
        }
        state.FreeAgents=priorAgents.Concat(free).OrderBy(p=>p.Player.Id,StringComparer.Ordinal).ToList();
        foreach(var a in state.Accounts.Values)
        {
            a.Closing=a.CalculatedClosing;if(state.Funds.TryGetValue(a.TeamId,out var f)){f.Balance=a.Closing;f.Debt=a.ClosingDebt;}
            if(a.ClosingDebt!=a.OpeningDebt+a.Borrowing-a.Principal)throw new InvalidOperationException("Balance de deuda inconsistente.");
        }
        Validate(next,state);
        next.ManagementJson=Write(state);
    }

    // Editions span two calendar years. Pay once after their final, even if archived late.
    public static Dictionary<string,long> InternationalIncome(Course previous,ManagementState state,IReadOnlyList<FifpEdition> editions)
    {
        var amounts=new Dictionary<string,long>();
        var local=previous.Teams.Select(t=>t.TeamId).ToHashSet();
        long reference=Tier(previous.Region,previous.Gender,1);
        foreach(var row in editions.Where(e=>e.Kind=="clubs"&&e.Gender==previous.Gender&&e.Year<previous.Year).OrderBy(e=>e.Year))
        {
            if(state.SettledInternationalEditions.Contains(row.Id))continue;
            var edition=FifpService.Decode(row);
            foreach(var (key,t) in edition.Tournaments)
            {
                double factor=key switch{"CL"=>1,"IL"=>.62,"CO"=>.38,"SC"=>.22,_=>0};
                if(factor==0)continue;
                foreach(var p in t.Entrants.Where(p=>p.Region==previous.Region&&local.Contains(p.Id)))
                {
                    double value=reference*.095;
                    foreach(var m in t.Matches.Where(m=>m.HomeId==p.Id||m.AwayId==p.Id))
                    {
                        int own=m.HomeId==p.Id?m.HomeGoals:m.AwayGoals,opp=m.HomeId==p.Id?m.AwayGoals:m.HomeGoals;
                        value+=reference*(.012+(own>opp?.018:own==opp?.007:0));
                    }
                    value+=reference*(t.Champion==p.Id?.16:t.RunnerUp==p.Id?.075:0);
                    amounts[p.Id]=amounts.GetValueOrDefault(p.Id)+(long)(value*factor);
                }
            }
            state.SettledInternationalEditions.Add(row.Id);
        }
        return amounts;
    }

    private static void ExpandWomen(Course previous,Course next,ManagementState state,Course? male)
    {
        if(next.Region!="JHT"||next.Gender!=Gender.F)return;
        int bottom=next.Teams.Max(t=>t.Division),size=next.Teams.Count(t=>t.Division==bottom),elapsed=next.Year-state.LastWomenIntake;
        int count=size<12&&elapsed>=2?Math.Min(2,12-size):size==12&&elapsed>=4&&bottom<6?8:0;
        if(count==0)return;
        if(size==12)bottom++;
        state.LastWomenIntake=next.Year;
        var rng=new RandomSource($"women:{next.Seed}:{next.Year}");
        var taken=next.Teams.Select(t=>t.InstitutionId).ToHashSet();
        var roots=male?.Teams.Where(t=>t.ParentId is null).ToArray()??[];
        var eligible=new List<CourseTeam>();
        if(male?.ManagementJson is not null)
        {
            var m=Read(male);
            eligible=roots.Where(t=>!taken.Contains(t.InstitutionId)&&m.Funds.TryGetValue(t.TeamId,out var f)&&f.Status=="Solvente"&&f.Balance>=Tier("JHT",Gender.F,bottom))
                .OrderBy(t=>t.TeamId,StringComparer.Ordinal).ToList();
            rng.Shuffle(eligible);eligible=eligible.OrderByDescending(t=>t.City=="Malva").ToList();
        }
        string[] cities=roots.Select(t=>t.City).Where(c=>!string.IsNullOrWhiteSpace(c)).Distinct().ToArray();
        if(cities.Length==0)cities=["Malva","Trigal","Iris","Olivino","Endrino"];
        string[] motifs=["Bellossom","Lanturn","Espeon","Ampharos","Azumarill","Sunflora","Jumpluff","Ledian","Furret","Noctowl","Togetic","Misdreavus","Ariados","Corsola","Quagsire"];
        for(int i=0;i<count;i++)
        {
            string id=$"JHT-W-{next.Year}-{i+1:00}";string city=rng.Pick(cities),name=$"CFF {rng.Pick(motifs)} de {city}",institution=id;
            if(i%2==0&&eligible.Count>0)
            {
                var root=eligible[0];eligible.RemoveAll(t=>t.InstitutionId==root.InstitutionId);city=root.City;name=root.Name+" Femenino";institution=root.InstitutionId;
            }
            if(next.Teams.Any(t=>t.Name==name))name+=$" {next.Year}-{i+1}";
            double rating=Math.Max(30,65-8*(bottom-1))+rng.Next(-5,6);
            next.Teams.Add(new(){CourseId=next.Id,TeamId=id,InstitutionId=institution,City=city,Name=name,Division=bottom,Group="1",CupEligible=true,Attack=rating,Defense=rating-2});
            state.Events.Add(new(id,institution==id?"Fundación femenina":"Sección femenina",name));
        }
    }

    public static void Validate(Course course,ManagementState state)
    {
        var ids=course.Teams.Select(t=>t.TeamId).ToHashSet();
        if(!ids.SetEquals(state.Funds.Keys)||course.Players.Select(p=>p.Id).Distinct().Count()!=course.Players.Count||
            !state.Contracts.Keys.ToHashSet().SetEquals(course.Players.Select(p=>p.Id)))throw new InvalidOperationException("Integridad de plantillas y contratos.");
        var players=course.Players.ToDictionary(p=>p.Id);
        var loans=state.Loans.ToDictionary(l=>l.PlayerId);
        foreach(var p in course.Players)
        {
            var c=state.Contracts[p.Id];
            if(!ids.Contains(c.OwnerId)||!ids.Contains(p.TeamId)||c.EndYear<=course.Year||c.Wage<=0||
                (p.TeamId!=c.OwnerId&&(!loans.TryGetValue(p.Id,out var l)||l.LenderId!=c.OwnerId||l.BorrowerId!=p.TeamId)))
                throw new InvalidOperationException("Contrato o registro inconsistente.");
        }
        foreach(var l in state.Loans)if(!players.TryGetValue(l.PlayerId,out var p)||p.TeamId!=l.BorrowerId||state.Contracts[l.PlayerId].OwnerId!=l.LenderId||l.EndYear!=course.Year+1)throw new InvalidOperationException("Cesión inconsistente.");
        if(state.FreeAgents.Any(a=>players.ContainsKey(a.Player.Id))||state.FreeAgents.Select(a=>a.Player.Id).Distinct().Count()!=state.FreeAgents.Count)throw new InvalidOperationException("Agentes libres inconsistentes.");
        foreach(var g in course.Players.GroupBy(p=>p.TeamId))
        {
            if(g.Count() is <24 or >26||g.Select(p=>p.Number).Distinct().Count()!=g.Count())throw new InvalidOperationException($"Plantilla inválida: {g.Key}.");
            _=MatchEngine.Select(g.Key,g.ToArray());
        }
        if(state.Accounts.Values.Sum(a=>a.TransfersIn)!=state.Accounts.Values.Sum(a=>a.TransfersOut))throw new InvalidOperationException("Mercado sin contrapartida.");
    }
}
