using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

/// <summary>Plans a successor without modifying course membership or league results.</summary>
public sealed class SeasonTransition
{
    private readonly Course _course;
    private readonly Dictionary<string,CourseTeam> _teams;
    private readonly Dictionary<string,int> _dest;
    private readonly Dictionary<string,Standing> _rows;
    private readonly Dictionary<int,Standing[][]> _tables;
    private readonly Dictionary<string,IReadOnlyList<Player>> _squads;
    private readonly Dictionary<string,double> _affinity;
    private readonly TerritoryRules? _territories;
    private readonly Dictionary<string, (string? Territory,string? Side)> _locations;
    private readonly CancellationToken _ct;
    private readonly bool _projection;
    private readonly int _projectionVariant;
    private readonly List<Fixture> _playoffs=[];
    private readonly CompetitionMatchState _matchState;
    private readonly List<(CourseTeam Team,string Replaces)> _newcomers=[];
    private int _tie;
    public SeasonTransition(Course course,Catalog catalog,CancellationToken ct=default,bool projection=false,int projectionVariant=0)
    {
        _matchState=new(DisciplinePolicy.Domestic(course.Region,-1,"Playoffs"));
        _course=course;_ct=ct;_projection=projection;_projectionVariant=projectionVariant;
        if(!projection&&(course.Status!=CourseStatus.Completed||course.Fixtures.Any(f=>!f.Played)))
            throw new InvalidOperationException("Termina los partidos del curso antes de avanzar.");
        if(course.Fixtures.Any(f=>f.Division==-1))throw new InvalidOperationException("El curso ya tiene playoffs de cierre.");
        _teams=course.Teams.ToDictionary(t=>t.TeamId,StringComparer.Ordinal);
        _dest=_teams.ToDictionary(kv=>kv.Key,kv=>kv.Value.Division,StringComparer.Ordinal);
        _rows=course.Table.ToDictionary(r=>r.TeamId,StringComparer.Ordinal);
        _tables=course.Table.GroupBy(r=>r.Division).ToDictionary(g=>g.Key,g=>g.GroupBy(r=>r.Group)
            .OrderBy(h=>int.TryParse(h.Key,out var n)?n:0).ThenBy(h=>h.Key,StringComparer.Ordinal)
            .Select(h=>h.OrderBy(r=>r.Rank).ThenBy(r=>r.TeamId,StringComparer.Ordinal).ToArray()).ToArray());
        _squads=course.Players.GroupBy(p=>p.TeamId).ToDictionary(g=>g.Key,g=>(IReadOnlyList<Player>)g.ToArray());
        _affinity=new(StringComparer.Ordinal);
        foreach(var gs in _tables.Values)
            for(var g=0;g<gs.Length;g++)foreach(var r in gs[g])_affinity[r.TeamId]=(g+.5)/gs.Length;
        _territories=catalog.LoadTerritories().GetValueOrDefault(course.Region);
        var original=catalog.Load(course.Region).ToDictionary(t=>t.Id,StringComparer.Ordinal);
        _locations=_teams.Values.ToDictionary(t=>t.TeamId,t=>(t.Territory??original.GetValueOrDefault(t.TeamId)?.Territory,
            t.Side??original.GetValueOrDefault(t.TeamId)?.Side),StringComparer.Ordinal);
        if(_rows.Count!=_teams.Count||_rows.Values.Any(r=>r.Rank<1||r.Played<1))throw new InvalidOperationException("Clasificación incompleta.");
    }

