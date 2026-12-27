using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

public sealed record MatchNarrative(string Headline,IReadOnlyList<string> Paragraphs);

/// <summary>Uses only immutable score/acta data. Never claims league position,
/// promotion or a match statistic that is not available in the archive.</summary>
public static class MatchNarrativeEngine
{
    public static MatchNarrative Domestic(Fixture f,CourseTeam home,CourseTeam away,MatchReport? report,string region)
    {
        // Double-leg domestic ties encode aggregate scores in the stage label.
        var aggregate=System.Text.RegularExpressions.Regex.Match(f.Stage,@"global (\d+):(\d+)");
        int? ah=aggregate.Success?int.Parse(aggregate.Groups[1].Value):null;
        int? aa=aggregate.Success?int.Parse(aggregate.Groups[2].Value):null;
        return Create(home.TeamId,home.Name,home.Division,away.TeamId,away.Name,away.Division,
            f.HomeGoals!.Value,f.AwayGoals!.Value,f.HomePenalties,f.AwayPenalties,report,
            f.Division==0?f.Group:f.Division==-1?"Playoffs":$"División {f.Division}",
            f.Stage,f.Division<=0,region,ah,aa);
    }

    public static MatchNarrative International(InternationalGame game,InternationalTeam home,InternationalTeam away,string tournament)=>
        Create(home.Id,home.Name,home.Division,away.Id,away.Name,away.Division,
            game.HomeGoals,game.AwayGoals,game.HomePenalties,game.AwayPenalties,game.Report,
            InternationalEngine.Label(tournament),game.Stage,game.Stage!="Grupos","FIFP",game.AggregateHome,game.AggregateAway);

    private static bool Rivalry(string region,string home,string away)
    {
        if(region!="JHT")return false;
        string[] classics=["CA Trigal","Sporting Dragonite","Dépor Olívico","Deportivo Olívico"];
        bool Pair(string a,string b)=>(home.Contains(a,StringComparison.OrdinalIgnoreCase)&&away.Contains(b,StringComparison.OrdinalIgnoreCase))||
            (away.Contains(a,StringComparison.OrdinalIgnoreCase)&&home.Contains(b,StringComparison.OrdinalIgnoreCase));
        return classics.Any(a=>classics.Any(b=>a!=b&&Pair(a,b)))||Pair("CA Trigal","Radio Trigal")||Pair("Pluma Blanca","Céfiro");
    }

