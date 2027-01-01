using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Application;

namespace PokemonFootballSim.Infrastructure;

public sealed class FootballDb(DbContextOptions<FootballDb> options) : DbContext(options)
{
    public DbSet<SimulationJob> SimulationJobs=>Set<SimulationJob>();
    public DbSet<WorldWindow> WorldWindows=>Set<WorldWindow>();
    public DbSet<FifpEdition> FifpEditions => Set<FifpEdition>();
    public DbSet<Course> Courses => Set<Course>();
    public DbSet<CourseTeam> Teams => Set<CourseTeam>();
    public DbSet<Player> Players => Set<Player>();
    public DbSet<Fixture> Fixtures => Set<Fixture>();
    public DbSet<Standing> Standings => Set<Standing>();

    protected override void OnModelCreating(ModelBuilder b)
    {
        b.Entity<SimulationJob>().HasKey(x=>x.Id);
        b.Entity<WorldWindow>().HasKey(x=>new{x.Year,x.Kind});
        b.Entity<WorldWindow>().Property(x=>x.Kind).HasMaxLength(20);
        b.Entity<Course>().Property(x=>x.Revision).IsConcurrencyToken().HasDefaultValue(0);
        b.Entity<FifpEdition>().HasKey(x=>x.Id);
        b.Entity<FifpEdition>().Property(x=>x.Kind).HasMaxLength(16);
        b.Entity<FifpEdition>().HasIndex(x=>new{x.Kind,x.Gender,x.Year}).IsUnique();
        b.Entity<Course>().HasKey(x=>x.Id);
        b.Entity<Course>().Property(x=>x.Region).HasMaxLength(3);
        b.Entity<Course>().Property(x=>x.Status).IsConcurrencyToken();
        b.Entity<Course>().HasIndex(x=>new{x.Region,x.Gender,x.Year}).IsUnique();
        b.Entity<Course>().HasMany(x=>x.Teams).WithOne().HasForeignKey(x=>x.CourseId);
        b.Entity<Course>().HasMany(x=>x.Players).WithOne().HasForeignKey(x=>x.CourseId);
        b.Entity<Course>().HasMany(x=>x.Fixtures).WithOne().HasForeignKey(x=>x.CourseId);
        b.Entity<Course>().HasMany(x=>x.Table).WithOne().HasForeignKey(x=>x.CourseId);
        b.Entity<CourseTeam>().HasKey(x=>new{x.CourseId,x.TeamId});
        b.Entity<CourseTeam>().Property(x=>x.TeamId).HasMaxLength(80);
        b.Entity<Player>().HasKey(x=>new{x.CourseId,x.Id});
        b.Entity<Player>().Property(x=>x.Id).HasMaxLength(100);
        b.Entity<Player>().Property(x=>x.TeamId).HasMaxLength(80);
        b.Entity<Player>().HasIndex(x=>new{x.CourseId,x.TeamId});
        b.Entity<Fixture>().HasKey(x=>new{x.CourseId,x.Sequence});
        b.Entity<Fixture>().Property(x=>x.Sequence).ValueGeneratedNever();
        b.Entity<Fixture>().Ignore(x=>x.Played);
        if(Database.IsSqlite())
        {
            b.Entity<Fixture>().Property(x=>x.ReportJson)
                .HasConversion(v=>MatchReportStorage.Encode(v!),v=>MatchReportStorage.Decode(v!));
            b.Entity<Course>().Property(x=>x.ManagementJson)
                .HasConversion(v=>MatchReportStorage.Encode(v!),v=>MatchReportStorage.Decode(v!));
            b.Entity<FifpEdition>().Property(x=>x.Payload)
                .HasConversion(v=>MatchReportStorage.Encode(v),v=>MatchReportStorage.Decode(v));
        }
        b.Entity<Fixture>().HasIndex(x=>new{x.CourseId,x.Division,x.Matchday});
        b.Entity<Standing>().HasKey(x=>new{x.CourseId,x.TeamId});
        b.Entity<Standing>().Property(x=>x.TeamId).HasMaxLength(80);
        b.Entity<Standing>().Ignore(x=>x.GoalDifference);
    }
}

