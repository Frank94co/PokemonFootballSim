using System.Data;
using Microsoft.EntityFrameworkCore;
using PokemonFootballSim.Application;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Infrastructure;
public sealed class WorldWindowService(FootballDb db,Catalog catalog)
{
    public async Task<string> Run(int year,string kind,CancellationToken ct)
    {
        await using var transaction=await db.Database.BeginTransactionAsync(IsolationLevel.Serializable,ct);
        var existing=await db.WorldWindows.AsNoTracking().SingleOrDefaultAsync(w=>w.Year==year&&w.Kind==kind,ct);
        if(existing is not null)return $"Ya archivado: {existing.Detail}";
        bool institutions=kind=="institutions";
        if(!institutions&&!Enum.TryParse<Gender>(kind,out _))throw new ArgumentException("Ventana inválida.");
        var gender=institutions?Gender.M:Enum.Parse<Gender>(kind);
        IQueryable<Course> query=db.Courses.AsNoTracking().Where(c=>c.Year==year&&(institutions||c.Gender==gender)).Include(c=>c.Teams);
        if(!institutions)query=query.Include(c=>c.Players);
        var courses=await query.AsSplitQuery().ToListAsync(ct);
        int required=institutions?18:9;
        if(courses.Count!=required||courses.Any(c=>c.Status!=CourseStatus.Ready||c.ManagementJson is null||ManagementEngine.Read(c).SettledYear!=year-1))
            return "Ventana omitida: faltan cursos preparados o alguno ya comenzó/sin gestión. No se modificó el historial.";
        var ids=courses.Select(c=>c.Id).ToArray();
        if(await db.Fixtures.AsNoTracking().AnyAsync(f=>ids.Contains(f.CourseId)&&(f.HomeGoals!=null||f.AwayGoals!=null),ct))
            return "Ventana omitida: existen partidos disputados.";
        var oldPlayers=courses.SelectMany(c=>c.Players).ToDictionary(p=>(p.CourseId,p.Id));
        var oldRatings=courses.SelectMany(c=>c.Teams).ToDictionary(t=>(t.CourseId,t.TeamId),t=>(t.Attack,t.Defense));
        var window=institutions?WorldMarket.Consolidate(courses,year,ct):WorldMarket.Run(courses,year,gender,catalog.LoadNames(),ct);
        foreach(var c in courses)
        {
            var revision=c.Revision;
            int changed=await db.Courses.Where(x=>x.Id==c.Id&&x.Revision==revision&&x.Status==CourseStatus.Ready)
                .ExecuteUpdateAsync(set=>set.SetProperty(x=>x.ManagementJson,c.ManagementJson).SetProperty(x=>x.Revision,x=>x.Revision+1),ct);
            if(changed!=1)throw new DbUpdateConcurrencyException("Un curso cambió durante la ventana.");
        }
        var newPlayers=courses.SelectMany(c=>c.Players).ToDictionary(p=>(p.CourseId,p.Id));
        db.Players.RemoveRange(oldPlayers.Where(k=>!newPlayers.ContainsKey(k.Key)).Select(k=>k.Value));
        db.Players.AddRange(newPlayers.Where(k=>!oldPlayers.ContainsKey(k.Key)).Select(k=>k.Value));
        foreach(var t in courses.SelectMany(c=>c.Teams).Where(t=>oldRatings[(t.CourseId,t.TeamId)]!=(t.Attack,t.Defense)))
        {
            db.Teams.Attach(t);db.Entry(t).Property(x=>x.Attack).IsModified=true;db.Entry(t).Property(x=>x.Defense).IsModified=true;
        }
        db.WorldWindows.Add(window);await db.SaveChangesAsync(ct);await transaction.CommitAsync(ct);return window.Detail;
    }
}
