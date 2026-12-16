using System.Collections.Generic;
using NavBharat.Core;
using NavBharat.Geo;
using UnityEngine;

namespace NavBharat.Simulation
{
    /// <summary>Everything the simulation needs to know about one generated street tile.</summary>
    public sealed class SettlementView
    {
        public GameObject Root;
        public Vector3 FocusPoint;
        public List<Transform> Waypoints = new List<Transform>();
        public List<Vector3> Anchors = new List<Vector3>();
        public string DistrictId;
        public string DistrictName;
        public string SubDistrictId;
        public string SubDistrictName;
        public int Seed;
        public int Population;
    }

    /// <summary>
    /// Builds a ~1.2 km street tile for a district, entirely from its seed. No stored layout, no
    /// downloaded tile: the same district always produces the same streets, buildings and anchors,
    /// which is what lets a 7,900-district country live in a few megabytes.
    /// </summary>
    public sealed class SettlementGenerator : MonoBehaviour
    {
        public const float TileSize = 1200f;
        private const float BlockSize = 180f;
        private const float RoadWidth = 14f;

        private CivicSimulation _civic;
        private SettlementView _current;
        private Material _groundMaterial;
        private Material _roadMaterial;
        private Material _buildingMaterial;
        private Material _metal;
        private Material _panel;
        private Material _glass;
        private Material _canopy;
        private Material _trunk;
        private Material _wetBin;
        private Material _dryBin;
        private Material _paint;

        public SettlementView Current { get { return _current; } }

        public void Initialise(CivicSimulation civic)
        {
            _civic = civic;
            _groundMaterial = MakeMaterial(new Color(0.42f, 0.40f, 0.34f), "Ground");
            _roadMaterial = MakeMaterial(new Color(0.16f, 0.16f, 0.17f), "Road");
            _buildingMaterial = MakeMaterial(new Color(0.68f, 0.64f, 0.58f), "Building");
            _metal = MakeMaterial(new Color(0.55f, 0.57f, 0.60f), "Metal");
            _panel = MakeMaterial(new Color(0.10f, 0.16f, 0.30f), "SolarPanel");
            _glass = MakeMaterial(new Color(0.40f, 0.55f, 0.62f), "Glass");
            _canopy = MakeMaterial(new Color(0.20f, 0.42f, 0.20f), "Canopy");
            _trunk = MakeMaterial(new Color(0.28f, 0.21f, 0.15f), "Trunk");
            _wetBin = MakeMaterial(new Color(0.30f, 0.55f, 0.30f), "WetBin");
            _dryBin = MakeMaterial(new Color(0.30f, 0.40f, 0.62f), "DryBin");
            _paint = MakeMaterial(new Color(0.90f, 0.88f, 0.80f), "RoadPaint");
        }

        private static Material MakeMaterial(Color colour, string name)
        {
            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");
            if (shader == null) shader = Shader.Find("Sprites/Default");
            var material = new Material(shader) { name = name, color = colour };
            return material;
        }

        public SettlementView Generate(GeoNode district)
        {
            Clear();
            if (district == null) return null;

            // The street belongs to the smallest real administrative unit available. A district with
            // sub-districts gets one chosen deterministically from the district seed; a district
            // without them (486 sub-districts could not be matched upstream) falls back to itself.
            GeoNode unit = district;
            if (district.HasChildren)
            {
                var pick = new DeterministicRandom(district.seed, "subdistrict-pick");
                unit = district.children[pick.Range(0, district.children.Length)];
            }

            var rng = new DeterministicRandom(unit.seed, "street");
            var root = new GameObject("Settlement_" + unit.id);
            root.transform.SetParent(transform, false);

            var view = new SettlementView
            {
                Root = root,
                DistrictId = district.id,
                DistrictName = district.name,
                SubDistrictId = unit.id,
                SubDistrictName = unit.name,
                Seed = unit.seed,
                FocusPoint = Vector3.zero,
            };

            BuildGround(root.transform);
            BuildStreetGrid(root.transform, rng, view);
            BuildBlocks(root.transform, rng);
            BuildAnchors(root.transform, rng, view);
            BuildStreetFurniture(root.transform, rng, view);

            _current = view;
            Debug.Log(string.Format("[NavBharat] settlement {0} / {1}: {2} waypoints, {3} anchors",
                                    district.name, unit.name, view.Waypoints.Count,
                                    view.Anchors.Count));
            return view;
        }

