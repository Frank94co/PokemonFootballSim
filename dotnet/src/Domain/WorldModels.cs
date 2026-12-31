namespace PokemonFootballSim.Domain;
public sealed class WorldWindow
{
    public int Year {get;set;}
    public string Kind {get;set;}="";
    public int Transfers {get;set;}
    public int FreeSignings {get;set;}
    public int Reviews {get;set;}
    public long Volume {get;set;}
    public string Detail {get;set;}="";
}
public sealed class SimulationJob
{
    public Guid Id {get;set;}
    public string Kind {get;set;}="";
    public string Status {get;set;}="queued";
    public string Config {get;set;}="";
    public string Phase {get;set;}="";
    public int Done {get;set;}
    public int Total {get;set;}
    public string Log {get;set;}="";
    public string? Report {get;set;}
    public string? PerformanceJson {get;set;}
    public string? Error {get;set;}
    public DateTime CreatedUtc {get;set;}
    public DateTime? FinishedUtc {get;set;}
    public bool CancelRequested {get;set;}
}
public sealed record JobOptions(int Year,int Seed,string Region="JHT",Gender Gender=Gender.M,int Seasons=25,int Runs=1);
public sealed record LabSeason(int Year,int Clubs,int Players,int Matches,int Goals,double AverageOverall,long Cash,long Debt,int Vulnerable,int Intervention,
    int Retirements,int Transfers,int Loans,int Dissolutions,int Admissions,Dictionary<int,int> Divisions,string[] Champions,List<LabDivision>? Categories=null,CourseMarketMetrics? Market=null);
public sealed record LabDivision(int Division,int Clubs,int Players,int Matches,int Goals,double Overall,long Cash,long Debt,int Promotions,int Relegations,int Dissolutions);
public sealed record LabRun(int Seed,List<LabSeason> Seasons);
public sealed record LabReport(JobOptions Config,List<LabRun> Runs);
