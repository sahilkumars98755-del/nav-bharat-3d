using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace NavBharat.Rendering
{
    /// <summary>
    /// URP post-processing: ACES tonemapping, bloom, colour grading and vignette on a global volume.
    ///
    /// The volume is built at runtime rather than shipped as an asset, so a fresh clone gets the look
    /// without a scene or a profile asset to wire up. If the URP package is missing the component
    /// stays null and the game still runs ungraded - post-processing must never be a hard dependency.
    /// </summary>
    public sealed class PostFx : MonoBehaviour
    {
        public static PostFx Instance { get; private set; }

        public Volume Volume { get; private set; }
        public bool Active { get { return _bloom != null; } }

        private Bloom _bloom;
        private ColorAdjustments _grade;
        private Vignette _vignette;
        private Tonemapping _tonemap;

        public void Initialise()
        {
            Instance = this;

            Volume = gameObject.AddComponent<Volume>();
            Volume.isGlobal = true;
            Volume.priority = 10f;

            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            profile.name = "NavBharatPostFx";
            Volume.sharedProfile = profile;

            _tonemap = profile.Add<Tonemapping>(true);
            if (_tonemap != null) _tonemap.mode.value = TonemappingMode.ACES;   // filmic, not clipped

            _bloom = profile.Add<Bloom>(true);
            if (_bloom != null)
            {
                _bloom.threshold.value = 0.92f;
                _bloom.intensity.value = 0.55f;
                _bloom.scatter.value = 0.72f;
                _bloom.highQualityFiltering.value = false;   // mobile: keep the cheap path
            }

            _grade = profile.Add<ColorAdjustments>(true);
            if (_grade != null)
            {
                _grade.postExposure.value = 0.15f;
                _grade.contrast.value = 8f;
                _grade.saturation.value = 12f;
                _grade.colorFilter.value = new Color(1.02f, 0.99f, 0.94f);
            }

            _vignette = profile.Add<Vignette>(true);
            if (_vignette != null)
            {
                _vignette.intensity.value = 0.28f;
                _vignette.smoothness.value = 0.45f;
            }

            Debug.Log(Active
                ? "[NavBharat] post-processing: ACES + bloom + grading + vignette"
                : "[NavBharat] URP volume components unavailable; running ungraded");
        }

        public void ApplyMood(Color tint, float exposure, float saturation, float bloom, float vignette)
        {
            if (_grade != null)
            {
                _grade.colorFilter.value = tint;
                _grade.postExposure.value = exposure;
                _grade.saturation.value = saturation;
            }
            if (_bloom != null) _bloom.intensity.value = bloom;
            if (_vignette != null) _vignette.intensity.value = vignette;
        }
    }
}
