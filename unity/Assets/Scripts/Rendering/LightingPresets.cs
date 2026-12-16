using System;
using NavBharat.Core;
using UnityEngine;
using UnityEngine.Rendering;

namespace NavBharat.Rendering
{
    public enum TimeOfDay { GoldenHour, Midday, Monsoon, Night }

    /// <summary>
    /// Lighting moods for the relief map. Each preset drives the sun, ambient and distance fog
    /// together, because changing only the sun colour is what makes a procedural scene look flat.
    ///
    /// Golden hour is the default: low warm sun rakes across the bevel of the relief and picks out
    /// the Western Ghats and the Himalayan front, which is where the DEM actually earns its keep.
    /// </summary>
    public sealed class LightingPresets : MonoBehaviour
    {
        public TimeOfDay Current { get; private set; } = TimeOfDay.GoldenHour;

        [Header("Sun")]
        public Light Sun;

        [Header("Blend")]
        public float TransitionSeconds = 2.5f;

        private float _blend = 1f;
        private Preset _from;
        private Preset _to;

        private struct Preset
        {
            public Color SunColor;
            public float SunIntensity;
            public float SunPitch;
            public float SunYaw;
            public Color Ambient;
            public float AmbientIntensity;
            public Color Fog;
            public float FogStart;
            public float FogEnd;
            public Color Tint;
            public float Exposure;
            public float Saturation;
            public float Bloom;
            public float Vignette;
        }

        private static readonly Preset Golden = new Preset
        {
            SunColor = new Color(1.00f, 0.86f, 0.66f), SunIntensity = 1.35f, SunPitch = 14f, SunYaw = 112f,
            Ambient = new Color(0.36f, 0.40f, 0.52f), AmbientIntensity = 0.85f,
            Fog = new Color(0.86f, 0.76f, 0.62f), FogStart = 900000f, FogEnd = 4200000f,
            Tint = new Color(1.02f, 0.99f, 0.94f), Exposure = 0.15f, Saturation = 12f,
            Bloom = 0.55f, Vignette = 0.28f,
        };

        private static readonly Preset Day = new Preset
        {
            SunColor = new Color(1.00f, 0.97f, 0.92f), SunIntensity = 1.60f, SunPitch = 62f, SunYaw = 140f,
            Ambient = new Color(0.52f, 0.58f, 0.68f), AmbientIntensity = 1.00f,
            Fog = new Color(0.74f, 0.80f, 0.88f), FogStart = 1400000f, FogEnd = 6000000f,
            Tint = new Color(1f, 1f, 1f), Exposure = 0.05f, Saturation = 4f,
            Bloom = 0.35f, Vignette = 0.18f,
        };

        private static readonly Preset Monsoon = new Preset
        {
            SunColor = new Color(0.78f, 0.84f, 0.92f), SunIntensity = 0.85f, SunPitch = 38f, SunYaw = 200f,
            Ambient = new Color(0.44f, 0.50f, 0.56f), AmbientIntensity = 1.10f,
            Fog = new Color(0.62f, 0.68f, 0.72f), FogStart = 380000f, FogEnd = 2600000f,
            Tint = new Color(0.94f, 0.98f, 1.03f), Exposure = 0.10f, Saturation = -14f,
            Bloom = 0.45f, Vignette = 0.34f,
        };

        private static readonly Preset Night = new Preset
        {
            SunColor = new Color(0.42f, 0.52f, 0.86f), SunIntensity = 0.30f, SunPitch = 28f, SunYaw = 300f,
            Ambient = new Color(0.10f, 0.13f, 0.24f), AmbientIntensity = 0.55f,
            Fog = new Color(0.06f, 0.09f, 0.17f), FogStart = 500000f, FogEnd = 3400000f,
            Tint = new Color(0.88f, 0.93f, 1.10f), Exposure = -0.35f, Saturation = -8f,
            Bloom = 1.25f, Vignette = 0.55f,
        };

        public void Apply(TimeOfDay preset, bool instant = false)
        {
            _from = Snapshot();
            _to = PresetFor(preset);
            _blend = instant ? 1f : 0f;
            Current = preset;
            if (instant) Write(_to);
        }

        public void Cycle()
        {
            switch (Current)
            {
                case TimeOfDay.GoldenHour: Apply(TimeOfDay.Monsoon); break;
                case TimeOfDay.Monsoon: Apply(TimeOfDay.Night); break;
                case TimeOfDay.Night: Apply(TimeOfDay.Midday); break;
                default: Apply(TimeOfDay.GoldenHour); break;
            }
        }

        private static Preset PresetFor(TimeOfDay p)
        {
            switch (p)
            {
                case TimeOfDay.Midday: return Day;
                case TimeOfDay.Monsoon: return Monsoon;
                case TimeOfDay.Night: return Night;
                default: return Golden;
            }
        }

        private Preset Snapshot()
        {
            var p = PresetFor(Current);
            if (Sun != null)
            {
                p.SunColor = Sun.color;
                p.SunIntensity = Sun.intensity;
                p.SunPitch = Sun.transform.eulerAngles.x;
                p.SunYaw = Sun.transform.eulerAngles.y;
            }
            p.Ambient = RenderSettings.ambientLight;
            p.AmbientIntensity = RenderSettings.ambientIntensity;
            p.Fog = RenderSettings.fogColor;
            return p;
        }

        private void Update()
        {
            if (_blend >= 1f) return;
            _blend = Mathf.Clamp01(_blend + Time.deltaTime / Mathf.Max(0.1f, TransitionSeconds));
            Write(Lerp(_from, _to, _blend));
        }

        private void Write(Preset p)
        {
            if (Sun != null)
            {
                Sun.color = p.SunColor;
                Sun.intensity = p.SunIntensity;
                Sun.transform.rotation = Quaternion.Euler(p.SunPitch, p.SunYaw, 0f);
            }
            RenderSettings.ambientLight = p.Ambient;
            RenderSettings.ambientIntensity = p.AmbientIntensity;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = p.Fog;
            RenderSettings.fogStartDistance = p.FogStart;
            RenderSettings.fogEndDistance = p.FogEnd;
            if (PostFx.Instance != null) PostFx.Instance.ApplyMood(p.Tint, p.Exposure, p.Saturation, p.Bloom, p.Vignette);
        }

        private static Preset Lerp(Preset a, Preset b, float t)
        {
            return new Preset
            {
                SunColor = Color.Lerp(a.SunColor, b.SunColor, t),
                SunIntensity = Mathf.Lerp(a.SunIntensity, b.SunIntensity, t),
                SunPitch = Mathf.Lerp(a.SunPitch, b.SunPitch, t),
                SunYaw = Mathf.Lerp(a.SunYaw, b.SunYaw, t),
                Ambient = Color.Lerp(a.Ambient, b.Ambient, t),
                AmbientIntensity = Mathf.Lerp(a.AmbientIntensity, b.AmbientIntensity, t),
                Fog = Color.Lerp(a.Fog, b.Fog, t),
                FogStart = Mathf.Lerp(a.FogStart, b.FogStart, t),
                FogEnd = Mathf.Lerp(a.FogEnd, b.FogEnd, t),
                Tint = Color.Lerp(a.Tint, b.Tint, t),
                Exposure = Mathf.Lerp(a.Exposure, b.Exposure, t),
                Saturation = Mathf.Lerp(a.Saturation, b.Saturation, t),
                Bloom = Mathf.Lerp(a.Bloom, b.Bloom, t),
                Vignette = Mathf.Lerp(a.Vignette, b.Vignette, t),
            };
        }
    }
}
