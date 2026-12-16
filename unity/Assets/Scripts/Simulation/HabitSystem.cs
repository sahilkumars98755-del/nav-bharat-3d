using System.Collections.Generic;
using NavBharat.Core;

namespace NavBharat.Simulation
{
    /// <summary>
    /// The civic bad habits citizens commit, with base probabilities. A district's seed perturbs the
    /// weights, so one ward is a honking ward and another is a littering ward -- and it stays that
    /// way across sessions.
    /// </summary>
    public static class HabitSystem
    {
        public struct Habit
        {
            public string Id;
            public string Label;
            public float Weight;
            public float BaseSeverity;

            public Habit(string id, string label, float weight, float baseSeverity)
            {
                Id = id; Label = label; Weight = weight; BaseSeverity = baseSeverity;
            }
        }

        public static readonly Habit[] Catalogue =
        {
            new Habit("LITTERING",            "Dropping litter",            0.26f, 0.35f),
            new Habit("WRONG_SIDE_RIDING",    "Riding the wrong way",       0.18f, 0.55f),
            new Habit("HONKING",              "Honking in a silent zone",   0.22f, 0.30f),
            new Habit("SPITTING",             "Spitting in public",         0.12f, 0.40f),
            new Habit("WATER_WASTE",          "Leaving a tank overflowing", 0.11f, 0.60f),
            new Habit("WASTE_NOT_SEGREGATED", "Not segregating waste",      0.11f, 0.45f),
        };

        public static Habit Pick(DeterministicRandom rng)
        {
            float total = 0f;
            for (int i = 0; i < Catalogue.Length; i++) total += Catalogue[i].Weight;
            float roll = rng.Value * total;
            for (int i = 0; i < Catalogue.Length; i++)
            {
                roll -= Catalogue[i].Weight;
                if (roll <= 0f) return Catalogue[i];
            }
            return Catalogue[Catalogue.Length - 1];
        }

        public static Habit ById(string id)
        {
            for (int i = 0; i < Catalogue.Length; i++)
            {
                if (Catalogue[i].Id == id) return Catalogue[i];
            }
            return Catalogue[0];
        }

        /// <summary>Per-district habit pressure: some wards really are worse at one thing.</summary>
        public static Dictionary<string, float> PressureFor(int districtSeed)
        {
            var rng = new DeterministicRandom(districtSeed, "habit-pressure");
            var map = new Dictionary<string, float>();
            for (int i = 0; i < Catalogue.Length; i++)
            {
                map[Catalogue[i].Id] = 0.6f + rng.Value * 0.9f;
            }
            return map;
        }
    }
}
