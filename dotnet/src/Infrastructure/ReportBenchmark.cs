using System.Diagnostics;
using System.Text;
using Microsoft.Data.Sqlite;

namespace PokemonFootballSim.Infrastructure;

public sealed record ReportBenchmarkResult(int SchemaVersion,int Requested,int Sampled,int CoursesWithReports,long OriginalJsonBytes,
    long EncodedBytes,double EncodeMs,double DecodeMs,string Scope,string Runtime);

/// <summary>Measures codec CPU/wall cost separately from EF and database writes.</summary>
public static class ReportBenchmark
{
    public static ReportBenchmarkResult Run(string path,int limit=3000)
    {
        if(limit is <1 or >10000)throw new ArgumentOutOfRangeException(nameof(limit));
        if(!File.Exists(path))throw new FileNotFoundException("Base SQLite inexistente.",path);
        using var db=new SqliteConnection(new SqliteConnectionStringBuilder
        {DataSource=Path.GetFullPath(path),Mode=SqliteOpenMode.ReadOnly,Pooling=false}.ToString());
        db.Open();
        // Distribute the sample among archived courses rather than only one league.
        var ids=new List<string>();
        using(var cmd=db.CreateCommand())
        {
            cmd.CommandText="SELECT Id FROM Courses WHERE EXISTS (SELECT 1 FROM Fixtures f WHERE f.CourseId=Courses.Id AND f.ReportJson IS NOT NULL) ORDER BY Year,Region,Gender";
            using var rows=cmd.ExecuteReader();while(rows.Read())ids.Add(rows.GetString(0));
        }
        if(ids.Count==0)throw new InvalidOperationException("No hay actas que medir.");
        int n=0,used=0;
        long plainBytes=0,packedBytes=0;
        var encode=new Stopwatch();var decode=new Stopwatch();
        using var select=db.CreateCommand();
        select.CommandText="SELECT ReportJson FROM Fixtures WHERE CourseId=$course AND ReportJson IS NOT NULL ORDER BY Sequence LIMIT $limit";
        var course=select.Parameters.Add("$course",SqliteType.Text);
        var count=select.Parameters.Add("$limit",SqliteType.Integer);
        int perCourse=Math.Max(1,limit/ids.Count);
        // Small warm-up excluded from timing; sample still remains read-only.
        var warm=MatchReportStorage.Encode(new string('x',2048));_=MatchReportStorage.Decode(warm);
        foreach(var id in ids)
        {
            if(n>=limit)break;
            course.Value=id;count.Value=Math.Min(perCourse,limit-n);
            using var rows=select.ExecuteReader();
            int local=0;
            while(rows.Read())
            {
                string json=MatchReportStorage.Decode(rows.GetString(0));
                encode.Start();string packed=MatchReportStorage.Encode(json);encode.Stop();
                decode.Start();string restored=MatchReportStorage.Decode(packed);decode.Stop();
                if(restored!=json)throw new InvalidDataException("La compresión no es reversible.");
                plainBytes+=Encoding.UTF8.GetByteCount(json);packedBytes+=Encoding.UTF8.GetByteCount(packed);
                n++;local++;
            }
            if(local>0)used++;
        }
        return new(1,limit,n,used,plainBytes,packedBytes,encode.Elapsed.TotalMilliseconds,decode.Elapsed.TotalMilliseconds,
            "Primeras actas por curso; muestra distribuida, no aleatoria. Cronómetros del codec; excluyen consultas SQLite y escritura.",
            System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription);
    }
}
