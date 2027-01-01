using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

/// <summary>Domestic cup brackets, seeded entry rounds, territorial cups and supercups.</summary>
public sealed class DomesticCups(Course course,Course? previous,Action<Fixture,bool,bool> play,CancellationToken ct,Func<Fixture,bool,bool,Fixture>? append=null)
{
    private readonly Course _course=course;
    private readonly CancellationToken _ct=ct;
    private readonly Action<Fixture,bool,bool> _play=play;
    private readonly Func<Fixture,bool,bool,Fixture>? _append=append;
    private readonly Dictionary<string,CourseTeam> _teams=course.Teams.ToDictionary(t=>t.TeamId,StringComparer.Ordinal);
    private readonly string[] _islands=["Melemele","Akala","Ula-Ula"];
    private readonly string[] _kalos=["Luminaliense","Meridional","Costera occidental","Costera septentrional","Nororiental","Oriental y suroriental"];
    private readonly string[] _paldea=["Meseta Norte","Meseta Sur","Suroccidental","Cantarense","Occidental","Septentrional","Nororiental","Suroriental"];
    private bool Male=>_course.Gender==Gender.M;
    private List<string> Eligible(Func<CourseTeam,bool>? condition=null)=>_course.Teams.Where(t=>t.ParentId is null&&t.CupEligible&&(condition?.Invoke(t)??true)).Select(t=>t.TeamId).Order(StringComparer.Ordinal).ToList();
    private int Div(string id)=>_teams[id].Division;
    private static string Winner(Fixture f)=>f.HomeGoals>f.AwayGoals||(f.HomeGoals==f.AwayGoals&&f.HomePenalties>f.AwayPenalties)?f.HomeId:f.AwayId;
    private static (string Winner,string Runner)? Final(Course c,string group)
    {
        var f=c.Fixtures.SingleOrDefault(m=>m.Division==0&&m.Group==group&&m.Stage=="Final"&&m.Played);
        return f is null?null:(Winner(f),Winner(f)==f.HomeId?f.AwayId:f.HomeId);
    }

    // Categories take precedence; sporting strength breaks ties within a category.
    public static CourseTeam[] StrongestFirst(IEnumerable<CourseTeam> teams)=>teams.OrderBy(t=>t.Division)
        .ThenByDescending(t=>t.Attack+t.Defense).ThenBy(t=>t.TeamId,StringComparer.Ordinal).ToArray();

