using NavBharat.Core;
using NavBharat.Geo;
using UnityEngine;

namespace NavBharat.Simulation
{
    /// <summary>
    /// Procedural street furniture. Every prop is built from primitives at runtime, so the world has
    /// recognisable Indian street detail - solar poles, EV autos, segregated bins, rainwater
    /// harvesting units, avenue trees, painted markings - without shipping a single art asset.
    ///
    /// Placement is seeded from the settlement, so the same street always looks the same.
    /// </summary>
    public static class StreetProps
    {
        public static GameObject SolarPole(Transform parent, Vector3 at, float height, Material metal, Material panel)
        {
            var root = new GameObject("Prop_SolarPole");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;

            Add(root.transform, PrimitiveMesh.Box(0.22f, height, 0.22f), metal, new Vector3(0f, height * 0.5f, 0f));
            Add(root.transform, PrimitiveMesh.Box(1.9f, 0.08f, 0.9f), panel,
                new Vector3(0.5f, height + 0.1f, 0f));
            Add(root.transform, PrimitiveMesh.Box(0.35f, 0.5f, 0.35f), metal,
                new Vector3(0f, height - 0.6f, 0f));          // luminaire + sensor box
            return root;
        }

        public static GameObject EvAuto(Transform parent, Vector3 at, float yaw, Material body, Material glass)
        {
            var root = new GameObject("Prop_EVAuto");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;
            root.transform.localRotation = Quaternion.Euler(0f, yaw, 0f);

            Add(root.transform, PrimitiveMesh.Box(1.5f, 1.0f, 2.6f), body, new Vector3(0f, 0.6f, 0f));
            Add(root.transform, PrimitiveMesh.Box(1.35f, 0.55f, 1.1f), glass, new Vector3(0f, 1.35f, -0.1f));
            Add(root.transform, PrimitiveMesh.Box(0.9f, 0.25f, 0.9f), body, new Vector3(0f, 1.68f, -0.5f));
            return root;
        }

        public static GameObject SmartBin(Transform parent, Vector3 at, Material wet, Material dry)
        {
            var root = new GameObject("Prop_SmartBin");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;

            Add(root.transform, PrimitiveMesh.Box(0.62f, 1.05f, 0.62f), wet, new Vector3(-0.34f, 0.52f, 0f));
            Add(root.transform, PrimitiveMesh.Box(0.62f, 1.05f, 0.62f), dry, new Vector3(0.34f, 0.52f, 0f));
            Add(root.transform, PrimitiveMesh.Box(1.4f, 0.1f, 0.7f), dry, new Vector3(0f, 1.12f, 0f));
            return root;
        }

        public static GameObject RainwaterHarvest(Transform parent, Vector3 at, Material tank, Material pipe)
        {
            var root = new GameObject("Prop_RainwaterHarvest");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;

            Add(root.transform, PrimitiveMesh.Box(1.6f, 1.9f, 1.6f), tank, new Vector3(0f, 0.95f, 0f));
            Add(root.transform, PrimitiveMesh.Box(0.18f, 1.6f, 0.18f), pipe, new Vector3(0.85f, 0.8f, 0f));
            Add(root.transform, PrimitiveMesh.Box(2.2f, 0.08f, 2.2f), pipe, new Vector3(0f, 1.95f, 0f));
            return root;
        }

        public static GameObject Tree(Transform parent, Vector3 at, float scale, DeterministicRandom rng,
                                      Material trunk, Material canopy)
        {
            var root = new GameObject("Prop_Tree");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;
            root.transform.localScale = Vector3.one * scale;

            Add(root.transform, PrimitiveMesh.Box(0.32f, 2.6f, 0.32f), trunk, new Vector3(0f, 1.3f, 0f));
            float spread = 1.7f + rng.Value * 0.9f;
            Add(root.transform, PrimitiveMesh.Box(spread, spread * 0.8f, spread), canopy,
                new Vector3(0f, 3.4f, 0f));
            Add(root.transform, PrimitiveMesh.Box(spread * 0.7f, spread * 0.6f, spread * 0.7f), canopy,
                new Vector3(0.3f, 4.2f, -0.2f));
            return root;
        }

        public static GameObject RoadMarking(Transform parent, Vector3 at, float length, float width,
                                             Material paint, float yaw)
        {
            var root = new GameObject("Prop_RoadMarking");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = new Vector3(at.x, 0.06f, at.z);
            root.transform.localRotation = Quaternion.Euler(0f, yaw, 0f);
            Add(root.transform, PrimitiveMesh.Box(width, 0.04f, length), paint, Vector3.zero);
            return root;
        }

        public static GameObject BusShelter(Transform parent, Vector3 at, Material metal, Material glass)
        {
            var root = new GameObject("Prop_BusShelter");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;

            Add(root.transform, PrimitiveMesh.Box(4.2f, 0.12f, 1.6f), metal, new Vector3(0f, 2.6f, 0f));
            Add(root.transform, PrimitiveMesh.Box(0.14f, 2.6f, 0.14f), metal, new Vector3(-2f, 1.3f, 0.7f));
            Add(root.transform, PrimitiveMesh.Box(0.14f, 2.6f, 0.14f), metal, new Vector3(2f, 1.3f, 0.7f));
            Add(root.transform, PrimitiveMesh.Box(4.0f, 1.6f, 0.08f), glass, new Vector3(0f, 1.5f, 0.75f));
            Add(root.transform, PrimitiveMesh.Box(3.6f, 0.12f, 0.45f), metal, new Vector3(0f, 0.55f, 0.35f));
            return root;
        }

        public static GameObject WaterTank(Transform parent, Vector3 at, float radius, Material tank)
        {
            var root = new GameObject("Prop_WaterTank");
            root.transform.SetParent(parent, false);
            root.transform.localPosition = at;
            Add(root.transform, PrimitiveMesh.Cylinder(radius, radius * 1.1f, 12), tank,
                new Vector3(0f, radius * 0.55f, 0f));
            return root;
        }

        private static void Add(Transform parent, Mesh mesh, Material material, Vector3 localPosition)
        {
            var go = new GameObject("part");
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPosition;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
        }
    }
}