    private int Last=>_tables.Keys.Max();
    private bool Forced(string id,int division)=>_teams[id].ParentId is {} p&&(!_dest.TryGetValue(p,out var pd)||pd>=division);
    private bool Eligible(Standing r,int division)=>_dest[r.TeamId]==division+1&&!Forced(r.TeamId,division);
    private Standing[] Top(IEnumerable<Standing> rows,int division,int n)
    {
        var a=rows.Where(r=>Eligible(r,division)).Take(n).ToArray();
        if(a.Length!=n)throw new InvalidOperationException($"No hay {n} aspirantes elegibles a D{division}.");
        return a;
    }
    private static IOrderedEnumerable<Standing> Quality(IEnumerable<Standing> rows)=>rows.OrderByDescending(r=>(decimal)r.Points/Math.Max(1,r.Played))
        .ThenByDescending(r=>(decimal)r.GoalDifference/Math.Max(1,r.Played)).ThenByDescending(r=>(decimal)r.GoalsFor/Math.Max(1,r.Played)).ThenBy(r=>r.TeamId,StringComparer.Ordinal);
    private static IOrderedEnumerable<Standing> Rank(IEnumerable<Standing> rows)=>rows.OrderByDescending(r=>r.Points).ThenByDescending(r=>r.GoalDifference).ThenByDescending(r=>r.GoalsFor).ThenBy(r=>r.TeamId,StringComparer.Ordinal);
    private void Move(Standing r,int d)=>_dest[r.TeamId]=d;
    private void MoveAll(IEnumerable<Standing> rows,int d){foreach(var r in rows)Move(r,d);}
    private void Swap(Standing upper,Standing lower,int d){Move(upper,d+1);Move(lower,d);}

    private Fixture Game(Standing h,Standing a,string label,int day,bool knockout,bool neutral=false)
    {
        _ct.ThrowIfCancellationRequested();
        var f=new Fixture{CourseId=_course.Id,Sequence=_course.Fixtures.Count+_playoffs.Count+1,Division=-1,Group="Playoffs",
            Matchday=day,Stage=label,HomeId=h.TeamId,AwayId=a.TeamId};
        // Projection only identifies entrants; never run the match engine or persist placeholder scores.
        if(_projection){f.HomeGoals=1;f.AwayGoals=0;_playoffs.Add(f);return f;}
        var rng=new RandomSource($"playoff:{_course.Seed}:{_course.Year}:{_course.Region}:{_course.Gender}:{f.Sequence}:{h.TeamId}:{a.TeamId}");
        _matchState.Play(f,_teams[h.TeamId],_teams[a.TeamId],_squads[h.TeamId],_squads[a.TeamId],rng,knockout,neutral);
        _playoffs.Add(f);return f;
    }
    private Standing Single(Standing high,Standing low,string label,bool neutral=false)
    {
        var f=Game(high,low,label,++_tie,true,neutral);
        if(_projection)return (_projectionVariant&1)==0?high:low;
        return f.HomeGoals>f.AwayGoals||(f.HomeGoals==f.AwayGoals&&f.HomePenalties>f.AwayPenalties)?high:low;
    }
    private Standing Two(Standing high,Standing low,string label,bool seedWinsTie=false)
    {
        int day=++_tie;
        var a=Game(low,high,label+" · Ida",day,false);
        var b=Game(high,low,label+" · Vuelta",day,false);
        if(_projection)
        {
            int bit=label.StartsWith("Promoción",StringComparison.Ordinal)?2:label.Contains("Semifinal 2",StringComparison.Ordinal)?4:1;
            return (_projectionVariant&bit)==0?high:low;
        }
        int h=a.AwayGoals!.Value+b.HomeGoals!.Value,l=a.HomeGoals!.Value+b.AwayGoals!.Value;
        if(h==l&&!seedWinsTie)
        {
            var rng=new RandomSource($"penalties:{_course.Seed}:{_course.Year}:{b.Sequence}");
            var (hp,lp)=MatchEngine.ResolveShootout(b,rng);
            b.Stage+=$" (global {h}:{l}, pen. {hp}:{lp})";
            return hp>lp?high:low;
        }
        b.Stage+=$" (global {h}:{l}"+(h==l?", ventaja deportiva":"")+")";
        return h>=l?high:low;
    }
    private Standing Bracket(Standing[] p,string label,bool twoSemis,bool twoFinal,bool seedWinsTie=false,bool neutralFinal=false)
    {
        var a=twoSemis?Two(p[0],p[3],label+" · Semifinal 1",seedWinsTie):Single(p[0],p[3],label+" · Semifinal 1");
        var b=twoSemis?Two(p[1],p[2],label+" · Semifinal 2",seedWinsTie):Single(p[1],p[2],label+" · Semifinal 2");
        if(Array.IndexOf(p,a)>Array.IndexOf(p,b))(a,b)=(b,a);
        return twoFinal?Two(a,b,label+" · Final",seedWinsTie):Single(a,b,label+" · Final",neutralFinal);
    }
    private Standing Triangle(Standing[] p)
    {
        var scores=p.ToDictionary(t=>t.TeamId,t=>new Standing{TeamId=t.TeamId});
        for(int i=0;i<p.Length;i++)for(int j=i+1;j<p.Length;j++)
        {
            var f=Game(p[i],p[j],"Triangular de ascenso",++_tie,false,true);
            LeagueTable.Apply(scores[p[i].TeamId],scores[p[j].TeamId],f.HomeGoals!.Value,f.AwayGoals!.Value);
        }
        if(_projection)return p[(_projectionVariant>>1)%p.Length];
        return p.OrderByDescending(r=>scores[r.TeamId].Points).ThenByDescending(r=>scores[r.TeamId].GoalDifference)
            .ThenByDescending(r=>scores[r.TeamId].GoalsFor).First();
    }