        private void BuildGround(Transform parent)
        {
            var ground = new GameObject("Ground");
            ground.transform.SetParent(parent, false);
            ground.AddComponent<MeshFilter>().sharedMesh = PrimitiveMesh.Plane(TileSize, TileSize, 4, 4);
            ground.AddComponent<MeshRenderer>().sharedMaterial = _groundMaterial;
            var collider = ground.AddComponent<MeshCollider>();
            collider.sharedMesh = ground.GetComponent<MeshFilter>().sharedMesh;
        }

        private void BuildStreetGrid(Transform parent, DeterministicRandom rng, SettlementView view)
        {
            int lines = Mathf.FloorToInt(TileSize / BlockSize);
            var roadMesh = PrimitiveMesh.Box(TileSize, 0.4f, RoadWidth);
            var crossMesh = PrimitiveMesh.Box(RoadWidth, 0.4f, TileSize);

            for (int i = 0; i <= lines; i++)
            {
                float offset = -TileSize * 0.5f + i * BlockSize + BlockSize * 0.5f;
                bool jitter = rng.Chance(0.25f);
                float wobble = jitter ? rng.Range(-6f, 6f) : 0f;

                var eastWest = new GameObject("Road_EW_" + i);
                eastWest.transform.SetParent(parent, false);
                eastWest.transform.localPosition = new Vector3(0f, 0.2f, offset + wobble);
                eastWest.AddComponent<MeshFilter>().sharedMesh = roadMesh;
                eastWest.AddComponent<MeshRenderer>().sharedMaterial = _roadMaterial;

                var northSouth = new GameObject("Road_NS_" + i);
                northSouth.transform.SetParent(parent, false);
                northSouth.transform.localPosition = new Vector3(offset - wobble, 0.2f, 0f);
                northSouth.AddComponent<MeshFilter>().sharedMesh = crossMesh;
                northSouth.AddComponent<MeshRenderer>().sharedMaterial = _roadMaterial;
            }

            for (int i = 0; i <= lines; i++)
            {
                for (int j = 0; j <= lines; j++)
                {
                    float x = -TileSize * 0.5f + i * BlockSize + BlockSize * 0.5f;
                    float z = -TileSize * 0.5f + j * BlockSize + BlockSize * 0.5f;
                    var waypoint = new GameObject("WP_" + i + "_" + j).transform;
                    waypoint.SetParent(parent, false);
                    waypoint.localPosition = new Vector3(x, 0.4f, z);
                    view.Waypoints.Add(waypoint);
                }
            }
        }

        private void BuildBlocks(Transform parent, DeterministicRandom rng)
        {
            int lines = Mathf.FloorToInt(TileSize / BlockSize);
            var block = new GameObject("Blocks").transform;
            block.SetParent(parent, false);

            for (int i = 0; i < lines; i++)
            {
                for (int j = 0; j < lines; j++)
                {
                    if (rng.Chance(0.12f)) continue;               // vacant plot / park
                    float cx = -TileSize * 0.5f + i * BlockSize + BlockSize * 0.5f;
                    float cz = -TileSize * 0.5f + j * BlockSize + BlockSize * 0.5f;
                    int count = rng.Range(1, 4);

                    for (int k = 0; k < count; k++)
                    {
                        float w = rng.Range(14f, 34f);
                        float d = rng.Range(14f, 34f);
                        float h = rng.Range(6f, 46f);
                        var go = new GameObject("Building");
                        go.transform.SetParent(block, false);
                        go.transform.localPosition = new Vector3(
                            cx + rng.Range(-BlockSize * 0.32f, BlockSize * 0.32f), 0f,
                            cz + rng.Range(-BlockSize * 0.32f, BlockSize * 0.32f));
                        go.transform.localRotation = Quaternion.Euler(0f, rng.Range(0f, 360f), 0f);
                        go.AddComponent<MeshFilter>().sharedMesh = PrimitiveMesh.Box(w, h, d);
                        go.AddComponent<MeshRenderer>().sharedMaterial = _buildingMaterial;
                    }
                }
            }
        }

