using NavBharat.Geo;
using UnityEngine;

namespace NavBharat.Rendering
{
    /// <summary>
    /// A water plane for coastal and river edges. Uses NavBharat/WaterURP when the shader is present
    /// and falls back to a flat tinted material otherwise, so a missing shader degrades the look
    /// instead of breaking the scene.
    /// </summary>
    public sealed class WaterSurface : MonoBehaviour
    {
        public float Width = 4000f;
        public float Depth = 4000f;
        public Color Shallow = new Color(0.16f, 0.42f, 0.44f);
        public Color Deep = new Color(0.03f, 0.10f, 0.18f);

        private Material _material;
        private float _scroll;

        public void Build(float width, float depth)
        {
            Width = width;
            Depth = depth;

            Shader shader = Shader.Find("NavBharat/WaterURP");
            if (shader == null) shader = Shader.Find("Universal Render Pipeline/Lit");
            _material = new Material(shader) { name = "WaterRuntime" };

            if (_material.HasProperty("_ShallowColor")) _material.SetColor("_ShallowColor", Shallow);
            if (_material.HasProperty("_DeepColor")) _material.SetColor("_DeepColor", Deep);
            if (!_material.HasProperty("_ShallowColor")) _material.color = Shallow;

            var go = new GameObject("Water");
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, -1.5f, 0f);
            go.AddComponent<MeshFilter>().sharedMesh = PrimitiveMesh.Plane(width, depth, 8, 8);
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = _material;
        }

        private void Update()
        {
            if (_material == null) return;
            // scrolling wave layers: cheap, and it reads as current rather than a still plate
            _scroll += Time.deltaTime;
            if (_material.HasProperty("_ScrollA"))
            {
                _material.SetVector("_ScrollA", new Vector4(0.012f, 0.018f, 0f, _scroll * 0.05f));
            }
        }
    }
}