    private void Johto(int phase)
    {
        var first=_tables[1][0];var second=_tables[2][0];
        MoveAll(first.TakeLast(phase==5?3:1),2);
        var candidates=second.SkipLast(phase==5?3:2).Where(r=>Eligible(r,1)).Take(6).ToArray();
        if(candidates.Length<3)throw new InvalidOperationException("No hay aspirantes suficientes a Primera.");
        MoveAll(candidates.Take(2),1);var p=candidates[2..];
        var w=p.Length switch
        {
            4=>Bracket(p,"Ascenso a Primera",true,true,true),
            3=>Two(p[0],Two(p[1],p[2],"Ascenso a Primera · Semifinal",true),"Ascenso a Primera · Final",true),
            2=>Two(p[0],p[1],"Ascenso a Primera · Final",true),_=>p[0]
        };
        Move(w,1);MoveAll(second.TakeLast(phase==5?3:2),3);
        var third=_tables[3];
        if(phase<5)
        {
            foreach(var g in third){MoveAll(Top(g.SkipLast(1),2,3),2);Move(g[^1],4);}
        }
        else
        {
            var t=third.Select(g=>Top(g.SkipLast(2),2,2)).ToArray();
            MoveAll(t.Select(g=>g[0]),2);
            var q=Quality(t.Select(g=>g[1])).ToArray();Move(Two(q[0],q[1],"Ascenso a Segunda",true),2);
            MoveAll(third.Select(g=>g[^1]),4);
            q=Quality(third.Select(g=>g[^2])).ToArray();var winner=Two(q[0],q[1],"Permanencia en Tercera",true);
            Move(q.Single(r=>r!=winner),4);
        }
        var fourth=_tables[4];
        var f=fourth.Select(g=>Top(g.SkipLast(phase==5?2:1),3,phase==5?1:phase<2?3:2)).ToArray();
        MoveAll(f.SelectMany(g=>g.Take(phase==5?1:2)),3);
        if(phase<2)MoveAll(Quality(f.Select(g=>g[2])).Take(2),3);
        MoveAll(fourth.SelectMany(g=>g.TakeLast(phase==5?2:1)),5);
        var fifth=_tables[5];
        if(phase==0)foreach(var g in fifth)MoveAll(Top(g.SkipLast(1),4,3),4);
        else
        {
            var q=fifth.Select(g=>Top(g.SkipLast(phase is 1 or 5?2:1),4,phase==5?1:2)).ToArray();
            MoveAll(q.Select(g=>g[0]),4);
            if(phase<5)MoveAll(Quality(q.Select(g=>g[1])).Take(phase==1?3:1),4);
        }
        MoveAll(fifth.Select(g=>g[^1]),6);
        if(phase is 1 or 5)
            for(int i=0;i<fifth.Length;i+=2)
            {
                var q=Quality(new[]{fifth[i][^2],fifth[i+1][^2]}).ToArray();
                var winner=Two(q[0],q[1],$"Permanencia en Quinta {i/2+1}",true);
                Move(q.Single(r=>r!=winner),6);
            }
        var sixth=_tables[6].Select(g=>Top(g,5,phase is >=2 and <5?2:1)).ToArray();
        MoveAll(sixth.Select(g=>g[0]),5);
        if(phase is >=2 and <5)Move(Quality(sixth.Select(g=>g[1])).First(),5);
    }

