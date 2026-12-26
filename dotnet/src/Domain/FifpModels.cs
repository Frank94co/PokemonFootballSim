namespace PokemonFootballSim.Domain;

// A complete immutable archive, separate from regional courses.
public sealed class FifpEdition
{
    public Guid Id {get;set;}
    public string Kind {get;set;}="clubs";
    public Gender Gender {get;set;}
    public int Year {get;set;}
    public int Seed {get;set;}
    public string Payload {get;set;}="";
}
public sealed record InternationalTeam(string Id,string Name,string Region,int Division,double Attack,double Defense,
    Player[] Squad,Guid DomesticCourseId,string Qualification="",double Seed=0);
public sealed record InternationalGame(int Number,string HomeId,string AwayId,int HomeGoals,int AwayGoals,
    int? HomePenalties,int? AwayPenalties,string Stage,string? Group,int Leg,
    int? AggregateHome,int? AggregateAway,string? Winner,bool Neutral,DateOnly Date,MatchReport Report,string? Venue=null);
public sealed class InternationalTournament
{
    public string Key {get;set;}="";
    public InternationalTeam[] Entrants {get;set;}=[];
    public Dictionary<string,string[]> Groups {get;set;}=[];
    public Dictionary<string,Standing[]> Tables {get;set;}=[];
    public List<InternationalGame> Matches {get;set;}=[];
    public string Champion {get;set;}="";
    public string? RunnerUp {get;set;}
    public Dictionary<string,double> ClubPoints {get;set;}=[];
}
public sealed class InternationalEdition
{
    public string Kind {get;set;}="clubs";
    public Gender Gender {get;set;}
    public int Year {get;set;}
    public int Seed {get;set;}
    public Dictionary<string,double> Coefficients {get;set;}=[];
    public Dictionary<string,Dictionary<string,int>> Slots {get;set;}=[];
    public Dictionary<string,double> Contribution {get;set;}=[];
    public Dictionary<string,Guid> DomesticCourses {get;set;}=[];
    public Dictionary<string,InternationalTournament> Tournaments {get;set;}=[];
    public string[][]? NextLeagues {get;set;}
}
