using System.Text.Json;
using PokemonFootballSim.Domain;

namespace PokemonFootballSim.Application;

public sealed class Catalog
{
    public static IReadOnlyList<Federation> Federations { get; } =
    [
        new("JHT","Johto","historico_johto","#b28c32"), new("KNT","Kanto","kanto","#c53435"),
        new("HON","Hoenn","hoenn","#258568"), new("SIN","Sinnoh","sinnoh","#627d9e"),
        new("TES","Teselia","teselia","#394455"), new("KAL","Kalos","kalos","#315b91"),
        new("ALO","Alola","alola","#e2a127"), new("GAL","Galar","galar","#943b64"),
        new("PAL","Paldea","paldea","#8345a9")
    ];

    private readonly string _directory;
    public Catalog(string directory) => _directory = directory;
    private static string? Read(JsonElement element, string key) =>
        element.TryGetProperty(key, out var v) && v.ValueKind != JsonValueKind.Null ? v.ToString() : null;
    private static int Integer(JsonElement row, string key, int fallback) =>
        row.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.Number && v.TryGetInt32(out var n) ? n : fallback;
    private static double Number(JsonElement row, string key, double fallback) =>
        row.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.Number && v.TryGetDouble(out var n) ? n : fallback;
    private static bool Boolean(JsonElement row, string key, bool fallback) =>
        row.TryGetProperty(key, out var v) && v.ValueKind is JsonValueKind.True or JsonValueKind.False ? v.GetBoolean() : fallback;

    public IReadOnlyList<CatalogTeam> Load(string region)
    {
        var federation = Federations.SingleOrDefault(x => x.Code == region)
            ?? throw new ArgumentException($"Región no reconocida: {region}");
        using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(_directory, $"catalogo_{federation.Slug}.json")));
        var johto = region == "JHT";
        var rows = doc.RootElement.GetProperty(johto ? "clubs" : "teams").EnumerateArray().ToArray();
        var namesById = rows.ToDictionary(r => Read(r, johto ? "key" : "team_id")!,
            r => Read(r,"rename") ?? Read(r,"name")!, StringComparer.Ordinal);
        var teams = new List<CatalogTeam>();
        foreach (var row in rows)
        {
            var id = Read(row, johto ? "key" : "team_id")!;
            var name = namesById[id];
            var parent = Read(row, johto ? "parent" : "parent_team_id");
            var gender = Read(row, "gender") == "F" ? Gender.F : Gender.M;
            var division = Integer(row, "division", 1);
            var group = region == "ALO" && gender == Gender.M ? Read(row,"association")! : Integer(row,"group",1).ToString();
            var size = Read(row, "size");
            var baseline = Math.Max(21, 80 - (division-1)*8);
            var historical = !string.IsNullOrWhiteSpace(Read(row,"historical_role"));
            var offset = size == "G" ? 8 : size == "S" ? -8 : 0;
            var attack = Number(row,"initial_attack", historical ? (name == "CA Trigal" ? 91 : 87) : baseline + offset);
            var defense = Number(row,"initial_defense", historical ? (name == "CA Trigal" ? 88 : 85) : baseline + offset - 3);
            teams.Add(new(id,region,gender,name,Read(row,"city") ?? "",division,group,
                Read(row,"institution_id") ?? parent ?? id,
                Read(row,"institution_name") ?? (parent is not null ? namesById.GetValueOrDefault(parent,name) : name),
                parent,Boolean(row,"cup_eligible",parent is null) && parent is null,attack,defense,
                Read(row,"stadium"),Read(row,"history") ?? Read(row,"historical_role"),size,Read(row,"territory") ?? Read(row,"association"),Read(row,"side"),
                new CatalogIdentity(Read(row,"founded"),Read(row,"colors"),Read(row,"inspiration"),Read(row,"identity"),Read(row,"philosophy"),Read(row,"situation"),Read(row,"notes"),Read(row,"surface"),Read(row,"capacity"),Read(row,"predecessor"))));
        }
        if (johto)
        {
            (string Name,string City,int Rating)[] women =
            [("Deportivo Caña Áurea","Trigal",82),("Llamas de Endrino","Endrino",82),
             ("Atlético Olivo","Olivo",74),("CDF Orquídea","Orquídea",74),("Ecruteak AU","Iris",74),
             ("CFF Kunoichi Cedro","Cedro",66),("Escorcia CFF","Escorcia",66),("Alas de Malva","Malva",66)];
            for (var i=0;i<women.Length;i++)
            {
                var w=women[i];var id=$"JHT-F-{i+1:000}";
                teams.Add(new(id,region,Gender.F,w.Name,w.City,1,"1",id,w.Name,null,true,w.Rating,w.Rating-3,null,null,null));
            }
        }
        if (teams.Any(x => x.ParentId is not null && !namesById.ContainsKey(x.ParentId)))
            throw new InvalidDataException($"Catálogo {region}: filial sin matriz.");
        return teams;
    }

    public IReadOnlyDictionary<string, TerritoryRules> LoadTerritories() =>
        JsonSerializer.Deserialize<Dictionary<string,TerritoryRules>>(File.ReadAllText(Path.Combine(_directory,"territories.json")),
            new JsonSerializerOptions { PropertyNameCaseInsensitive=true }) ?? throw new InvalidDataException("Territorios vacíos.");

    public IReadOnlyDictionary<string, NamePool> LoadNames() =>
        JsonSerializer.Deserialize<Dictionary<string, NamePool>>(File.ReadAllText(Path.Combine(_directory,"names.json")),
            new JsonSerializerOptions { PropertyNameCaseInsensitive=true }) ?? throw new InvalidDataException("Repertorio vacío.");
}

public sealed record NamePool(string[] Male, string[] Female, string[] Surnames);

public sealed record TerritoryRules(string[] Territories,string[][] Districts,int Width);