    private void KantoHoenn()
    {
        bool hoenn=_course.Region=="HON",male=_course.Gender==Gender.M;
        for(int d=1;d<Last;d++)
        {
            var upper=_tables[d];var lower=_tables[d+1];
            int quota=male?(hoenn?new[]{2,3,6,12,18}:new[]{2,2,5,10,20})[d-1]:(hoenn?new[]{2,3}:new[]{2,2})[d-1];
            IEnumerable<Standing> normal=upper.SelectMany(g=>g.TakeLast(2));
            if(hoenn&&male&&d==5)normal=upper.Select(g=>g[^1]).Concat(Enumerable.Range(0,6).Select(i=>Rank(new[]{upper[i*2][^2],upper[i*2+1][^2]}).Last()));
            else if(!hoenn&&male&&d==3)normal=normal.Append(Rank(upper.Select(g=>g[^3])).Last());
            else if(hoenn&&d==2)normal=upper.SelectMany(g=>g.TakeLast(3));
            var down=ChooseDown(upper,d,quota,normal);
            MoveAll(down,d+1);
            var up=ChooseUp(lower,d,lower.Length==1&&quota==2?2:1,down.Count);
            MoveAll(up,d);
            if(!male)continue;
            if(d==1)
            {
                var p=lower[0].Where(r=>Eligible(r,d)).Take(4).ToArray();
                var protect=upper[0].Reverse().FirstOrDefault(r=>_dest[r.TeamId]==d&&!Forced(r.TeamId,d));
                if(p.Length==4&&protect is not null)
                {
                    var challenger=Bracket(p,"Ascenso a Primera",true,true);
                    if(_teams[challenger.TeamId].ParentId!=protect.TeamId&&Two(protect,challenger,"Promoción Primera/Segunda")==challenger)Swap(protect,challenger,d);
                }
            }
            if(d==2)
            {
                var chal=Rank(lower.Select(g=>g.FirstOrDefault(r=>Eligible(r,d))).OfType<Standing>()).ToArray();
                var protect=upper[0].Reverse().Where(r=>_dest[r.TeamId]==d&&!Forced(r.TeamId,d)).Take(2).ToArray();
                if(hoenn&&protect.Length>0)
                {
                    var p=chal.Where(r=>_teams[r.TeamId].ParentId!=protect[0].TeamId).ToArray();
                    if(p.Length>0){var w=p.Length==1?p[0]:Triangle(p);if(Two(protect[0],w,"Promoción Segunda/Tercera")==w)Swap(protect[0],w,d);}
                }
                else if(!hoenn)
                    foreach(var (a,b) in protect.Zip(chal))if(_teams[b.TeamId].ParentId!=a.TeamId&&Two(a,b,"Promoción Segunda/Tercera")==b)Swap(a,b,d);
            }
        }
    }

    private List<Standing> ChooseDown(Standing[][] upper,int d,int quota,IEnumerable<Standing> normal)
    {
        var down=upper.SelectMany(g=>g).Where(r=>_dest[r.TeamId]==d&&Forced(r.TeamId,d)).ToList();
        foreach(var r in normal.Concat(Rank(upper.SelectMany(g=>g)).Reverse()))
        {
            if(down.Count>=quota)break;
            if(_dest[r.TeamId]==d&&!down.Contains(r))down.Add(r);
        }
        if(down.Count<quota)throw new InvalidOperationException("Descensos insuficientes.");
        return down;
    }
    private List<Standing> ChooseUp(Standing[][] lower,int d,int per,int count)
    {
        var up=lower.SelectMany(g=>Top(g,d,per)).ToList();
        if(up.Count>count)throw new InvalidOperationException("Cuotas de ascenso y descenso incompatibles.");
        up.AddRange(Rank(lower.SelectMany(g=>g)).Where(r=>Eligible(r,d)&&!up.Contains(r)).Take(count-up.Count));
        if(up.Count!=count)throw new InvalidOperationException("Ascensos compensatorios insuficientes.");
        return up;
    }