        /// <summary>
        /// Indian street furniture, seeded so the same street always dresses the same way:
        /// solar poles on the main carriageways, EV autos at the kerb, segregated bins at corners,
        /// rainwater harvesting beside blocks, avenue trees along the inner roads, painted markings.
        /// </summary>
        private void BuildStreetFurniture(Transform parent, DeterministicRandom rng, SettlementView view)
        {
            var props = new GameObject("StreetFurniture").transform;
            props.SetParent(parent, false);

            int poles = rng.Range(4, 8);
            for (int i = 0; i < poles; i++)
            {
                var wp = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                StreetProps.SolarPole(props, wp.localPosition + new Vector3(rng.Range(-6f, 6f), 0f, rng.Range(-6f, 6f)),
                                      rng.Range(7f, 10f), _metal, _panel);
            }

            int autos = rng.Range(3, 7);
            for (int i = 0; i < autos; i++)
            {
                var wp = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                StreetProps.EvAuto(props, wp.localPosition + new Vector3(rng.Range(-9f, 9f), 0f, rng.Range(-9f, 9f)),
                                   rng.Range(0f, 360f), _glass, _glass);
            }

            int bins = rng.Range(2, 5);
            for (int i = 0; i < bins; i++)
            {
                var wp = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                StreetProps.SmartBin(props, wp.localPosition + new Vector3(rng.Range(-4f, 4f), 0f, rng.Range(-4f, 4f)),
                                     _wetBin, _dryBin);
            }

            int tanks = rng.Range(2, 4);
            for (int i = 0; i < tanks; i++)
            {
                var wp = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                StreetProps.RainwaterHarvest(props, wp.localPosition + new Vector3(rng.Range(-14f, 14f), 0f, rng.Range(-14f, 14f)),
                                             _metal, _paint);
            }

            int trees = rng.Range(10, 18);
            for (int i = 0; i < trees; i++)
            {
                var wp = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                StreetProps.Tree(props, wp.localPosition + new Vector3(rng.Range(-20f, 20f), 0f, rng.Range(-20f, 20f)),
                                 rng.Range(0.8f, 1.4f), rng, _trunk, _canopy);
            }

            for (int i = 0; i < 6; i++)
            {
                var wp = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                StreetProps.RoadMarking(props, wp.localPosition, rng.Range(18f, 34f), 0.5f, _paint,
                                        rng.Chance(0.5f) ? 0f : 90f);
            }

            StreetProps.BusShelter(props, view.Waypoints[rng.Range(0, view.Waypoints.Count)].localPosition,
                                   _metal, _glass);
            StreetProps.WaterTank(props, view.Waypoints[rng.Range(0, view.Waypoints.Count)].localPosition,
                                  rng.Range(2.5f, 4.5f), _metal);

            Debug.Log(string.Format("[NavBharat] street furniture: {0} poles, {1} autos, {2} bins, "
                                    + "{3} RWH units, {4} trees", poles, autos, bins, tanks, trees));
        }

        private void BuildAnchors(Transform parent, DeterministicRandom rng, SettlementView view)
        {
            var anchors = new GameObject("Anchors").transform;
            anchors.SetParent(parent, false);
            int count = 10;
            for (int i = 0; i < count; i++)
            {
                var t = view.Waypoints[rng.Range(0, view.Waypoints.Count)];
                Vector3 position = t.localPosition + new Vector3(rng.Range(-40f, 40f), 0.5f,
                                                                rng.Range(-40f, 40f));
                var marker = new GameObject("Anchor_" + i);
                marker.transform.SetParent(anchors, false);
                marker.transform.localPosition = position;
                view.Anchors.Add(position);
            }
        }

        public void Clear()
        {
            if (_current != null && _current.Root != null) Destroy(_current.Root);
            _current = null;
        }
    }
}
