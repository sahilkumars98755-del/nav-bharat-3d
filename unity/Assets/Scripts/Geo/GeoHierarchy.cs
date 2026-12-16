using System;
using System.Collections;
using System.Collections.Generic;
using NavBharat.Core;
using UnityEngine;

namespace NavBharat.Geo
{
    [Serializable]
    public class BBox
    {
        public double minLat, minLon, maxLat, maxLon;

        public bool Contains(double lat, double lon)
        {
            return lat >= minLat && lat <= maxLat && lon >= minLon && lon <= maxLon;
        }

        public GeoCoordinate Centre
        {
            get { return new GeoCoordinate((minLat + maxLat) * 0.5, (minLon + maxLon) * 0.5); }
        }
    }

    [Serializable]
    public class GeoNode
    {
        public string id;
        public string name;
        public string level;        // country | state | district | subdistrict
        public string parentId;
        public double lat, lon;
        public BBox bbox;
        public double areaKm2;
        public int seed;
        public string code;          // LGD / census code where the source provides one
        public int partCount;        // polygons merged into this unit
        public int childCount;
        public GeoNode[] children;

        public GeoCoordinate Coordinate { get { return new GeoCoordinate(lat, lon); } }
        public bool HasChildren { get { return children != null && children.Length > 0; } }
    }

    [Serializable]
    public class HierarchyFile
    {
        public int schemaVersion;
        public string generatedAt;
        public bool synthetic;
        public string[] sources;
        public int nodeCount;
        public int maxDepth;
        public GeoNode root;
    }

    /// <summary>
    /// Loads hierarchy.json and answers the two questions the drill-down needs: "what is under this
    /// node" and "which node is at this lat/lon". 7,900 districts is a few megabytes of JSON, so the
    /// whole tree is held in memory and flattened into a dictionary once.
    /// </summary>
    public sealed class GeoHierarchyService : MonoBehaviour
    {
        public GeoNode Root { get; private set; }
        public bool IsReady { get; private set; }
        public bool IsSynthetic { get; private set; }

        private readonly Dictionary<string, GeoNode> _index = new Dictionary<string, GeoNode>();
        private readonly List<GeoNode> _districts = new List<GeoNode>();
        private readonly List<GeoNode> _states = new List<GeoNode>();

        public event Action Ready;

        public IReadOnlyList<GeoNode> States { get { return _states; } }

        public void Initialise()
        {
            StartCoroutine(LoadRoutine());
        }

        private IEnumerator LoadRoutine()
        {
            string json = null;
            yield return StreamingAssetsReader.ReadAsync("hierarchy.json", text => json = text);
            if (string.IsNullOrEmpty(json))
            {
                Debug.LogError("[NavBharat] hierarchy.json not found. Run: ./build.sh dev");
                yield break;
            }

            var file = JsonUtility.FromJson<HierarchyFile>(json);
            if (file == null || file.root == null)
            {
                Debug.LogError("[NavBharat] hierarchy.json is malformed");
                yield break;
            }

            Root = file.root;
            IsSynthetic = file.synthetic;
            _index.Clear();
            _districts.Clear();
            _states.Clear();
            Flatten(Root);

            IsReady = true;
            if (IsSynthetic)
            {
                Debug.LogWarning("[NavBharat] this build uses SYNTHETIC fixture geography. " +
                                 "Run ./build.sh full for real boundaries.");
            }
            Debug.Log(string.Format("[NavBharat] hierarchy: {0} nodes, {1} states, {2} districts",
                                    _index.Count, _states.Count, _districts.Count));
            if (Ready != null) Ready();
        }

        private void Flatten(GeoNode node)
        {
            if (node == null || string.IsNullOrEmpty(node.id)) return;
            _index[node.id] = node;
            if (node.level == "state") _states.Add(node);
            else if (node.level == "district") _districts.Add(node);
            if (node.children == null) return;
            for (int i = 0; i < node.children.Length; i++) Flatten(node.children[i]);
        }

        public GeoNode Find(string id)
        {
            if (string.IsNullOrEmpty(id)) return null;
            GeoNode node;
            return _index.TryGetValue(id, out node) ? node : null;
        }

        public GeoNode ParentOf(GeoNode node)
        {
            return node == null ? null : Find(node.parentId);
        }

        /// <summary>Most specific node whose bbox contains the coordinate.</summary>
        public GeoNode Locate(double lat, double lon)
        {
            GeoNode best = Root;
            for (int i = 0; i < _districts.Count; i++)
            {
                var d = _districts[i];
                if (d.bbox != null && d.bbox.Contains(lat, lon))
                {
                    best = d;
                    break;
                }
            }
            if (best == Root)
            {
                for (int i = 0; i < _states.Count; i++)
                {
                    var s = _states[i];
                    if (s.bbox != null && s.bbox.Contains(lat, lon)) return s;
                }
            }
            return best;
        }

        /// <summary>Deterministic district choice inside a state, used when a news event names only
        /// the state. Same article always lands in the same district.</summary>
        public GeoNode PickDistrict(GeoNode state, int seed)
        {
            if (state == null || !state.HasChildren) return state;
            var rng = new DeterministicRandom(state.seed ^ seed, "district-pick");
            return state.children[rng.Range(0, state.children.Length)];
        }

        public string Breadcrumb(GeoNode node)
        {
            if (node == null) return "India";
            var parts = new List<string>();
            var cursor = node;
            int guard = 0;
            while (cursor != null && guard++ < 8)
            {
                parts.Insert(0, cursor.name);
                cursor = ParentOf(cursor);
            }
            return string.Join(" / ", parts.ToArray());
        }
    }
}