public sealed class EfCourseStore(FootballDb db) : ICourseStore
{
    private IQueryable<Course> Complete => db.Courses.Include(c=>c.Teams).Include(c=>c.Players)
        .Include(c=>c.Fixtures).Include(c=>c.Table).AsSplitQuery();

    public async Task<IReadOnlyList<CourseSummary>> List(CancellationToken ct) =>
        await db.Courses.AsNoTracking().OrderBy(c=>c.Region).ThenBy(c=>c.Gender).ThenBy(c=>c.Year)
            .Select(c=>new CourseSummary(c.Id,c.Region,c.Gender,c.Year,c.Seed,c.Status,c.PreviousCourseId,c.ArchiveOnly,c.ImportNote)).ToListAsync(ct);
    public Task<Course?> Find(string region,Gender gender,int year,CancellationToken ct)=>
        Complete.SingleOrDefaultAsync(c=>c.Region==region&&c.Gender==gender&&c.Year==year,ct);
    public Task<Course?> Load(Guid id,CancellationToken ct)=>Complete.SingleOrDefaultAsync(c=>c.Id==id,ct);
    // Advancing needs scores, participants and counts, not archived lineups.
    // Load the previous course detached; only newly generated playoffs are added.
    public async Task<Course?> LoadForAdvance(Guid id,CancellationToken ct)
    {
        var previous=await db.Courses.AsNoTracking().Include(c=>c.Teams).Include(c=>c.Players)
            .Include(c=>c.Table).AsSplitQuery().SingleOrDefaultAsync(c=>c.Id==id,ct);
        if(previous is null)return null;
        previous.Fixtures=await db.Fixtures.AsNoTracking().Where(f=>f.CourseId==id)
            .Select(f=>new Fixture{CourseId=f.CourseId,Sequence=f.Sequence,Division=f.Division,Group=f.Group,
                Matchday=f.Matchday,Stage=f.Stage,HomeId=f.HomeId,AwayId=f.AwayId,
                HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties,
                LegacyStatus=f.LegacyStatus,LegacyDate=f.LegacyDate,LegacyMatchId=f.LegacyMatchId}).ToListAsync(ct);
        return previous;
    }
    public async Task AddSuccessor(Course previous,Course successor,CancellationToken ct)
    {
        // SQLite can insert all successor rows in bounded parameterized batches.
        // SQL Server retains the existing EF path.
        if(db.Database.IsSqlite())
        {
            try{await SqliteSeasonWriter.AddSuccessor(db,previous,successor,ct);}
            catch(System.Data.Common.DbException ex){throw new DbUpdateException("No se pudo guardar el sucesor SQLite.",ex);}
            return;
        }
        // The transaction in SaveChanges commits both inserts or neither.
        db.Fixtures.AddRange(previous.Fixtures.Where(f=>f.Division==-1));
        db.Courses.Add(successor);
        await db.SaveChangesAsync(ct);
    }
    public async Task<IReadOnlyList<FifpEdition>> InternationalToSettle(Gender gender,int year,CancellationToken ct,IReadOnlyCollection<Guid>? paid=null)
    {
        var ids=paid?.ToArray()??[];
        return await db.FifpEditions.AsNoTracking().Where(e=>e.Kind=="clubs"&&e.Gender==gender&&e.Year<year&&!ids.Contains(e.Id)).OrderBy(e=>e.Year).ToListAsync(ct);
    }
    public Task<Course?> LoadForExpansion(string region,Gender gender,int year,CancellationToken ct)=>db.Courses.AsNoTracking().Include(c=>c.Teams).AsSplitQuery().Where(c=>c.Region==region&&c.Gender==gender&&c.Year<=year).OrderByDescending(c=>c.Year).FirstOrDefaultAsync(ct);
    public async Task<Course?> LoadCupHistory(Guid id,CancellationToken ct)
    {
        // Only sporting entitlements are used to draw the next supercup;
        // omit the previous course's management and compressed match reports.
        var course=await db.Courses.AsNoTracking().Where(c=>c.Id==id)
            .Select(c=>new Course{Id=c.Id,Region=c.Region,Gender=c.Gender,Year=c.Year,Seed=c.Seed,Status=c.Status,
                PreviousCourseId=c.PreviousCourseId,ArchiveOnly=c.ArchiveOnly}).SingleOrDefaultAsync(ct);
        if(course is null)return null;
        course.Teams=await db.Teams.AsNoTracking().Where(t=>t.CourseId==id).ToListAsync(ct);
        course.Table=await db.Standings.AsNoTracking().Where(t=>t.CourseId==id&&t.Division==1).ToListAsync(ct);
        course.Fixtures=await db.Fixtures.AsNoTracking().Where(f=>f.CourseId==id&&f.Division==0&&f.Stage=="Final")
            .Select(f=>new Fixture{CourseId=f.CourseId,Sequence=f.Sequence,Division=f.Division,Group=f.Group,Matchday=f.Matchday,
                Stage=f.Stage,HomeId=f.HomeId,AwayId=f.AwayId,HomeGoals=f.HomeGoals,AwayGoals=f.AwayGoals,
                HomePenalties=f.HomePenalties,AwayPenalties=f.AwayPenalties}).ToListAsync(ct);
        return course;
    }
    public async Task Add(Course course,CancellationToken ct)
    {
        db.Courses.Add(course);
        await db.SaveChangesAsync(ct);
    }
    public async Task Save(CancellationToken ct)=>await db.SaveChangesAsync(ct);
}