    private sealed class Bracket(DomesticCups owner,string group,bool seeded=false)
    {
        private readonly RandomSource _rng=new($"domestic:{owner._course.Seed}:{owner._course.Year}:{owner._course.Region}:{owner._course.Gender}:{group}");
        private int _round;
        private Fixture Add(string home,string away,string label,int round,bool knockout,bool neutral)
        {
            owner._ct.ThrowIfCancellationRequested();
            var f=new Fixture{CourseId=owner._course.Id,Sequence=owner._course.Fixtures.Count+1,Division=0,Group=group,Matchday=round,Stage=label,HomeId=home,AwayId=away};
            if(owner._append is not null)return owner._append(f,knockout,neutral);
            owner._play(f,knockout,neutral);owner._course.Fixtures.Add(f);return f;
        }
        public List<string> Round(List<string> entries,int next,string label,bool priority=false,bool neutral=false,bool shuffle=true)
        {
            if(next==entries.Count)return entries;
            if(seeded)entries=StrongestFirst(entries.Select(id=>owner._teams[id])).Reverse().Select(t=>t.TeamId).ToList();
            else
            {
                if(shuffle)_rng.Shuffle(entries);
                if(priority)entries=entries.OrderByDescending(owner.Div).ToList();
            }
            int count=entries.Count-next;
            if(count<0||count*2>entries.Count)throw new InvalidOperationException($"{group}: cuadro inválido {entries.Count}->{next}.");
            var result=entries.Skip(count*2).ToList();++_round;
            for(int i=0;i<count;i++)
            {
                var home=seeded?entries[i]:entries[i*2];var away=seeded?entries[count*2-1-i]:entries[i*2+1];
                if(!neutral&&owner.Div(home)<owner.Div(away))(home,away)=(away,home);
                result.Add(Winner(Add(home,away,label,_round,true,neutral)));
            }
            return result;
        }
        public List<string> Reduce(List<string> entries,int target,string label,bool priority=true)
        {
            if(target<1||entries.Count<target)throw new InvalidOperationException($"{group}: cuota preliminar inválida.");
            int i=1;
            while(entries.Count>target)entries=Round(entries,Math.Max(target,(entries.Count+1)/2),$"{label} {i++}",priority);
            return entries;
        }
        public void Finish(List<string> entries,bool neutralSemis=false,bool neutralAll=false,bool twoSemis=false,string? round64=null,bool initialOrdered=false)
        {
            if(entries.Count<2)throw new InvalidOperationException($"{group}: menos de dos participantes.");
            while(entries.Count>1)
            {
                int n=entries.Count,p=1;while(p*2<n)p*=2;
                string label=n switch{2=>"Final",4=>"Semifinales",8=>"Cuartos",16=>"Octavos",32=>"Ronda de 32",64=>round64??"Ronda de 64",128=>"Ronda de 128",_=>n==p*2?$"Ronda de {n}":"Preliminar"};
                if(n==4&&twoSemis){entries=TwoSemis(entries);continue;}
                entries=Round(entries,p,label,priority:n!=p*2,neutral:neutralAll||n==2||neutralSemis&&n==4,shuffle:!initialOrdered);
                initialOrdered=false;
            }
        }
        private List<string> TwoSemis(List<string> p)
        {
            if(seeded)p=StrongestFirst(p.Select(id=>owner._teams[id])).Select(t=>t.TeamId).ToList();else _rng.Shuffle(p);int round=++_round;var result=new List<string>();
            var ties=new List<(string A,string B,Fixture Ida)>();
            // All first legs belong to the same sporting date.
            for(int i=0;i<4;i+=2)
            {
                var a=seeded?p[i/2]:p[i];var b=seeded?p[3-i/2]:p[i+1];if(owner.Div(a)>owner.Div(b))(a,b)=(b,a);
                ties.Add((a,b,Add(b,a,$"Semifinal {i/2+1} · Ida",round,false,false)));
            }
            for(int i=0;i<ties.Count;i++)
            {
                var (a,b,ida)=ties[i];
                var vuelta=Add(a,b,$"Semifinal {i+1} · Vuelta",round+1,false,false);
                var h=ida.AwayGoals!.Value+vuelta.HomeGoals!.Value;var l=ida.HomeGoals!.Value+vuelta.AwayGoals!.Value;
                var label=$"Semifinal {i+1} · Vuelta (global {h}:{l})";
                vuelta.Stage=label;
                if(h==l)
                {
                    // The aggregate tiebreak has its own deterministic stream,
                    // so replay does not consume another draw or append events.
                    if(!vuelta.HomePenalties.HasValue)
                        MatchEngine.ResolveShootout(vuelta,new RandomSource($"aggregate:{owner._course.Seed}:{owner._course.Year}:{owner._course.Gender}:{group}:{i}"));
                    result.Add(vuelta.HomePenalties>vuelta.AwayPenalties?a:b);
                }
                else result.Add(h>l?a:b);
            }
            ++_round;return result;
        }
    }

