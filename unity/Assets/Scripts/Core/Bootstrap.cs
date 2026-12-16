using NavBharat.Geo;
using NavBharat.Telemetry;
using NavBharat.Simulation;
using NavBharat.UI;
using UnityEngine;

namespace NavBharat.Core
{
    /// <summary>
    /// Entry point. The project ships with no scene content: everything below is created here, so a
    /// fresh clone runs from an empty scene without any manual wiring.
    /// </summary>
    public sealed class Bootstrap : MonoBehaviour
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AutoStart()
        {
            if (FindAnyObjectByType<Bootstrap>() != null) return;
            var go = new GameObject("[NavBharat]");
            go.AddComponent<Bootstrap>();
            DontDestroyOnLoad(go);
        }

        [Header("Runtime")]
        public bool loadNews = true;
        public int citizensPerSettlement = 14;

        private void Awake()
        {
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = 60;

            Camera cam = Camera.main;
            if (cam == null)
            {
                var camGo = new GameObject("Main Camera");
                camGo.tag = "MainCamera";
                cam = camGo.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.05f, 0.07f, 0.09f);
                camGo.AddComponent<AudioListener>();
            }

            Light sun = FindAnyObjectByType<Light>();
            if (sun == null)
            {
                var lightGo = new GameObject("Sun");
                sun = lightGo.AddComponent<Light>();
                sun.type = LightType.Directional;
                sun.intensity = 1.35f;
                sun.color = new Color(1f, 0.86f, 0.66f);
                sun.shadows = LightShadows.Soft;
                lightGo.transform.rotation = Quaternion.Euler(14f, 112f, 0f);
            }

            var app = new GameObject("App");
            app.transform.SetParent(transform, false);

            var postFx = app.AddComponent<NavBharat.Rendering.PostFx>();
            postFx.Initialise();

            var lighting = app.AddComponent<NavBharat.Rendering.LightingPresets>();
            lighting.Sun = sun;
            lighting.Apply(NavBharat.Rendering.TimeOfDay.GoldenHour, true);

            var telemetry = app.AddComponent<TelemetryWriter>();
            var hierarchy = app.AddComponent<GeoHierarchyService>();
            var map = app.AddComponent<ReliefMapBuilder>();
            var settlement = app.AddComponent<SettlementGenerator>();
            var civic = app.AddComponent<CivicSimulation>();
            var drill = app.AddComponent<DrilldownController>();
            var hud = app.AddComponent<DrilldownHUD>();

            map.Initialise();
            hierarchy.Initialise();
            settlement.Initialise(civic);
            civic.Initialise(telemetry, hierarchy, settlement);
            drill.Initialise(cam, hierarchy, map, settlement, civic);
            hud.Initialise(drill, civic, hierarchy);

            telemetry.Write("session.start", "{\"build\":\"" + Application.version + "\"}");
            Debug.Log("[NavBharat] boot complete");
        }
    }
}
