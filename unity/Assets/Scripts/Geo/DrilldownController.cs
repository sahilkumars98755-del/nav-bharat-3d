using System.Collections;
using NavBharat.Core;
using NavBharat.Simulation;
using UnityEngine;

namespace NavBharat.Geo
{
    public enum DrillLevel { Country, State, District, Settlement }

    /// <summary>
    /// The four-level descent: India -> State -> District -> living street.
    /// Picking is a physics raycast against whatever the ReliefMapBuilder currently spawned, so the
    /// same code path serves the baked meshes and the placeholder plate.
    /// </summary>
    public sealed class DrilldownController : MonoBehaviour
    {
        public DrillLevel Level { get; private set; }
        public GeoNode Current { get; private set; }
        public event System.Action<DrillLevel, GeoNode> LevelChanged;

        private Camera _camera;
        private GeoHierarchyService _hierarchy;
        private ReliefMapBuilder _map;
        private SettlementGenerator _settlement;
        private CivicSimulation _civic;

        private Vector3 _camHome;
        private Quaternion _camHomeRot;
        private bool _transitioning;

        public void Initialise(Camera camera, GeoHierarchyService hierarchy, ReliefMapBuilder map,
                               SettlementGenerator settlement, CivicSimulation civic)
        {
            _camera = camera;
            _hierarchy = hierarchy;
            _map = map;
            _settlement = settlement;
            _civic = civic;

            _camHome = new Vector3(0f, 1_900_000f, -1_650_000f);
            _camHomeRot = Quaternion.Euler(58f, 0f, 0f);
            _camera.transform.position = _camHome;
            _camera.transform.rotation = _camHomeRot;
            _camera.farClipPlane = 8_000_000f;
            _camera.nearClipPlane = 10f;

            _hierarchy.Ready += OnHierarchyReady;
        }

        private void OnHierarchyReady()
        {
            _map.ShowCountry();
            SetLevel(DrillLevel.Country, _hierarchy.Root);
        }

        private void Update()
        {
            if (_transitioning) return;

            Vector2 screen;
            if (InputCompat.TapDown(out screen)) HandleTap(screen);
            if (InputCompat.SecondaryDown) Ascend();
        }

        private void HandleTap(Vector2 screenPosition)
        {
            if (_camera == null) return;
            Ray ray = _camera.ScreenPointToRay(screenPosition);
            RaycastHit hit;
            if (!Physics.Raycast(ray, out hit, 6_000_000f)) return;

            var view = hit.collider.GetComponent<GeoNodeView>();
            if (view == null) return;

            var node = _hierarchy.Find(view.NodeId);
            if (node == null) return;

            switch (Level)
            {
                case DrillLevel.Country:
                    if (node.level == "state") EnterState(node);
                    break;
                case DrillLevel.State:
                    if (node.level == "district") EnterDistrict(node);
                    break;
                case DrillLevel.District:
                    EnterSettlement(node);
                    break;
            }
        }

        public void EnterState(GeoNode state)
        {
            _map.Clear();
            _map.ShowState(state);
            _map.ShowDistrictPlates(state);
            SetLevel(DrillLevel.State, state);
            Vector2 local = state.Coordinate.ToLocalMetres();
            Vector3 target = new Vector3(local.x, 260000f, local.y - 210000f);
            StartCoroutine(FlyTo(target, Quaternion.Euler(52f, 0f, 0f), 1.0f));
        }

        public void EnterDistrict(GeoNode district)
        {
            SetLevel(DrillLevel.District, district);
            Vector2 local = district.Coordinate.ToLocalMetres();
            Vector3 target = new Vector3(local.x, 26000f, local.y - 21000f);
            StartCoroutine(FlyTo(target, Quaternion.Euler(50f, 0f, 0f), 0.9f));
        }

        public void EnterSettlement(GeoNode district)
        {
            if (_settlement == null || district == null) return;
            // Prefer a sub-district as the settlement identity when one exists: the hierarchy is
            // four levels deep and the street should belong to the smallest real unit, not the district.
            var view = _settlement.Generate(district);
            if (view == null) return;

            SetLevel(DrillLevel.Settlement, district);
            Vector3 focus = view.FocusPoint;
            Vector3 target = focus + new Vector3(0f, 320f, -420f);
            StartCoroutine(FlyTo(target, Quaternion.Euler(38f, 0f, 0f), 1.1f, () => _civic.OnSettlementEntered(district, view)));
        }

        public void Ascend()
        {
            switch (Level)
            {
                case DrillLevel.Settlement:
                    _settlement.Clear();
                    if (Current != null) EnterDistrict(Current);
                    break;
                case DrillLevel.District:
                    var state = _hierarchy.ParentOf(Current);
                    if (state != null) EnterState(state);
                    break;
                case DrillLevel.State:
                    _map.Clear();
                    _map.ShowCountry();
                    SetLevel(DrillLevel.Country, _hierarchy.Root);
                    StartCoroutine(FlyTo(_camHome, _camHomeRot, 1.0f));
                    break;
            }
        }

        private void SetLevel(DrillLevel level, GeoNode node)
        {
            Level = level;
            Current = node;
            if (LevelChanged != null) LevelChanged(level, node);
        }

        private IEnumerator FlyTo(Vector3 position, Quaternion rotation, float duration,
                                  System.Action onArrive = null)
        {
            _transitioning = true;
            Vector3 fromPos = _camera.transform.position;
            Quaternion fromRot = _camera.transform.rotation;
            float fromFov = _camera.fieldOfView;
            float targetFov = Mathf.Clamp(60f - 6f * Mathf.Clamp01(Vector3.Distance(fromPos, position) / 2_500_000f), 42f, 62f);

            // Arc height scales with the distance travelled: a long descent lifts over the terrain,
            // a short hop barely rises. Straight-line lerp between zoom levels reads as a cut.
            float distance = Vector3.Distance(fromPos, position);
            float arc = Mathf.Min(distance * 0.16f, 900_000f);

            float elapsed = 0f;
            while (elapsed < duration)
            {
                elapsed += Time.deltaTime;
                float t = Mathf.Clamp01(elapsed / duration);
                float eased = t * t * (3f - 2f * t);          // smoothstep in
                float exit = 1f - (1f - t) * (1f - t);         // ease-out
                Vector3 p = Vector3.Lerp(fromPos, position, eased);
                p.y += Mathf.Sin(t * Mathf.PI) * arc;          // the arc
                _camera.transform.position = p;
                _camera.transform.rotation = Quaternion.Slerp(fromRot, rotation, exit);
                _camera.fieldOfView = Mathf.Lerp(fromFov, targetFov, Mathf.Sin(t * Mathf.PI));
                yield return null;
            }
            _camera.fieldOfView = targetFov;
            _camera.transform.position = position;
            _camera.transform.rotation = rotation;
            _transitioning = false;
            if (onArrive != null) onArrive();
        }
    }
}
