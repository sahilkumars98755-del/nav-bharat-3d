using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using NavBharat.CivicOS;
using NavBharat.Core;
using NavBharat.Geo;
using NavBharat.Law;
using NavBharat.News;
using NavBharat.Telemetry;
using UnityEngine;

namespace NavBharat.Simulation
{
    /// <summary>
    /// The world tick. Owns citizens, live problems, and the fix-chain runner. Problems arrive from
    /// two places: real classified news (NewsEventLoader) and in-world habit events. Both end up in
    /// the same fix-chain pipeline, which is the point -- a pothole from a headline and a pothole
    /// from a simulated habit are handled by identical machinery.
    /// </summary>
    public sealed class CivicSimulation : MonoBehaviour
    {
        [Header("Pacing")]
        public float habitTickSeconds = 6f;
        public float randomProblemSeconds = 25f;
        public int maxConcurrentFixes = 3;

        public SettlementView Settlement { get; private set; }
        public GeoNode District { get; private set; }
        public IReadOnlyList<ProblemInstance> Problems { get { return _problems; } }
        public event System.Action ProblemsChanged;

        private TelemetryWriter _telemetry;
        private GeoHierarchyService _hierarchy;
        private SettlementGenerator _settlement;
        private NewsEventLoader _news;
        private FixChainCatalogue _catalogue;
        private FixChainRunner _runner;
        private GovernanceModel _governance;

        private readonly List<CitizenAgent> _citizens = new List<CitizenAgent>();
        private readonly List<ProblemInstance> _problems = new List<ProblemInstance>();
        private readonly HashSet<string> _running = new HashSet<string>();
        private DeterministicRandom _rng;
        private Material _problemMaterial;

        public FixChainRunner Runner { get { return _runner; } }
        public GovernanceModel Governance { get { return _governance; } }

        public void Initialise(TelemetryWriter telemetry, GeoHierarchyService hierarchy,
                               SettlementGenerator settlement)
        {
            _telemetry = telemetry;
            _hierarchy = hierarchy;
            _settlement = settlement;

            _catalogue = gameObject.AddComponent<FixChainCatalogue>();
            _runner = gameObject.AddComponent<FixChainRunner>();
            _governance = gameObject.AddComponent<GovernanceModel>();
            _news = gameObject.AddComponent<NewsEventLoader>();

            _runner.Initialise(telemetry, _catalogue);
            _governance.Initialise();
            _news.Initialise();

            var shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");
            _problemMaterial = new Material(shader) { color = new Color(0.85f, 0.32f, 0.24f) };

            StartCoroutine(WorldTick());
        }

        public void OnSettlementEntered(GeoNode district, SettlementView view)
        {
            ClearWorld();
            District = district;
            Settlement = view;
            _rng = new DeterministicRandom(district.seed, "civic");

            SpawnCitizens(view);
            SpawnNewsProblems(district, view);

            _telemetry.Write("settlement.enter",
                "\"districtId\":\"" + district.id + "\",\"population\":" + _citizens.Count);
            if (ProblemsChanged != null) ProblemsChanged();
        }

        private void SpawnCitizens(SettlementView view)
        {
            int count = Mathf.Clamp(8 + Mathf.RoundToInt(view.Anchors.Count * 0.9f), 8, 32);
            for (int i = 0; i < count; i++)
            {
                var go = new GameObject("Citizen_" + i);
                go.transform.SetParent(view.Root.transform, false);
                var start = view.Waypoints[_rng.Range(0, view.Waypoints.Count)];
                go.transform.localPosition = start.localPosition;
                var agent = go.AddComponent<CitizenAgent>();
                agent.Initialise(view.DistrictId + ":c" + i, "Citizen " + (i + 1), view.Waypoints,
                                 _rng.Range(1, int.MaxValue), this);
                _citizens.Add(agent);
            }
            view.Population = _citizens.Count;
        }

        private void SpawnNewsProblems(GeoNode district, SettlementView view)
        {
            if (_news == null || !_news.IsReady) return;
            var events = _news.ForDistrict(district.id);
            if (events.Count == 0)
            {
                events = _news.ForState(district.parentId);
            }

            int spawned = 0;
            for (int i = 0; i < events.Count && spawned < 8; i++)
            {
                var ev = events[i];
                Vector3 anchor = view.Anchors[_rng.Range(0, view.Anchors.Count)];
                SpawnProblem(ev.eventId, ev.problemType, district.id, ev.source != null ? ev.source.title : ev.problemType,
                             ev.severity, ev.historical, anchor);
                spawned++;
            }
            Debug.Log(string.Format("[NavBharat] {0} news problems seeded in {1}", spawned, district.name));
        }

        public void CommitHabit(CitizenAgent agent, DeterministicRandom rng)
        {
            var habit = HabitSystem.Pick(rng);
            var pressure = HabitSystem.PressureFor(District != null ? District.seed : 0);
            float multiplier = pressure.ContainsKey(habit.Id) ? pressure[habit.Id] : 1f;
            if (!rng.Chance(Mathf.Clamp01(multiplier * 0.5f))) return;

            Vector3 anchor = agent.Position;
            var problem = SpawnProblem("habit_" + agent.CitizenId + "_" + Time.frameCount, habit.Id,
                                       District != null ? District.id : "", habit.Label,
                                       habit.BaseSeverity, false, anchor);

            _telemetry.Write("habit.commit",
                "\"habitType\":\"" + habit.Id + "\",\"citizenId\":\"" + agent.CitizenId +
                "\",\"districtId\":\"" + (District != null ? District.id : "") + "\"");

            if (problem != null) StartFix(problem);
        }

