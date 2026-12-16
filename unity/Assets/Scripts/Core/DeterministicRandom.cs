using System;

namespace NavBharat.Core
{
    /// <summary>
    /// xorshift128 PRNG. Every random draw in the app goes through one of these, seeded from a
    /// hierarchy node seed plus a named stream. That is what makes "Ward 7, Kochi" identical on
    /// every device and every launch -- nothing about a settlement is stored, it is regenerated.
    /// </summary>
    public sealed class DeterministicRandom
    {
        private uint _x, _y, _z, _w;

        public DeterministicRandom(int seed, string stream = "")
        {
            int mixed = seed;
            if (!string.IsNullOrEmpty(stream))
            {
                unchecked
                {
                    int h = unchecked((int)2166136261);   // FNV-1a basis overflows int
                    for (int i = 0; i < stream.Length; i++)
                    {
                        h ^= stream[i];
                        h *= 16777619;
                    }
                    mixed ^= h;
                }
            }
            unchecked
            {
                _x = (uint)mixed | 1u;
                _y = _x * 1812433253u + 1u;
                _z = _y * 1812433253u + 1u;
                _w = _z * 1812433253u + 1u;
            }
            for (int i = 0; i < 8; i++) { NextUInt(); }
        }

        public uint NextUInt()
        {
            unchecked
            {
                uint t = _x ^ (_x << 11);
                _x = _y; _y = _z; _z = _w;
                _w = _w ^ (_w >> 19) ^ t ^ (t >> 8);
                return _w;
            }
        }

        /// <summary>Uniform in [0,1).</summary>
        public float Value { get { return (NextUInt() >> 8) / 16777216f; } }

        public float Range(float min, float max) { return min + (max - min) * Value; }
        public int Range(int minInclusive, int maxExclusive)
        {
            if (maxExclusive <= minInclusive) return minInclusive;
            return minInclusive + (int)(NextUInt() % (uint)(maxExclusive - minInclusive));
        }

        public bool Chance(float probability) { return Value < probability; }

        public T Pick<T>(T[] items)
        {
            if (items == null || items.Length == 0) return default(T);
            return items[Range(0, items.Length)];
        }
    }
}
