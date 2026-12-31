using System.Data.Common;
using System.Text;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Infrastructure;

// Only used for new successor graphs, never to update historical results.
// Explicit column mapping is covered by equivalence and rollback tests.
internal static class SqliteSeasonWriter
{
    private static string? Pack(string? value)=>value is null?null:MatchReportStorage.Encode(value);

    public static async Task AddSuccessor(FootballDb db,Course previous,Course next,CancellationToken ct)
    {
        await using var transaction=await db.Database.BeginTransactionAsync(ct);
        var connection=db.Database.GetDbConnection();
        var tx=transaction.GetDbTransaction();
        // A bounded VALUES batch stays below even SQLite's historical 999-variable limit.
        await Insert(connection,tx,"Courses",
            ["Id","Region","Gender","Year","Seed","PreviousCourseId","ManagementJson","Revision","ImportNote","ArchiveOnly","Status"],
            new[]{next},c=>[c.Id,c.Region,(int)c.Gender,c.Year,c.Seed,c.PreviousCourseId,Pack(c.ManagementJson),c.Revision,c.ImportNote,c.ArchiveOnly?1:0,(int)c.Status],ct);
        await Insert(connection,tx,"Teams",
            ["CourseId","TeamId","Name","City","InstitutionId","ParentId","CupEligible","Territory","Side","Division","Group","Attack","Defense"],
            next.Teams,t=>[t.CourseId,t.TeamId,t.Name,t.City,t.InstitutionId,t.ParentId,t.CupEligible?1:0,t.Territory,t.Side,t.Division,t.Group,t.Attack,t.Defense],ct);
        await Insert(connection,tx,"Players",
            ["CourseId","Id","TeamId","FirstName","LastName","Nationality","Position","Number","BirthYear","Overall"],
            next.Players,p=>[p.CourseId,p.Id,p.TeamId,p.FirstName,p.LastName,p.Nationality,(int)p.Position,p.Number,p.BirthYear,p.Overall],ct);
        await Insert(connection,tx,"Standings",
            ["CourseId","TeamId","Division","Group","Split","Rank","Played","Won","Drawn","Lost","GoalsFor","GoalsAgainst","Points"],
            next.Table,t=>[t.CourseId,t.TeamId,t.Division,t.Group,t.Split,t.Rank,t.Played,t.Won,t.Drawn,t.Lost,t.GoalsFor,t.GoalsAgainst,t.Points],ct);
        await Insert(connection,tx,"Fixtures",
            ["CourseId","Sequence","Division","Group","Matchday","Stage","HomeId","AwayId","HomeGoals","AwayGoals","HomePenalties","AwayPenalties","ReportJson","LegacyStatus","LegacyDate","LegacyMatchId"],
            next.Fixtures.Concat(previous.Fixtures.Where(f=>f.Division==-1)),
            f=>[f.CourseId,f.Sequence,f.Division,f.Group,f.Matchday,f.Stage,f.HomeId,f.AwayId,f.HomeGoals,f.AwayGoals,f.HomePenalties,f.AwayPenalties,Pack(f.ReportJson),f.LegacyStatus,f.LegacyDate,f.LegacyMatchId],ct);
        await transaction.CommitAsync(ct);
    }

    private static async Task Insert<T>(DbConnection connection,DbTransaction tx,string table,string[] columns,
        IEnumerable<T> rows,Func<T,object?[]> values,CancellationToken ct)
    {
        int batchSize=240/columns.Length;
        string prefix=$"INSERT INTO \"{table}\" ({string.Join(",",columns.Select(c=>"\""+c+"\""))}) VALUES ";
        foreach(var batch in rows.Chunk(batchSize))
        {
            ct.ThrowIfCancellationRequested();
            await using var cmd=connection.CreateCommand();cmd.Transaction=tx;
            var sql=new StringBuilder(prefix);
            for(int i=0;i<batch.Length;i++)
            {
                if(i>0)sql.Append(',');
                sql.Append('(');
                var row=values(batch[i]);
                if(row.Length!=columns.Length)throw new InvalidOperationException("Esquema de inserción de temporada inconsistente.");
                for(int j=0;j<row.Length;j++)
                {
                    if(j>0)sql.Append(',');
                    var parameter=cmd.CreateParameter();
                    parameter.ParameterName="$p"+(i*columns.Length+j);
                    parameter.Value=row[j]??DBNull.Value;
                    cmd.Parameters.Add(parameter);sql.Append(parameter.ParameterName);
                }
                sql.Append(')');
            }
            cmd.CommandText=sql.ToString();
            if(await cmd.ExecuteNonQueryAsync(ct)!=batch.Length)
                throw new InvalidOperationException("No se guardaron todas las filas de la temporada.");
        }
    }
}
