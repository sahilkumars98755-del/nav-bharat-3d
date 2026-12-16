using System.Collections.Generic;
using NavBharat.CivicOS;
using NavBharat.Geo;
using NavBharat.Simulation;
using UnityEngine;

namespace NavBharat.UI
{
    /// <summary>
    /// IMGUI HUD: breadcrumb, live problem list, and the before/after fix panel.
    ///
    /// Deliberately IMGUI rather than uGUI/UI Toolkit: the project ships with no scene content, so a
    /// canvas would have to be built and wired by hand before anything appeared on screen. This draws
    /// itself from the first frame, which matters more for a scaffold than pixel-perfect layout.
    /// </summary>
    public sealed class DrilldownHUD : MonoBehaviour
    {
        private DrilldownController _drill;
        private CivicSimulation _civic;
        private GeoHierarchyService _hierarchy;
        private ProblemInstance _selected;
        private Vector2 _scroll;
        private GUIStyle _label, _small, _title, _box;

        public void Initialise(DrilldownController drill, CivicSimulation civic,
                               GeoHierarchyService hierarchy)
        {
            _drill = drill;
            _civic = civic;
            _hierarchy = hierarchy;
            _drill.LevelChanged += (level, node) => _selected = null;
        }

        private void EnsureStyles()
        {
            if (_label != null) return;
            _label = new GUIStyle(GUI.skin.label) { fontSize = 15, wordWrap = true };
            _label.normal.textColor = new Color(0.93f, 0.94f, 0.96f);
            _small = new GUIStyle(_label) { fontSize = 12 };
            _small.normal.textColor = new Color(0.72f, 0.76f, 0.82f);
            _title = new GUIStyle(_label) { fontSize = 19, fontStyle = FontStyle.Bold };
            _box = new GUIStyle(GUI.skin.box);
        }

        private void OnGUI()
        {
            if (_drill == null || _hierarchy == null) return;
            EnsureStyles();

            float scale = Mathf.Clamp(Screen.width / 1280f, 0.75f, 2.2f);
            GUI.matrix = Matrix4x4.TRS(Vector3.zero, Quaternion.identity, new Vector3(scale, scale, 1f));
            float width = Screen.width / scale;
            float height = Screen.height / scale;

            DrawTopBar(width);
            DrawProblemPanel(width, height);
            DrawLedgerFooter(width, height);
        }

        private void DrawTopBar(float width)
        {
            GUI.Box(new Rect(8f, 8f, width - 16f, 52f), GUIContent.none, _box);
            string breadcrumb = _hierarchy.Breadcrumb(_drill.Current);
            GUI.Label(new Rect(20f, 14f, width - 220f, 24f), breadcrumb, _title);

            string subtitle;
            switch (_drill.Level)
            {
                case DrillLevel.Country:
                    subtitle = "Tap a state to descend"; break;
                case DrillLevel.State:
                    subtitle = "Tap a district plate to descend"; break;
                case DrillLevel.District:
                    subtitle = "Tap again to drop into the street"; break;
                default:
                    subtitle = _civic != null && _civic.Settlement != null
                        ? string.Format("{0} citizens, {1} live problems",
                                        _civic.Settlement.Population, _civic.Problems.Count)
                        : "settlement";
                    break;
            }
            GUI.Label(new Rect(20f, 36f, width - 220f, 20f), subtitle, _small);

            if (GUI.Button(new Rect(width - 190f, 16f, 84f, 34f), "Back"))
            {
                _drill.Ascend();
            }
            if (_hierarchy.IsSynthetic)
            {
                GUI.Label(new Rect(width - 300f, 16f, 104f, 34f), "SYNTHETIC GEO", _small);
            }
        }

        private void DrawProblemPanel(float width, float height)
        {
            if (_drill.Level != DrillLevel.Settlement || _civic == null) return;

            float panelWidth = 380f;
            var rect = new Rect(width - panelWidth - 10f, 70f, panelWidth, height - 150f);
            GUI.Box(rect, GUIContent.none, _box);

            GUI.Label(new Rect(rect.x + 12f, rect.y + 8f, rect.width - 24f, 24f), "Live problems", _title);

            var listRect = new Rect(rect.x + 8f, rect.y + 38f, rect.width - 16f, rect.height * 0.45f);
            var viewRect = new Rect(0f, 0f, listRect.width - 20f, Mathf.Max(listRect.height,
                                   _civic.Problems.Count * 34f));
            _scroll = GUI.BeginScrollView(listRect, _scroll, viewRect);

            for (int i = 0; i < _civic.Problems.Count; i++)
            {
                var problem = _civic.Problems[i];
                if (problem == null) continue;
                string label = (problem.Resolved ? "[fixed] " : "") + problem.ProblemType;
                if (GUI.Button(new Rect(0f, i * 34f, viewRect.width, 30f), label))
                {
                    _selected = problem;
                }
            }
            GUI.EndScrollView();

            if (_selected != null)
            {
                float y = listRect.yMax + 10f;
                GUI.Label(new Rect(rect.x + 12f, y, rect.width - 24f, 22f), _selected.Title, _label);
                y += 24f;
                GUI.Label(new Rect(rect.x + 12f, y, rect.width - 24f, 22f),
                          "severity " + _selected.Severity.ToString("0.00"), _small);
                y += 26f;

                GUI.Label(new Rect(rect.x + 12f, y, rect.width - 24f, 22f),
                          _selected.BeforeAfterLine(), _label);
                y += 26f;

                var logRect = new Rect(rect.x + 12f, y, rect.width - 24f, rect.yMax - y - 52f);
                GUI.Box(logRect, GUIContent.none, _box);
                string log = string.Join("\n", new List<string>(_selected.FixLog).ToArray());
                GUI.Label(new Rect(logRect.x + 8f, logRect.y + 6f, logRect.width - 16f,
                                   logRect.height - 12f), log, _small);

                if (GUI.Button(new Rect(rect.x + 12f, rect.yMax - 44f, rect.width - 24f, 34f),
                               _selected.Resolved ? "Replay fix chain" : "Run fix chain"))
                {
                    _civic.StartFix(_selected);
                }
            }
        }

        private void DrawLedgerFooter(float width, float height)
        {
            var ledger = FixLedger.Instance;
            if (ledger == null) return;
            string text = string.Format("Civic ledger: {0} fixes, {1} verified",
                                        ledger.Count, ledger.VerifiedCount);
            GUI.Box(new Rect(8f, height - 44f, 380f, 34f), GUIContent.none, _box);
            GUI.Label(new Rect(18f, height - 38f, 360f, 24f), text, _label);
        }
    }
}