    private void TeseliaKalos()
    {
        bool tes=_course.Region=="TES";
        for(int d=1;d<Last;d++)
        {
            var upper=_tables[d];var lower=_tables[d+1];
            int quota=d==1?(tes?3:2):lower.Length;
            IEnumerable<Standing> normal=d==2?upper.SelectMany(g=>g.TakeLast(tes?4:3)):upper.SelectMany(g=>g.TakeLast(2));
            if(tes&&d==5&&_course.Gender==Gender.F)normal=upper.Select(g=>g[^1]).Concat(Enumerable.Range(0,8).Select(i=>Rank(new[]{upper[i*2][^2],upper[i*2+1][^2]}).Last()));
            if(tes&&d==1)normal=upper[0].TakeLast(3);
            var down=ChooseDown(upper,d,quota,normal);MoveAll(down,d+1);
            if(tes&&d==1)
            {
                var p=Top(lower[0],d,6);
                MoveAll(p.Take(2),d);Move(Bracket(p[2..],"Ascenso a Primera",true,false,neutralFinal:true),d);
                continue;
            }
            MoveAll(ChooseUp(lower,d,d==1?2:1,down.Count),d);
            if(!tes&&d==1&&_course.Gender==Gender.M)
            {
                var p=lower[0].Where(r=>Eligible(r,d)).Take(3).ToArray();var protect=upper[0][^3];
                if(p.Length==3&&_dest[protect.TeamId]==d)
                {
                    var x=Single(p[1],p[2],"Promoción: 4.º contra 5.º");
                    x=Single(p[0],x,"Promoción: 3.º contra ganador");
                    if(Two(protect,x,"Promoción A/B")==x)Swap(protect,x,d);
                }
            }
        }
    }

    private void Galar()
    {
        bool male=_course.Gender==Gender.M;
        for(int d=1;d<Last;d++)
        {
            var upper=_tables[d];var lower=_tables[d+1];var up=new List<Standing>();
            int direct=male?d switch{1 or 2=>2,3=>3,_=>1}:d==1?2:1;
            foreach(var g in lower)
            {
                if(!male){up.AddRange(Top(g,d,direct));continue;}
                int n=d is 4 or 5?6:4;
                var p=Top(g,d,direct+n);up.AddRange(p.Take(direct));p=p[direct..];
                var label=$"Ascenso D{d+1} grupo {g[0].Group}";
                if(n==6)
                {
                    var x=Single(p[2],p[5],label+" · Previa 4.º–7.º");
                    var y=Single(p[3],p[4],label+" · Previa 5.º–6.º");
                    x=Single(p[1],x,label+" · Semifinal 2");
                    y=Single(p[0],y,label+" · Semifinal 1");
                    up.Add(Single(y,x,label+" · Final",true));
                }
                else up.Add(Bracket(p,label,d<=3,false,neutralFinal:d<=3));
            }
            if(up.Count%upper.Length!=0)throw new InvalidOperationException("Cuotas Galar incompatibles.");
            MoveAll(upper.SelectMany(g=>g.TakeLast(up.Count/upper.Length)),d+1);
            MoveAll(up,d);
        }
    }

    private void Paldea()
    {
        bool male=_course.Gender==Gender.M;
        for(int d=1;d<Last;d++)
        {
            var upper=_tables[d];var lower=_tables[d+1];
            int quota=male?(d==1?3:4):2;
            var down=new List<Standing>();
            foreach(var g in upper)
            {
                var must=g.Where(r=>_dest[r.TeamId]==d&&Forced(r.TeamId,d)).ToList();
                must.AddRange(g.Reverse().Where(r=>_dest[r.TeamId]==d&&!must.Contains(r)).Take(Math.Max(0,quota-must.Count)).ToArray());
                down.AddRange(must);
            }
            MoveAll(down,d+1);
            int direct=male&&d==1?2:1;bool playoff=male||d==1;
            var up=new List<Standing>();
            foreach(var g in lower)
            {
                var p=Top(g,d,direct+(playoff?4:0));up.AddRange(p.Take(direct));
                if(playoff)up.Add(Bracket(p[direct..],$"Ascenso D{d+1} grupo {g[0].Group}",d==1,d==1));
            }
            up.AddRange(Rank(lower.SelectMany(g=>g)).Where(r=>Eligible(r,d)&&!up.Contains(r)).Take(Math.Max(0,down.Count-up.Count)));
            if(up.Count!=down.Count)throw new InvalidOperationException("Cuotas Paldea incompatibles.");
            MoveAll(up,d);
        }
    }