        private ProblemInstance SpawnProblem(string id, string type, string districtId, string title,
                                             float severity, bool historical, Vector3 position)
        {
            if (Settlement == null) return null;
            if (_problems.Count >= 24) return null;

            var go = new GameObject("Problem_" + id);
            go.transform.SetParent(Settlement.Root.transform, false);
            go.transform.localPosition = new Vector3(position.x, 0.6f, position.z);

            var problem = go.AddComponent<ProblemInstance>();
            var chain = _catalogue != null ? _catalogue.ForTrigger(type) : null;
            float before = chain != null ? chain.resolution.before : severity * 100f;
            string metric = chain != null ? chain.resolution.metric : "severity_index";

            problem.Initialise(id, type, districtId, title, severity, historical, metric, before);
            problem.AttachVisual(_problemMaterial, ColorFor(type, severity));
            _problems.Add(problem);

            _telemetry.Write("problem.spawn",
                "\"problemId\":\"" + id + "\",\"problemType\":\"" + type +
                "\",\"districtId\":\"" + districtId + "\",\"severity\":" + severity.ToString("0.###", CultureInfo.InvariantCulture));

            if (ProblemsChanged != null) ProblemsChanged();
            return problem;
        }

        private static Color ColorFor(string problemType, float severity)
        {
            switch (problemType)
            {
                case "FLOODING":
                case "WATER_CRISIS":
                case "WATER_POLLUTION": return new Color(0.22f, 0.48f, 0.82f);
                case "AIR_POLLUTION": return new Color(0.55f, 0.55f, 0.60f);
                case "TRAFFIC": return new Color(0.95f, 0.65f, 0.15f);
                case "POTHOLES": return new Color(0.40f, 0.36f, 0.30f);
                case "WASTE_MANAGEMENT":
                case "WASTE_NOT_SEGREGATED": return new Color(0.55f, 0.45f, 0.20f);
                case "POWER_OUTAGE": return new Color(0.95f, 0.85f, 0.25f);
                case "PUBLIC_HEALTH": return new Color(0.72f, 0.25f, 0.35f);
                case "HEAT_STRESS": return new Color(0.90f, 0.40f, 0.20f);
                default: return new Color(0.85f, 0.32f, 0.24f);
            }
        }

        public void StartFix(ProblemInstance problem)
        {
            if (problem == null || problem.Resolved) return;
            if (_running.Count >= maxConcurrentFixes) return;
            var chain = _catalogue != null ? _catalogue.ForTrigger(problem.ProblemType) : null;
            if (chain == null)
            {
                Debug.LogWarning("[NavBharat] no fix chain for " + problem.ProblemType);
                return;
            }
            if (_running.Contains(problem.ProblemId)) return;
            _running.Add(problem.ProblemId);
            StartCoroutine(RunChain(chain, problem));
        }

        private IEnumerator RunChain(FixChain chain, ProblemInstance problem)
        {
            yield return _runner.Run(chain, problem);
            _running.Remove(problem.ProblemId);
        }

        private IEnumerator WorldTick()
        {
            float habitTimer = 0f;
            float problemTimer = 0f;
            while (true)
            {
                yield return new WaitForSeconds(1f);
                if (Settlement == null || _rng == null) continue;

                habitTimer += 1f;
                problemTimer += 1f;

                if (habitTimer >= habitTickSeconds)
                {
                    habitTimer = 0f;
                    NudgeCitizenTowardHabit();
                }

                if (problemTimer >= randomProblemSeconds)
                {
                    problemTimer = 0f;
                    SpawnAmbientProblem();
                }
            }
        }

        private void NudgeCitizenTowardHabit()
        {
            if (_citizens.Count == 0) return;
            var agent = _citizens[_rng.Range(0, _citizens.Count)];
            if (_rng.Chance(0.45f)) CommitHabit(agent, _rng);
        }

        private void SpawnAmbientProblem()
        {
            if (_problems.Count >= 18) return;
            string[] types =
            {
                "POTHOLES", "TRAFFIC", "WASTE_MANAGEMENT", "FLOODING", "AIR_POLLUTION",
                "WATER_CRISIS", "POWER_OUTAGE", "HEAT_STRESS",
            };
            string type = types[_rng.Range(0, types.Length)];
            Vector3 anchor = Settlement.Anchors[_rng.Range(0, Settlement.Anchors.Count)];
            var problem = SpawnProblem("amb_" + type + "_" + Time.frameCount, type,
                                       Settlement.DistrictId, "Simulated " + type.ToLowerInvariant(),
                                       _rng.Range(0.35f, 0.9f), false, anchor);
            if (problem != null) StartFix(problem);
        }

        public void ClearWorld()
        {
            StopAllCoroutines();
            for (int i = 0; i < _problems.Count; i++)
            {
                if (_problems[i] != null) Destroy(_problems[i].gameObject);
            }
            _problems.Clear();
            _citizens.Clear();
            _running.Clear();
            Settlement = null;
            District = null;
            StartCoroutine(WorldTick());
        }
    }
}