public sealed class EfFifpStore(FootballDb db):IFifpStore
{
    public async Task<IReadOnlyList<FifpSummary>> List(CancellationToken ct)=>await db.FifpEditions.AsNoTracking().OrderByDescending(e=>e.Year)
        .ThenBy(e=>e.Kind).ThenBy(e=>e.Gender).Select(e=>new FifpSummary(e.Id,e.Kind,e.Gender,e.Year,e.Seed)).ToListAsync(ct);
    public Task<FifpEdition?> Find(string kind,Gender gender,int year,CancellationToken ct)=>db.FifpEditions.AsNoTracking().SingleOrDefaultAsync(e=>e.Kind==kind&&e.Gender==gender&&e.Year==year,ct);
    public Task<FifpEdition?> Load(Guid id,CancellationToken ct)=>db.FifpEditions.AsNoTracking().SingleOrDefaultAsync(e=>e.Id==id,ct);
    public async Task<IReadOnlyList<FifpEdition>> History(Gender gender,string kind,CancellationToken ct)
    {
        var query=db.FifpEditions.AsNoTracking().Where(e=>e.Gender==gender);
        if(kind=="clubs")
        {
            // Club coefficients and seeding need only the last five editions.
            var recent=await query.Where(e=>e.Kind=="clubs").OrderByDescending(e=>e.Year).Take(5).ToListAsync(ct);
            return recent.OrderBy(e=>e.Year).ToArray();
        }
        // National Elo uses all national matches, but no club editions.
        return await query.Where(e=>e.Kind=="worldcup"||e.Kind=="nations").OrderBy(e=>e.Year).ToListAsync(ct);
    }
    public async Task<IReadOnlyList<Course>> Domestic(Gender gender,int year,CancellationToken ct)=>await db.Courses.AsNoTracking().Where(c=>c.Gender==gender&&c.Year==year)
        .Include(c=>c.Teams).Include(c=>c.Players).Include(c=>c.Table)
        .Include(c=>c.Fixtures.Where(f=>f.Division==0&&(f.Stage=="Final"||f.Group=="Campeonato de Alola"&&f.Stage=="Semifinales")))
        .AsSplitQuery().ToListAsync(ct);
    public async Task Add(FifpEdition edition,CancellationToken ct){db.FifpEditions.Add(edition);await db.SaveChangesAsync(ct);}
}
