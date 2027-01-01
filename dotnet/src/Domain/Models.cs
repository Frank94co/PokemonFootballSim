namespace PokemonFootballSim.Domain;

public enum Gender { M, F }
public enum Position { GK, DEF, MID, FWD }
public enum CourseStatus { Ready, Completed }

public sealed record Federation(string Code, string Name, string Slug, string Color);
public sealed record CatalogTeam(string Id, string Region, Gender Gender, string Name,
    string City, int Division, string Group, string InstitutionId, string InstitutionName,
    string? ParentId, bool CupEligible, double Attack, double Defense, string? Stadium,
    string? History, string? Size, string? Territory = null, string? Side = null, CatalogIdentity? Identity = null);

public sealed record CatalogIdentity(string? Founded,string? Colors,string? Inspiration,string? Identity,string? Philosophy,string? Situation,string? Notes,string? Surface,string? Capacity,string? Predecessor);

public sealed class Course
{
    public Guid Id { get; set; }
    public string Region { get; set; } = "";
    public Gender Gender { get; set; }
    public int Year { get; set; }
    public int Seed { get; set; }
    public Guid? PreviousCourseId { get; set; }
    public string? ManagementJson { get; set; }
    public int Revision { get; set; }
    public string? ImportNote { get; set; }
    public bool ArchiveOnly { get; set; }
    public CourseStatus Status { get; set; }
    public List<CourseTeam> Teams { get; set; } = [];
    public List<Player> Players { get; set; } = [];
    public List<Fixture> Fixtures { get; set; } = [];
    public List<Standing> Table { get; set; } = [];
}

public sealed class CourseTeam
{
    public Guid CourseId { get; set; }
    public string TeamId { get; set; } = "";
    public string Name { get; set; } = "";
    public string City { get; set; } = "";
    public string InstitutionId { get; set; } = "";
    public string? ParentId { get; set; }
    public bool CupEligible { get; set; }
    public string? Territory { get; set; }
    public string? Side { get; set; }
    public int Division { get; set; }
    public string Group { get; set; } = "";
    public double Attack { get; set; }
    public double Defense { get; set; }
}

public sealed class Player
{
    public Guid CourseId { get; set; }
    public string Id { get; set; } = "";
    public string TeamId { get; set; } = "";
    public string FirstName { get; set; } = "";
    public string LastName { get; set; } = "";
    public string? Nationality { get; set; }
    public Position Position { get; set; }
    public int Number { get; set; }
    public int BirthYear { get; set; }
    public double Overall { get; set; }
}

public sealed class Fixture
{
    public Guid CourseId { get; set; }
    public int Sequence { get; set; }
    public int Division { get; set; }
    public string Group { get; set; } = "";
    public int Matchday { get; set; }
    public string Stage { get; set; } = "Liga";
    public string HomeId { get; set; } = "";
    public string AwayId { get; set; } = "";
    public int? HomeGoals { get; set; }
    public int? AwayGoals { get; set; }
    public int? HomePenalties { get; set; }
    public int? AwayPenalties { get; set; }
    public string? ReportJson { get; set; }
    public string? LegacyStatus { get; set; }
    public string? LegacyDate { get; set; }
    public long? LegacyMatchId { get; set; }
    public bool Played => HomeGoals.HasValue && AwayGoals.HasValue;
}

public sealed class Standing
{
    public Guid CourseId { get; set; }
    public string TeamId { get; set; } = "";
    public int Division { get; set; }
    public string Group { get; set; } = "";
    public string? Split { get; set; }
    public int Rank { get; set; }
    public int Played { get; set; }
    public int Won { get; set; }
    public int Drawn { get; set; }
    public int Lost { get; set; }
    public int GoalsFor { get; set; }
    public int GoalsAgainst { get; set; }
    public int Points { get; set; }
    public int GoalDifference => GoalsFor - GoalsAgainst;
}

public sealed record PlayerSnapshot(string Id, string Name, Position Position, int Number, double Overall);
public sealed record SideReport(string TeamId, string Formation, IReadOnlyList<PlayerSnapshot> Starting,
    IReadOnlyList<PlayerSnapshot> Bench,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SuspendedPlayer>? Suspended=null);
public sealed record SuspendedPlayer(string Id,string Name,string Reason);
public sealed record MatchEvent(int Minute, string TeamId, string PlayerId, string PlayerName, string Kind,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] string? PlayerOutId=null,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] string? PlayerOutName=null,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] string? AssistId=null,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] string? AssistName=null);
public sealed record PenaltyKick(int Number,string TeamId,string PlayerId,string PlayerName,bool Scored);
public sealed record MatchReport(SideReport Home, SideReport Away, IReadOnlyList<MatchEvent> Events,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<PenaltyKick>? Shootout=null,
    [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] int? DurationMinutes=null);
