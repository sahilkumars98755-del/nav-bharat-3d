using System.Collections.Generic;
using NavBharat.Core;
using NavBharat.Geo;
using UnityEngine;

namespace NavBharat.Simulation
{
    /// <summary>
    /// A citizen walking the street graph. It has no behaviour tree and no navmesh: it picks a
    /// waypoint, walks to it, and now and then commits one of the civic habits in HabitSystem. That
    /// is enough to make a street feel alive and to give the Civic OS something to fix.
    /// </summary>
    public sealed class CitizenAgent : MonoBehaviour
    {
        public string CitizenId;
        public string DisplayName;
        public float HabitProbability = 0.012f;

        private List<Transform> _waypoints;
        private Transform _target;
        private float _speed = 4.5f;
        private DeterministicRandom _rng;
        private CivicSimulation _civic;
        private float _pauseUntil;
        private Renderer _renderer;
        private float _height = 1.75f;

        public void Initialise(string citizenId, string displayName, List<Transform> waypoints,
                               int seed, CivicSimulation civic)
        {
            CitizenId = citizenId;
            DisplayName = displayName;
            _waypoints = waypoints;
            _civic = civic;
            _rng = new DeterministicRandom(seed, "citizen");
            _speed = _rng.Range(3.2f, 5.8f);
            HabitProbability = 0.008f + _rng.Value * 0.012f;

            var filter = gameObject.AddComponent<MeshFilter>();
            filter.sharedMesh = PrimitiveMesh.Box(0.55f, _height, 0.55f);
            _renderer = gameObject.AddComponent<MeshRenderer>();
            var shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");
            var material = new Material(shader) { color = RandomClothing(_rng) };
            _renderer.sharedMaterial = material;

            PickTarget();
        }

        private static Color RandomClothing(DeterministicRandom rng)
        {
            float hue = rng.Value;
            return Color.HSVToRGB(hue, 0.35f + rng.Value * 0.3f, 0.45f + rng.Value * 0.35f);
        }

        private void PickTarget()
        {
            if (_waypoints == null || _waypoints.Count == 0) return;
            _target = _waypoints[_rng.Range(0, _waypoints.Count)];
        }

        private void Update()
        {
            if (_target == null) { PickTarget(); return; }
            if (Time.time < _pauseUntil) return;

            Vector3 to = _target.position - transform.position;
            to.y = 0f;
            if (to.sqrMagnitude < 1.5f)
            {
                _pauseUntil = Time.time + _rng.Range(0.5f, 4f);
                MaybeCommitHabit();
                PickTarget();
                return;
            }

            Vector3 direction = to.normalized;
            transform.position += direction * (_speed * Time.deltaTime);
            transform.position = new Vector3(transform.position.x, 0.9f, transform.position.z);
            if (direction.sqrMagnitude > 0.001f)
            {
                transform.rotation = Quaternion.Slerp(transform.rotation,
                    Quaternion.LookRotation(direction), Time.deltaTime * 6f);
            }
        }

        private void MaybeCommitHabit()
        {
            if (_civic == null) return;
            if (!_rng.Chance(HabitProbability)) return;
            _civic.CommitHabit(this, _rng);
        }

        public Vector3 Position { get { return transform.position; } }
    }
}
