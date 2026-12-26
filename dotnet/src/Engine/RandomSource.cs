using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;

namespace PokemonFootballSim.Engine;

// Stable across process/architecture. Does not promise Python's RNG sequence.
public sealed class RandomSource
{
    private ulong _state;
    public RandomSource(string seed)
    {
        _state = BinaryPrimitives.ReadUInt64LittleEndian(SHA256.HashData(Encoding.UTF8.GetBytes(seed)));
    }
    private ulong Next64()
    {
        _state += 0x9E3779B97F4A7C15UL;
        var z = _state;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
        return z ^ (z >> 31);
    }
    public double NextDouble() => (Next64() >> 11) * (1.0 / (1UL << 53));
    public int Next(int min, int max)
    {
        if (max <= min) throw new ArgumentOutOfRangeException(nameof(max));
        return min + (int)(NextDouble() * (max - min));
    }
    public T Pick<T>(IReadOnlyList<T> items) => items[Next(0, items.Count)];
    public double Normal() => Math.Sqrt(-2 * Math.Log(Math.Max(NextDouble(), 1e-15))) * Math.Cos(2 * Math.PI * NextDouble());
    public void Shuffle<T>(IList<T> items)
    {
        for (var i = items.Count - 1; i > 0; i--)
        {
            var j = Next(0, i + 1);
            (items[i], items[j]) = (items[j], items[i]);
        }
    }
}