    private static MatchNarrative Create(string homeId,string home,int hd,string awayId,string away,int ad,
        int hg,int ag,int? hp,int? ap,MatchReport? report,string competition,string stage,bool elimination,string region,int? aggregateHome,int? aggregateAway)
    {
        bool penalty=hp.HasValue&&ap.HasValue;
        bool aggregate=aggregateHome.HasValue&&aggregateAway.HasValue;
        int decidingHome=penalty?hp!.Value:aggregate?aggregateHome!.Value:hg;
        int decidingAway=penalty?ap!.Value:aggregate?aggregateAway!.Value:ag;
        bool homeWins=decidingHome>decidingAway,draw=decidingHome==decidingAway;
        string winner=homeWins?home:away,loser=homeWins?away:home;
        bool final=elimination&&stage=="Final"&&!draw;
        bool upset=elimination&&hd>0&&ad>0&&!draw&&(homeWins?hd>ad:ad>hd)&&region!="FIFP"&&competition!="Playoffs";
        bool rivalry=Rivalry(region,home,away);
        var events=report?.Events??[];
        var goals=events.Where(e=>e.Kind=="Gol"&&(e.TeamId==homeId||e.TeamId==awayId)).OrderBy(e=>e.Minute).ToArray();
        bool complete=goals.Count(e=>e.TeamId==homeId)==hg&&goals.Count(e=>e.TeamId==awayId)==ag;
        int h=0,a=0;bool behind=false;int decisive=0;
        if(complete)
            foreach(var g in goals)
            {
                bool tied=h==a;
                if(g.TeamId==homeId)h++;else a++;
                if(homeWins?h<a:a<h)behind=true;
                if(tied&&(homeWins?h>a:a>h))decisive=g.Minute;
            }
        bool comeback=!penalty&&!aggregate&&!draw&&complete&&behind;
        bool late=!penalty&&!aggregate&&!draw&&complete&&Math.Abs(hg-ag)==1&&decisive>=85;
        var rng=new RandomSource($"chronicle:{region}:{homeId}:{awayId}:{hg}:{ag}:{hp}:{ap}:{stage}:{string.Join(",",goals.Select(g=>g.Minute))}");
        string Choose(params string[] choices)=>rng.Pick(choices);
        string headline=final?$"{winner} conquista {competition}":penalty&&!draw?$"{winner} se impone en la tanda de penaltis":
            aggregate&&!draw?$"{winner} se impone en el global":upset?$"{winner} da la sorpresa ante {loser}":
            draw?hg==0?$"{home} y {away} firman un empate sin goles":$"{home} y {away} igualan sus fuerzas":
            Math.Abs(hg-ag)>=3?$"{winner} golea a {loser}":comeback?$"{winner} remonta ante {loser}":
            late?$"{winner} decide el partido en los minutos finales":rivalry?$"{winner} se lleva el clásico":
            Choose($"{winner} vence a {loser}",$"{winner} doblega a {loser}",$"Victoria de {winner} ante {loser}");
        var paragraphs=new List<string>();
        paragraphs.Add($"{home} y {away} disputaron un encuentro de {competition} ({stage}) que terminó {hg}-{ag}."+ 
            (rivalry?" El duelo enfrentó a dos rivales históricos.":"")+
            (upset?$" {winner}, de la categoría inferior, consiguió superar al rival.":"")+
            (aggregate?$" El marcador global fue {aggregateHome}-{aggregateAway}.":""));
        if(goals.Length>0&&complete)
        {
            int hh=0,aa=0;
            var descriptions=goals.Select(g=>
            {
                bool local=g.TeamId==homeId;
                int before=local?hh-aa:aa-hh;
                bool first=hh+aa==0;
                if(local)hh++;else aa++;
                string who=string.IsNullOrWhiteSpace(g.PlayerName)?"Un jugador sin identificar":g.PlayerName;
                string action=first?"abrió el marcador":before==-1?"igualó el encuentro":before==0?"puso a su equipo por delante":
                    before>0?"amplió la ventaja":"recortó distancias";
                return $"En el minuto {g.Minute}, {who} ({(local?home:away)}) {action} ({hh}-{aa})";
            });
            paragraphs.Add(Choose("La secuencia de goles fue la siguiente: ","Los goles marcaron el desarrollo del encuentro: ")+string.Join(". ",descriptions)+".");
        }
        else if(hg+ag>0)paragraphs.Add("El acta disponible no conserva una secuencia completa de los goles.");
        var reds=events.Where(e=>e.Kind=="Tarjeta roja").ToArray();
        int yellow=events.Count(e=>e.Kind=="Tarjeta amarilla"),subs=events.Count(e=>e.Kind=="Sustitución");
        if(reds.Length>0)paragraphs.Add("Expulsiones registradas: "+string.Join("; ",reds.Select(e=>$"{e.PlayerName} ({(e.TeamId==homeId?home:e.TeamId==awayId?away:"equipo no identificado")}, {e.Minute}′)"))+".");
        if(yellow+subs>0)paragraphs.Add($"El acta registra {yellow} amarillas y {subs} sustituciones.");
        if(penalty)
        {
            string text=$"La tanda terminó {hp}-{ap}.";
            if(report?.Shootout is {Count:>0} kicks)
            {
                var last=kicks[^1];
                text+=$" El último lanzamiento fue de {last.PlayerName} ({(last.TeamId==homeId?home:away)}) y {(last.Scored?"acabó en gol":"no entró")}.";
            }
            else text+=" No se conservan los lanzamientos individuales.";
            paragraphs.Add(text);
        }
        if(final)paragraphs.Add($"{winner} se proclamó campeón de {competition}.");
        return new(headline,paragraphs);
    }
}