    private void Sinnoh()
    {
        int top=_course.Gender==Gender.M?4:2;
        MoveAll(_tables[1][0].TakeLast(top),2);
        MoveAll(_tables[2].SelectMany(g=>Top(g,1,top/2)),1);
        for(int d=2;d<Last;d++)
        {
            var upper=_tables[d];var lower=_tables[d+1];
            // The saved assignment of Puntaneva is retained. A future federation selector
            // may move the whole city between sides, not individual teams.
            var up=lower.Select(g=>Top(g,d,1)[0]).ToList();
            foreach(var side in new[]{"W","E"})
            {
                int cap=upper.Sum(g=>g.Length)/2;
                var members=_dest.Where(kv=>kv.Value==d&&_locations[kv.Key].Side==side).Select(kv=>kv.Key).ToArray();
                var mandatory=members.Where(id=>Forced(id,d)).Select(id=>_rows[id]).ToList();
                var u=up.Where(r=>_locations[r.TeamId].Side==side).ToList();
                int need=members.Length+u.Count-cap;
                if(need<mandatory.Count)
                {
                    var extra=Quality(lower.SelectMany(g=>g).Where(r=>Eligible(r,d)&&_locations[r.TeamId].Side==side&&!up.Contains(r)))
                        .Take(mandatory.Count-need).ToArray();
                    u.AddRange(extra);up.AddRange(extra);need+=extra.Length;
                }
                if(need<mandatory.Count)throw new InvalidOperationException("Sinnoh: ascensos compensatorios insuficientes.");
                var ranked=upper.SelectMany(g=>g.Select((r,i)=>(r,position:g.Length-i))).Where(x=>members.Contains(x.r.TeamId))
                    .OrderBy(x=>x.position).ThenBy(x=>(decimal)x.r.Points/Math.Max(1,x.r.Played)).ThenBy(x=>(decimal)x.r.GoalDifference/Math.Max(1,x.r.Played))
                    .ThenBy(x=>(decimal)x.r.GoalsFor/Math.Max(1,x.r.Played)).ThenBy(x=>x.r.TeamId,StringComparer.Ordinal).Select(x=>x.r);
                mandatory.AddRange(ranked.Where(r=>!mandatory.Contains(r)).Take(need-mandatory.Count).ToArray());
                if(mandatory.Count!=need)throw new InvalidOperationException("Sinnoh: no se puede equilibrar el lado.");
                MoveAll(mandatory,d+1);MoveAll(u,d);
            }
        }
    }

    private void SettleReserves(bool johto)
    {
        for(int d=1;d<=Last;d++)
            while(_dest.Where(kv=>kv.Value==d&&Forced(kv.Key,d)).Select(kv=>kv.Key).Order(StringComparer.Ordinal).FirstOrDefault() is {} bad)
            {
                if(d<Last)
                {
                    if(!johto)throw new InvalidOperationException("Conflicto de filiación fuera de última categoría.");
                    var candidates=_dest.Where(kv=>kv.Value==d+1&&!Forced(kv.Key,d)).Select(kv=>_rows[kv.Key]);
                    var best=Quality(candidates).OrderBy(r=>r.Division!=d+1).FirstOrDefault()??throw new InvalidOperationException("No hay sustituto elegible para el filial.");
                    _dest[bad]=d+1;Move(best,d);
                    continue;
                }
                var old=_teams[bad];string id=$"{_course.Region}-NEW-{_course.Gender}-{_course.Year+1}-{_newcomers.Count+1:000}";
                bool lugia=johto&&!_teams.Values.Any(t=>t.Name=="Lugia FC");
                string name=lugia?"Lugia FC":_course.Region=="KAL"?$"US Avenir {old.City} {_course.Year+1}-{_newcomers.Count+1}":$"CD Horizonte de {old.City} {_course.Year+1}-{_newcomers.Count+1}";
                var t=new CourseTeam{TeamId=id,Name=name,City=lugia?"Escarlata":old.City,InstitutionId=id,CupEligible=true,Division=d,
                    Group=old.Group,Attack=35,Defense=32,Territory=_locations[bad].Territory,Side=_locations[bad].Side};
                _dest.Remove(bad);_dest[id]=d;_teams[id]=t;_affinity[id]=_affinity[bad];_locations[id]=_locations[bad];_newcomers.Add((t,bad));
            }
    }