    public void Simulate()
    {
        switch(_course.Region)
        {
            case "KNT":case "HON":case "SIN":case "TES":Common();break;
            case "GAL":Galar();break;
            case "KAL":Kalos();break;
            case "PAL":Paldea();break;
            case "ALO":Alola();break;
            default:throw new InvalidOperationException("Copa regional desconocida.");
        }
        Supercup();
    }
    private void Common()
    {
        var bracket=new Bracket(this,"Copa");
        var direct=Eligible(t=>(Male||_course.Region=="TES")&&t.Division<=2);
        var active=Eligible(t=>!direct.Contains(t.TeamId));
        int target=direct.Count>0?(_course.Region is "SIN" or "TES"?128:64)-direct.Count:32;
        if(active.Count>target)
        {
            int p=1;while(2*p<=active.Count)p*=2;
            if(p<active.Count&&p>=target)active=bracket.Round(active,p,"Preliminar",true);
            active=bracket.Reduce(active,target,"Clasificatoria",false);
        }
        active.AddRange(direct);bracket.Finish(active);
    }
    private void Galar()
    {
        var bracket=new Bracket(this,"FA Cup");
        var direct=Eligible(t=>t.Division<=2);
        List<string> active;
        if(Male)
        {
            active=bracket.Reduce(Eligible(t=>t.Division>=5),32,"Preliminar");
            active.AddRange(Eligible(t=>t.Division is 3 or 4));
            active=bracket.Round(active,40,"Primera ronda (80)");
            active=bracket.Round(active,20,"Segunda ronda (40)");
        }
        else active=bracket.Reduce(Eligible(t=>t.Division>=3),64-direct.Count,"Preliminar");
        active.AddRange(direct);bracket.Finish(active,round64:Male?"Tercera ronda (64)":null);
        if(Male)
        {
            var lc=new Bracket(this,"League Cup");
            direct=Eligible(t=>t.Division==1);
            active=lc.Reduce(Eligible(t=>t.Division is >=2 and <=4),64-direct.Count,"Preliminar");
            active.AddRange(direct);lc.Finish(active);
            new Bracket(this,"League Trophy").Finish(Eligible(t=>t.Division is 3 or 4));
            new Bracket(this,"FA Trophy").Finish(Eligible(t=>t.Division is >=5 and <=8));
            new Bracket(this,"FA Vase").Finish(Eligible(t=>t.Division is 9 or 10));
        }
        else new Bracket(this,"Women's League Cup").Finish(Eligible(t=>t.Division<=2));
    }
    private void Kalos()
    {
        int Macro(CourseTeam t)
        {
            int i=Array.IndexOf(_kalos,t.Territory);return i<0?throw new InvalidOperationException($"Falta territorio de {t.Name}."):i/2;
        }
        string[] macros=["Centre","Littoral","Montagnes"];
        string[] names=["Coupe du Centre","Coupe du Littoral","Coupe des Montagnes"];
        var bracket=new Bracket(this,"Coupe de Kalos");
        var direct=Eligible(t=>t.Division<=2);
        var pools=Enumerable.Range(0,3).Select(i=>Eligible(t=>t.Division>2&&Macro(t)==i)).ToArray();
        int target=(Male?128:32)-direct.Count,total=pools.Sum(p=>p.Count);
        if(total<target||target<1)throw new InvalidOperationException("Kalos: cuota de copa inválida.");
        var raw=pools.Select(p=>p.Count*(double)target/total).ToArray();
        var q=pools.Select((p,i)=>p.Count>0?Math.Max(1,(int)raw[i]):0).ToArray();
        while(q.Sum()<target){int i=Enumerable.Range(0,3).Where(i=>q[i]<pools[i].Count).OrderByDescending(i=>raw[i]-q[i]).First();q[i]++;}
        while(q.Sum()>target){int i=Enumerable.Range(0,3).Where(i=>q[i]>1).OrderByDescending(i=>q[i]-raw[i]).First();q[i]--;}
        for(int i=0;i<3;i++)
            if(q[i]>0)direct.AddRange(bracket.Reduce(pools[i],q[i],$"Preliminar {macros[i]}"));
        bracket.Finish(direct,neutralSemis:true);
        for(int i=0;i<3;i++)new Bracket(this,names[i]).Finish(Eligible(t=>t.Division>=(Male?4:3)&&Macro(t)==i),neutralSemis:true);
    }
    private void Paldea()
    {
        var bracket=new Bracket(this,"Copa de Paldea",seeded:true);
        var direct=Eligible(t=>t.Division<=2);
        direct.AddRange(bracket.Reduce(Eligible(t=>t.Division>2),64-direct.Count,"Preliminar"));
        bracket.Finish(direct,twoSemis:Male);
        bracket=new Bracket(this,"Copa Federación");
        var pools=_paldea.Select(t=>Eligible(c=>c.Division is >=3 and <=5&&c.Territory==t)).ToArray();
        var q=pools.Select(p=>Math.Min(4,p.Count)).ToArray();
        while(q.Sum()<32)
        {
            int i=Enumerable.Range(0,8).Where(i=>pools[i].Count>q[i]).OrderByDescending(i=>pools[i].Count-q[i]).First();q[i]++;
        }
        var qualifiers=new List<string>();
        for(int i=0;i<8;i++)if(q[i]>0)qualifiers.AddRange(bracket.Reduce(pools[i],q[i],$"Preliminar {_paldea[i]}"));
        bracket.Finish(qualifiers);
    }
    private void Alola()
    {
        if(!Male){new Bracket(this,"Copa femenina de Alola").Finish(Eligible());return;}
        foreach(var island in _islands)new Bracket(this,"Copa de "+island).Finish(Eligible(t=>t.Group==island));
        var leagues=_islands.Select(i=>_course.Table.Where(t=>t.Group==i).OrderBy(t=>t.Rank).Take(2).Select(t=>t.TeamId).ToArray()).ToArray();
        var cups=_islands.Select(i=>Final(_course,"Copa de "+i)!.Value).Select(p=>new[]{p.Winner,p.Runner}).ToArray();
        foreach(var (group,pairs) in new[]{("Campeonato de Alola",leagues),("Copa de Alola",cups)})
        {
            var participants=pairs.Select(p=>p[0]).ToList();
            var defending=previous is null?null:Final(previous,group)?.Winner;
            string extra=defending is not null&&_teams.ContainsKey(defending)?participants.Contains(defending)?pairs[participants.IndexOf(defending)][1]:defending:pairs[_course.Year%3][1];
            participants.Add(extra);
            new Bracket(this,group).Finish(participants,neutralAll:true);
        }
    }
    private void Supercup()
    {
        if(previous is null)return;
        string cupGroup=_course.Region switch{"GAL"=>"FA Cup","KAL"=>"Coupe de Kalos","PAL"=>"Copa de Paldea","ALO"=>Male?"Copa de Alola":"Copa femenina de Alola",_=>"Copa"};
        var cup=Final(previous,cupGroup);
        // alpha.1 had no cups in most regions. Never invent a previous champion.
        if(cup is null)return;
        var top=previous.Table.Where(t=>t.Division==1&&t.Group=="1").OrderBy(t=>t.Rank).Select(t=>t.TeamId).ToList();
        if(_course.Region=="ALO"&&Male)
        {
            var championship=Final(previous,"Campeonato de Alola");if(championship is null)return;
            top=[championship.Value.Winner,championship.Value.Runner];
        }
        if(top.Count<2)return;
        string a=top[0],b=cup.Value.Winner,c=cup.Value.Runner;
        List<string> entrants;
        if(_course.Region=="SIN")
        {
            var prevTeams=previous.Teams.ToDictionary(t=>t.TeamId);
            string? side=prevTeams[a].Side??_teams.GetValueOrDefault(a)?.Side;
            var territorial=top.FirstOrDefault(t=>t!=a&&t!=b&&t!=c&&side is not null&&(prevTeams[t].Side??_teams.GetValueOrDefault(t)?.Side)!=side);
            if(territorial is null)throw new InvalidOperationException("Supercopa Sinnoh: falta representante territorial.");
            var used=new HashSet<string>(new[]{a,b,c,territorial});
            string Fill(string id,IEnumerable<string> taken)=>!taken.Contains(id)?id:top.First(t=>!used.Contains(t)&&!taken.Contains(t));
            b=Fill(b,[a]);c=Fill(c,[a,b]);entrants=[a,c,b,territorial];
        }
        else if(_course.Region=="TES")
        {
            var used=new HashSet<string>(new[]{a,top[1],b,c});var taken=new HashSet<string>(new[]{a,top[1]});
            string Fill(string id){if(taken.Add(id))return id;var x=top.First(t=>!used.Contains(t)&&!taken.Contains(t));taken.Add(x);return x;}
            b=Fill(b);c=Fill(c);entrants=[a,b,top[1],c];
        }
        else if(_course.Region=="PAL")
        {
            var four=new[]{a,top[1],b,c}.Concat(top).Distinct().Take(4).ToArray();
            if(four.Length!=4)throw new InvalidOperationException("Supercopa: cuatro clubes necesarios.");
            entrants=[four[0],four[3],four[1],four[2]];
        }
        else
        {
            if(a==b)b=_course.Region is "GAL" or "KAL"?top[1]:_course.Region=="ALO"?top[1]:c;
            entrants=[a,b];
        }
        if(entrants.Distinct().Count()!=entrants.Count||entrants.Any(id=>!_teams.ContainsKey(id)))return;
        new Bracket(this,_course.Region=="GAL"?"Community Shield":"Supercopa").Finish(entrants,neutralAll:true,initialOrdered:true);
    }
}
