using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Application;

/// <summary>Resolve a regional course without changing any stored state.</summary>
public static class RegionalCourseSelector
{
    public static CourseSummary? Select(IEnumerable<CourseSummary> courses,string region,Guid? course,Gender? gender,int? year)
    {
        var local=courses.Where(c=>c.Region==region).ToArray();
        // Existing direct links to match, club and season retain their exact course.
        var exact=local.FirstOrDefault(c=>c.Id==course);
        if(exact is not null)return exact;
        var branch=gender.HasValue?local.Where(c=>c.Gender==gender.GetValueOrDefault()).ToArray():local;
        if(branch.Length==0)branch=local;
        return branch.Where(c=>c.Year==year).OrderBy(c=>c.Gender).FirstOrDefault()
            ??branch.OrderByDescending(c=>c.Year).ThenBy(c=>c.Gender).FirstOrDefault();
    }
}
