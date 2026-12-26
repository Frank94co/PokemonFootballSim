using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Domain;
using PokemonFootballSim.Application;

namespace PokemonFootballSim.Infrastructure;

public sealed class FootballDb(DbContextOptions<FootballDb> options) : DbContext(options)
{
    public DbSet<Course> Courses => Set<Course>();
    public DbSet<CourseTeam> Teams => Set<CourseTeam>();
    public DbSet<Player> Players => Set<Player>();
    public DbSet<Fixture> Fixtures => Set<Fixture>();
    public DbSet<Standing> Standings => Set<Standing>();

    protected override void OnModelCreating(ModelBuilder b)
    {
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
            .Select(c=>new CourseSummary(c.Id,c.Region,c.Gender,c.Year,c.Seed,c.Status,c.PreviousCourseId)).ToListAsync(ct);
    public Task<Course?> Find(string region,Gender gender,int year,CancellationToken ct)=>
        Complete.SingleOrDefaultAsync(c=>c.Region==region&&c.Gender==gender&&c.Year==year,ct);
    public Task<Course?> Load(Guid id,CancellationToken ct)=>Complete.SingleOrDefaultAsync(c=>c.Id==id,ct);
    public Task<Course?> LoadCupHistory(Guid id,CancellationToken ct)=>db.Courses.AsNoTracking().Include(c=>c.Teams).Include(c=>c.Table)
        .Include(c=>c.Fixtures.Where(f=>f.Division==0&&f.Stage=="Final")).AsSplitQuery().SingleOrDefaultAsync(c=>c.Id==id,ct);
    public async Task Add(Course course,CancellationToken ct)
    {
        db.Courses.Add(course);
        await db.SaveChangesAsync(ct);
    }
    public async Task Save(CancellationToken ct)=>await db.SaveChangesAsync(ct);
}
