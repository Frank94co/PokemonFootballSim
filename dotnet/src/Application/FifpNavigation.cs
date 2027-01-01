using PokemonFootballSim.Domain;
using PokemonFootballSim.Engine;

namespace PokemonFootballSim.Application;

public sealed record FifpSelection(string Scope,Gender Gender,string Competition,string[] Competitions,int[] Years,FifpSummary? Edition);

/// <summary>Resolve selectors using edition metadata only. Existing edition links remain valid.</summary>
public static class FifpNavigation
{
    public static string Kind(string tournament)=>tournament switch{"WC"=>"worldcup","NL"=>"nations",_=>"clubs"};
    public static string Scope(string kind)=>kind=="clubs"?"clubs":"national";
    public static string DefaultCompetition(string kind)=>kind switch{"worldcup"=>"WC","nations"=>"NL",_=>"CL"};

    public static FifpSelection Select(IEnumerable<FifpSummary> history,Guid? id,string? scope,Gender? gender,string? tournament,int? year)
    {
        var rows=history.OrderByDescending(e=>e.Year).ThenBy(e=>e.Kind,StringComparer.Ordinal).ThenBy(e=>e.Gender).ToArray();
        var direct=id.HasValue?rows.FirstOrDefault(e=>e.Id==id):null;
        var preferred=direct??rows.FirstOrDefault();
        string mode=direct is not null?Scope(direct.Kind):scope is "clubs" or "national"?scope:Scope(preferred?.Kind??"clubs");
        var scoped=rows.Where(e=>Scope(e.Kind)==mode).ToArray();
        Gender branch=direct?.Gender??(gender.HasValue&&Enum.IsDefined(gender.Value)?gender.Value:scoped.FirstOrDefault()?.Gender??Gender.M);
        var available=scoped.Where(e=>e.Gender==branch).ToArray();
        string[] keys=mode=="clubs"?[..InternationalEngine.Keys(branch),"SC"]:["WC","NL"];
        var fallback=direct??available.FirstOrDefault();
        string competition=tournament is not null&&keys.Contains(tournament)&&(direct is null||Kind(tournament)==direct.Kind)
            ?tournament:DefaultCompetition(fallback?.Kind??(mode=="clubs"?"clubs":"worldcup"));
        var editions=available.Where(e=>e.Kind==Kind(competition)).ToArray();
        var selected=direct??editions.FirstOrDefault(e=>e.Year==year)??editions.FirstOrDefault();
        return new(mode,branch,competition,keys,editions.Select(e=>e.Year).Distinct().ToArray(),selected);
    }
}
