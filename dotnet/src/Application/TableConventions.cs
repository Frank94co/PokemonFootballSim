using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Application;

public sealed record TableMark(string Code,string Text,bool Provisional=false,int? PlayoffDay=null,string? Detail=null);

/// <summary>Read-only conventions, shared by every domestic federation.</summary>
public static class TableConventions
{
    // Different possible sporting outcomes may affect the participants in a later
    // promotion tie (especially reserve eligibility). Only expose movements common
    // to the scenarios examined; never expose placeholder scores or final brackets.
    public static (Dictionary<string,int> Destinations,List<Fixture> Playoffs,HashSet<string> Uncertain) Project(Course course,Catalog catalog,CancellationToken ct=default)
    {
        var plans=new List<(IReadOnlyList<CourseTeam> Teams,IReadOnlyList<Fixture> Playoffs)>();
        int variants=course.Gender==Gender.M&&course.Region is "KNT" or "HON"?8:2;
        for(int i=0;i<variants;i++)
        {
            try{plans.Add(new SeasonTransition(course,catalog,ct,true,i).Plan());}
            catch(InvalidOperationException) when(i>0){/* An impossible alternative is not a valid projection. */}
        }
        var destinations=plans[0].Teams.ToDictionary(t=>t.TeamId,t=>t.Division);
        var uncertain=new HashSet<string>();
        foreach(var plan in plans.Skip(1))
        {
            var other=plan.Teams.ToDictionary(t=>t.TeamId,t=>t.Division);
            foreach(var t in course.Teams)
                if(destinations.GetValueOrDefault(t.TeamId)!=other.GetValueOrDefault(t.TeamId))uncertain.Add(t.TeamId);
        }
        var playoffs=plans.SelectMany(p=>p.Playoffs).DistinctBy(f=>(f.HomeId,f.AwayId,f.Stage)).ToList();
        return(destinations,playoffs,uncertain);
    }
    public static Dictionary<string,List<TableMark>> Domestic(Course course,
        IReadOnlyDictionary<string,int>? destinations,IReadOnlyList<Fixture> playoffs,bool provisional,IReadOnlySet<string>? uncertain=null)
    {
        var result=new Dictionary<string,List<TableMark>>();
        void Add(string id,TableMark mark)
        {
            if(!result.TryGetValue(id,out var list))result[id]=list=[];
            if(!list.Any(x=>x.Code==mark.Code))list.Add(mark);
        }
        var teams=course.Teams.ToDictionary(t=>t.TeamId);
        foreach(var f in playoffs.OrderBy(f=>f.Matchday).ThenBy(f=>f.Sequence))
        foreach(var (id,other) in new[]{(f.HomeId,f.AwayId),(f.AwayId,f.HomeId)})
        {
            var t=teams[id];var opponent=teams[other];
            bool down=t.Division<opponent.Division||f.Stage.Contains("Permanencia",StringComparison.OrdinalIgnoreCase);
            Add(id,new(down?"playoff-down":"playoff",down?"Playoff permanencia":"Playoff ascenso",provisional,provisional?null:f.Matchday,provisional?null:f.Stage));
        }
        foreach(var r in course.Table.Where(r=>r.Rank==1&&r.Played>0))
        {
            bool island=course.Region=="ALO"&&course.Gender==Gender.M&&r.Division==1;
            var label=course.Status==CourseStatus.Completed?(island?"Campeón insular":r.Division==1?"Campeón":"Campeón de grupo"):"Líder";
            Add(r.TeamId,new("winner",label,course.Status!=CourseStatus.Completed));
        }
        if(course.Region=="ALO"&&course.Gender==Gender.M)
        {
            var final=course.Fixtures.FirstOrDefault(f=>f.Group=="Campeonato de Alola"&&f.Stage=="Final"&&f.Played);
            if(final is not null)
            {
                var id=final.HomeGoals>final.AwayGoals||(final.HomeGoals==final.AwayGoals&&final.HomePenalties>final.AwayPenalties)?final.HomeId:final.AwayId;
                if(result.TryGetValue(id,out var marks))marks.RemoveAll(m=>m.Code=="winner");
                Add(id,new("winner","Campeón de Alola"));
            }
        }
        if(destinations is not null)foreach(var t in course.Teams)
        {
            // The projection may temporarily choose a seed to balance divisions.
            // Never present a playoff participant as a direct promotion/relegation.
            if(provisional&&result.TryGetValue(t.TeamId,out var list)&&list.Any(x=>x.Code is "playoff" or "playoff-down"))continue;
            if(provisional&&uncertain?.Contains(t.TeamId)==true){Add(t.TeamId,new("conditional","Sujeto a ajustes",true));continue;}
            if(!destinations.TryGetValue(t.TeamId,out int d))Add(t.TeamId,new("down",provisional?"Riesgo de baja":"Baja de la pirámide",provisional));
            else if(d<t.Division)Add(t.TeamId,new("up",provisional?$"↑ D{d} prevista":$"↑ D{d}",provisional));
            else if(d>t.Division)Add(t.TeamId,new("down",provisional?$"↓ D{d} prevista":$"↓ D{d}",provisional));
        }
        return result;
    }
}