    public (IReadOnlyList<CourseTeam> Teams,IReadOnlyList<Fixture> Playoffs) Plan()
    {
        int phase=-1;bool johto=_course.Region=="JHT"&&_course.Gender==Gender.M;
        if(johto)
        {
            phase=JohtoRules.Phase(_course.Teams);
            foreach(int d in _tables.Keys)if(!_tables[d].Select(g=>g.Length).SequenceEqual(JohtoRules.Capacity(phase,d)))
                throw new InvalidOperationException($"Cupos Johto incorrectos en D{d}.");
            Johto(phase);
        }
        else switch(_course.Region)
        {
            case "KNT":case "HON":KantoHoenn();break;
            case "TES":case "KAL":TeseliaKalos();break;
            case "GAL":Galar();break;
            case "PAL":Paldea();break;
            case "SIN":Sinnoh();break;
            case "JHT":
                for(int d=1;d<Last;d++){MoveAll(_tables[d][0].TakeLast(2),d+1);MoveAll(_tables[d+1][0].Take(2),d);}
                break;
            case "ALO":break;
            default:throw new InvalidOperationException("Región sin reglamento de cierre.");
        }
        SettleReserves(johto);
        var result=new List<CourseTeam>();
        foreach(var d in _tables.Keys.Order())
        {
            var members=_dest.Where(kv=>kv.Value==d).Select(kv=>_teams[kv.Key]).ToArray();
            if(_course.Region=="ALO"||(_course.Region=="JHT"&&!johto))
            {
                result.AddRange(members.Select(t=>Clone(t,d,t.Group)));continue;
            }
            var caps=johto?JohtoRules.Capacity(Math.Min(phase+1,5),d):_tables[d].Select(g=>g.Length).ToArray();
            if(!(_course.Region=="SIN"&&d==Last)&&members.Length!=caps.Sum())throw new InvalidOperationException($"D{d}: {members.Length} equipos; se esperaban {caps.Sum()}.");
            if(johto)
            {
                var sorted=members.OrderBy(t=>_affinity[t.TeamId]).ThenBy(t=>t.TeamId,StringComparer.Ordinal).ToArray();
                int offset=0;
                for(int i=0;i<caps.Length;i++){result.AddRange(sorted.Skip(offset).Take(caps[i]).Select(t=>Clone(t,d,(i+1).ToString())));offset+=caps[i];}
            }
            else
            {
                var assigned=AssignTerritory(members,d,caps);
                result.AddRange(assigned.SelectMany((g,i)=>g.Select(t=>Clone(t,d,(i+1).ToString()))));
            }
        }
        if(result.Count!=_course.Teams.Count||result.Select(t=>t.TeamId).Distinct().Count()!=result.Count||
            result.Any(t=>t.ParentId is {} p&&(! _dest.TryGetValue(p,out var v)||v>=t.Division)))
            throw new InvalidOperationException("La pirámide sucesora no superó la validación de integridad.");
        return(result,_playoffs);
    }

    private CourseTeam Clone(CourseTeam t,int d,string group)
    {
        var delta=d.CompareTo(t.Division)*-4;
        return new(){TeamId=t.TeamId,Name=t.Name,City=t.City,InstitutionId=t.InstitutionId,ParentId=t.ParentId,CupEligible=t.CupEligible,
            Division=d,Group=group,Attack=Math.Clamp(t.Attack+delta,20,99),Defense=Math.Clamp(t.Defense+delta,20,99),
            Territory=_locations[t.TeamId].Territory,Side=_locations[t.TeamId].Side};
    }

