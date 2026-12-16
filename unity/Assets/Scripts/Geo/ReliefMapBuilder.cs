using System.Collections.Generic;
using NavBharat.Core;
using UnityEngine;

namespace NavBharat.Geo
{
    /// <summary>
    /// Turns the baked relief meshes into collidable, tappable objects.
    /// Level of detail is chosen by camera height: country view gets the overview mesh, a state view
    /// gets that state's LOD0, and district plates sit just above the relief for picking.
    /// </summary>
    public sealed class ReliefMapBuilder : MonoBehaviour
    {
        private const string RegistryResource = "NavBharatMeshRegistry";

        private MeshRegistry _registry;
        private Material _material;
        private readonly Dictionary<string, GameObject> _spawned = new Dictionary<string, GameObject>();
        private Transform _root;

        public bool HasRealMeshes { get { return _registry != null && _registry.entries.Length > 0; } }

        public void Initialise()
        {
            _root = new GameObject("ReliefRoot").transform;
            _root.SetParent(transform, false);
            _registry = Resources.Load<MeshRegistry>(RegistryResource);
            _material = CreateMaterial();

            if (_registry == null)
            {
                Debug.LogWarning("[NavBharat] no mesh registry: using a placeholder plate. " +
                                 "Open the project once so the importer can build the registry.");
            }
        }

        private static Material CreateMaterial()
        {
            Shader shader = Shader.Find("NavBharat/ReliefMapURP");
            if (shader == null) shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");
            if (shader == null) shader = Shader.Find("Sprites/Default");
            var mat = new Material(shader);
            mat.name = "ReliefRuntime";
            mat.color = new Color(0.78f, 0.76f, 0.68f);
            return mat;
        }

        public GameObject ShowCountry()
        {
            Clear();
            var entry = _registry != null ? _registry.Find("in", 3) : null;
            if (entry == null) return SpawnPlaceholder("in", new Vector3(0f, 0f, 0f), 2400000f);
            return Spawn(entry, "country");
        }

        public GameObject ShowState(GeoNode state)
        {
            Clear();
            if (state == null) return ShowCountry();
            var entry = _registry != null ? _registry.Find(state.id, 0) : null;
            if (entry == null)
            {
                Vector2 local = state.Coordinate.ToLocalMetres();
                return SpawnPlaceholder(state.id, new Vector3(local.x, 0f, local.y), 600000f);
            }
            return Spawn(entry, "state");
        }

        public GameObject ShowDistrictPlates(GeoNode state)
        {
            if (state == null || _registry == null) return null;
            var entry = _registry.FindLevel(state.id, "district-plates");
            if (entry == null) return null;
            return Spawn(entry, "districts", 1.0f);
        }

        private GameObject Spawn(MeshRegistry.Entry entry, string suffix, float scale = 1f)
        {
            string key = entry.nodeId + ":" + suffix;
            GameObject existing;
            if (_spawned.TryGetValue(key, out existing) && existing != null) return existing;

            var go = new GameObject("Mesh_" + key);
            go.transform.SetParent(_root, false);
            go.transform.localScale = Vector3.one * scale;
            var filter = go.AddComponent<MeshFilter>();
            filter.sharedMesh = entry.mesh;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = _material;
            var collider = go.AddComponent<MeshCollider>();
            collider.sharedMesh = entry.mesh;

            var view = go.AddComponent<GeoNodeView>();
            view.NodeId = entry.nodeId;
            _spawned[key] = go;
            return go;
        }

        private GameObject SpawnPlaceholder(string nodeId, Vector3 centre, float size)
        {
            var go = new GameObject("Placeholder_" + nodeId);
            go.transform.SetParent(_root, false);
            go.transform.position = centre;
            var mesh = PrimitiveMesh.Plane(size, size, 2, 2);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = _material;
            var collider = go.AddComponent<MeshCollider>();
            collider.sharedMesh = mesh;
            var view = go.AddComponent<GeoNodeView>();
            view.NodeId = nodeId;
            return go;
        }

        public void Clear()
        {
            foreach (var pair in _spawned)
            {
                if (pair.Value != null) Destroy(pair.Value);
            }
            _spawned.Clear();
        }
    }

    /// <summary>Marks a renderable as representing a hierarchy node, for raycast -> drill-down.</summary>
    public sealed class GeoNodeView : MonoBehaviour
    {
        public string NodeId;
    }
}
