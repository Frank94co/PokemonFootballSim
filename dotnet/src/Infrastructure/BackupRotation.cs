using System.Globalization;

namespace PokemonFootballSim.Infrastructure;

// Dedicated automatic directory: only filenames created by this rotation scheme
// are candidates for retention. Never delete old backups before a new verified one.
public static class BackupRotation
{
    private const string Prefix="pfs-auto-";
    private static readonly string Timestamp="yyyyMMdd'T'HHmmssfff'Z'";
    public static IReadOnlyList<string> Existing(string directory)
    {
        if(!Directory.Exists(directory))return [];
        return Directory.EnumerateFiles(directory,"pfs-auto-*.db",SearchOption.TopDirectoryOnly)
            .Where(path=>DateTimeOffset.TryParseExact(Path.GetFileNameWithoutExtension(path)[Prefix.Length..],Timestamp,
                CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal,out _))
            .OrderByDescending(path=>Path.GetFileName(path),StringComparer.Ordinal).ToArray();
    }
    public static string Run(string source,string directory,int keep)
    {
        if(keep is <1 or >30)throw new ArgumentOutOfRangeException(nameof(keep));
        source=Path.GetFullPath(source);directory=Path.TrimEndingDirectorySeparator(Path.GetFullPath(directory));
        if(string.Equals(Path.GetDirectoryName(source),directory,OperatingSystem.IsWindows()?StringComparison.OrdinalIgnoreCase:StringComparison.Ordinal))
            throw new InvalidOperationException("El directorio de rotación debe ser distinto del directorio de la base.");
        Directory.CreateDirectory(directory);
        if(!OperatingSystem.IsWindows())File.SetUnixFileMode(directory,UnixFileMode.UserRead|UnixFileMode.UserWrite|UnixFileMode.UserExecute);
        string target=Path.Combine(directory,Prefix+DateTimeOffset.UtcNow.ToString(Timestamp,CultureInfo.InvariantCulture)+".db");
        SqliteOperations.Backup(source,target);
        if(!OperatingSystem.IsWindows())File.SetUnixFileMode(target,UnixFileMode.UserRead|UnixFileMode.UserWrite);
        foreach(var old in Existing(directory).Skip(keep))File.Delete(old);
        return target;
    }
}