    private List<CourseTeam>[] AssignTerritory(CourseTeam[] members,int d,int[] caps)
    {
        int n=caps.Length;
        var groups=Enumerable.Range(0,n).Select(_=>new List<CourseTeam>()).ToArray();
        if(n==1){groups[0].AddRange(members.OrderBy(t=>t.TeamId,StringComparer.Ordinal));return groups;}
        bool sin=_course.Region=="SIN";
        int[] Allowed(CourseTeam t)=>sin?Enumerable.Range(_locations[t.TeamId].Side=="W"?0:n/2,n/2).ToArray():Enumerable.Range(0,n).ToArray();
        if(sin&&d==Last)
            foreach(var side in new[]{"W","E"})
            {
                int offset=side=="W"?0:n/2,count=members.Count(t=>_locations[t.TeamId].Side==side);
                for(int i=0;i<n/2;i++)caps[offset+i]=count/(n/2)+(i<count%(n/2)?1:0);
                if(caps.Skip(offset).Take(n/2).Any(x=>x<2))throw new InvalidOperationException("Sinnoh: grupo territorial insuficiente.");
            }
        int[] Preferred(CourseTeam t)
        {
            var rule=_territories??throw new InvalidOperationException("Falta configuración territorial.");
            int i=Array.IndexOf(rule.Territories,_locations[t.TeamId].Territory);
            if(i<0)throw new InvalidOperationException($"Territorio desconocido: {t.Name}");
            int[] p;
            if((_course.Region is "KNT" or "HON")&&(d==3||_course.Gender==Gender.M))
            {
                int width=rule.Width;
                var districts=Enumerable.Range(i*width,width).Where(k=>rule.Districts[k].Contains(t.City)).ToArray();
                p=d switch{3=>[_course.Region=="HON"?i/2:i<2?0:1],4=>[i],
                    5=>districts.Select(k=>width==3?i*2+(k%3==2?1:0):k/2).Concat(new[]{i*2,i*2+1}).Distinct().ToArray(),
                    _=>districts.Concat(Enumerable.Range(i*width,width)).Distinct().ToArray()};
            }
            else
            {
                int tcount=rule.Territories.Length;
                if(sin&&t.City=="Puntaneva"&&_locations[t.TeamId].Side=="E")i=5;
                p=n<=tcount?[i*n/tcount]:Enumerable.Range(i*n/tcount,(i+1)*n/tcount-i*n/tcount).ToArray();
            }
            p=p.Intersect(Allowed(t)).ToArray();return p.Length==0?Allowed(t):p;
        }
        int Old(CourseTeam t)=>int.TryParse(t.Group,out int g)?g-1:-1;
        // Native district first; overflow goes to nearest admissible group with room.
        var overflow=new List<CourseTeam>();
        foreach(var t in members.OrderBy(t=>!Preferred(t).Contains(Old(t))).ThenBy(t=>Preferred(t).Length).ThenBy(t=>t.TeamId,StringComparer.Ordinal))
        {
            var p=Preferred(t).OrderBy(i=>i!=Old(t)).ToArray();
            int g=p.FirstOrDefault(i=>groups[i].Count<caps[i],-1);
            if(g<0)overflow.Add(t);else groups[g].Add(t);
        }
        foreach(var t in overflow)
        {
            var p=Preferred(t);int g=Allowed(t).Where(i=>groups[i].Count<caps[i]).OrderBy(i=>p.Min(j=>Math.Abs(i-j))).ThenBy(i=>groups[i].Count).ThenBy(i=>i).FirstOrDefault(-1);
            if(g<0)throw new InvalidOperationException($"No hay cupo territorial para {t.Name}.");
            groups[g].Add(t);
        }
        if(groups.Where((g,i)=>g.Count!=caps[i]).Any())throw new InvalidOperationException("Cupos territoriales incorrectos.");
        return groups;
    }
}
