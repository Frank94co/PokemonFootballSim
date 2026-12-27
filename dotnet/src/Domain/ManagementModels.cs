namespace PokemonFootballSim.Domain;

// A versioned snapshot stored with the successor; never edits a historical squad.
public sealed class ManagementState
{
    public int Version {get;set;}=1;
    // Optional: older economic snapshots remain readable without audit data.
    public MarketWindowAudit? InternationalMarket {get;set;}
    public MarketWindowAudit? DomesticMarket {get;set;}
    public int Year {get;set;}
    public int? SettledYear {get;set;}
    public int LastWomenIntake {get;set;}
    public Dictionary<string,ClubFund> Funds {get;set;}=[];
    public Dictionary<string,Employment> Contracts {get;set;}=[];
    public List<AcademyPlayer> Academy {get;set;}=[];
    public List<FreePlayer> FreeAgents {get;set;}=[];
    public List<SeasonLoan> Loans {get;set;}=[];
    public List<MarketMovement> Movements {get;set;}=[];
    public List<ClubEvent> Events {get;set;}=[];
    public List<Guid> SettledInternationalEditions {get;set;}=[];
    public Dictionary<string,AnnualAccount> Accounts {get;set;}=[];
}
public sealed class ClubFund
{
    public long Balance {get;set;}
    public long Debt {get;set;}
    public int DistressYears {get;set;}
    public string Status {get;set;}="Solvente";
    public int Founded {get;set;}
    public double Support {get;set;}
    public int AcademyLevel {get;set;}
    public double CommercialEfficiency {get;set;}=1;
    public double CostPressure {get;set;}=1;
    public string OwnerType {get;set;}="Asociación";
    public string OwnerName {get;set;}="Asamblea de socios";
    public long OwnerReserve {get;set;}
    public long ExpectedRevenue {get;set;}
    public long PayrollLimit {get;set;}
    public long TransferLimit {get;set;}
    public long CashReserve {get;set;}
}
public sealed record Employment(string PlayerId,string OwnerId,int StartYear,int EndYear,long Wage);
public sealed record AcademyPlayer(string Id,string TeamId,string FirstName,string LastName,Position Position,int BirthYear,double Overall,double Potential,int IntakeYear);
public sealed record FreePlayer(Player Player,int ReleasedYear,string LastTeam);
public sealed record SeasonLoan(string PlayerId,string LenderId,string BorrowerId,int StartYear,int EndYear,long WageShare,int OriginalNumber);
public sealed record MarketMovement(string PlayerId,string Name,string Kind,string? From,string? To,long Fee=0);
public sealed record ClubEvent(string TeamId,string Kind,string Description,string? SuccessorId=null);
public sealed class AnnualAccount
{
    public string TeamId {get;set;}="";
    public string TeamName {get;set;}="";
    public int Division {get;set;}
    public long Opening {get;set;}
    public long OpeningDebt {get;set;}
    public long Gate {get;set;}
    public long TV {get;set;}
    public long Sponsors {get;set;}
    public long Commercial {get;set;}
    public long Prizes {get;set;}
    public long International {get;set;}
    public long Wages {get;set;}
    public long Operations {get;set;}
    public long Facilities {get;set;}
    public long Travel {get;set;}
    public long Academy {get;set;}
    public long Severance {get;set;}
    public long TransfersIn {get;set;}
    public long TransfersOut {get;set;}
    public long ForeignTransfersIn {get;set;}
    public long ForeignTransfersOut {get;set;}
    public long InternalIn {get;set;}
    public long InternalOut {get;set;}
    public long Borrowing {get;set;}
    public long Principal {get;set;}
    public long Interest {get;set;}
    public long CapitalExpenditure {get;set;}
    public long OwnerFunding {get;set;}
    public long Dividends {get;set;}
    public long Closing {get;set;}
    public long ClosingDebt {get;set;}
    public long Recurring=>Gate+TV+Sponsors+Commercial;
    public long Income=>Recurring+Prizes+International+TransfersIn+ForeignTransfersIn;
    public long Expenses=>Wages+Operations+Facilities+Travel+Academy+Severance+TransfersOut+ForeignTransfersOut+Interest+CapitalExpenditure;
    public long Result=>Income-Expenses;
    public long CalculatedClosing=>Opening+Result+Borrowing-Principal+OwnerFunding-Dividends+InternalIn-InternalOut;
}


public sealed class MarketWindowAudit
{
    public int Considered {get;set;}
    public int EligibleBuyers {get;set;}
    public int BuyersActive {get;set;}
    public int NoDeal {get;set;}
    public int NoBudget {get;set;}
    public int LiquidityRejected {get;set;}
    public int PayrollRejected {get;set;}
    public int ForeignLimitRejected {get;set;}
    public int NoCandidate {get;set;}
    public int PaidPurchases {get;set;}
    public int FreePurchases {get;set;}
    public int PaidSales {get;set;}
}

public sealed record MarketDivisionMetrics(int Division,int Clubs,int Solvent,int WithBudget,int ActiveBuyers,
    int DomesticTransfers,int DomesticFree,int Loans,int InternationalTransfers,int InternationalFree,
    int DomesticSales,int InternationalSales,long DomesticFees,long InternationalFees,
    long AvailableBudget,long Cash,long Debt,double? AverageArrivalAge);
public sealed record CourseMarketMetrics(string Region,string Gender,int Year,int? SettledYear,
    IReadOnlyList<MarketDivisionMetrics> Divisions,MarketWindowAudit? InternationalAudit,MarketWindowAudit? DomesticPaidAudit=null);
