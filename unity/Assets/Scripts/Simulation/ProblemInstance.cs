using System.Collections.Generic;
using UnityEngine;

namespace NavBharat.Simulation
{
    /// <summary>
    /// One live civic problem in a settlement. Carries the metric that must move, the 3D marker the
    /// player can tap, and the state of its fix chain.
    /// </summary>
    public sealed class ProblemInstance : MonoBehaviour
    {
        public string ProblemId;
        public string ProblemType;
        public string DistrictId;
        public string Title;
        public float Severity = 0.5f;
        public bool Historical;
        public bool Resolved { get; private set; }

        public readonly List<string> FixLog = new List<string>();
        public float MetricBefore;
        public float MetricAfter;
        public string MetricName;

        private Renderer _markerRenderer;
        private Material _material;

        public void Initialise(string problemId, string problemType, string districtId, string title,
                               float severity, bool historical, string metricName, float metricBefore)
        {
            ProblemId = problemId;
            ProblemType = problemType;
            DistrictId = districtId;
            Title = title;
            Severity = severity;
            Historical = historical;
            MetricName = metricName;
            MetricBefore = metricBefore;
            MetricAfter = metricBefore;
        }

        public void AttachVisual(Material source, Color colour)
        {
            // per-instance material: markers are individually coloured, and a shared material would
            // recolour every problem in the settlement at once
            _material = new Material(source) { color = colour };
            var filter = gameObject.AddComponent<MeshFilter>();
            filter.sharedMesh = NavBharat.Geo.PrimitiveMesh.Box(6f, 0.4f, 6f);
            _markerRenderer = gameObject.AddComponent<MeshRenderer>();
            _markerRenderer.sharedMaterial = _material;
            var collider = gameObject.AddComponent<BoxCollider>();
            collider.size = new Vector3(6f, 6f, 6f);
            collider.center = new Vector3(0f, 3f, 0f);
        }

        public void AppendStep(string line)
        {
            FixLog.Add(line);
            if (FixLog.Count > 24) FixLog.RemoveAt(0);
        }

        public void MarkResolved(float metricAfter)
        {
            Resolved = true;
            MetricAfter = metricAfter;
            if (_material != null) _material.color = new Color(0.25f, 0.75f, 0.42f);
            transform.localScale = new Vector3(0.6f, 0.6f, 0.6f);
        }

        public string BeforeAfterLine()
        {
            return string.Format("{0}: {1:0.##} -> {2:0.##}", MetricName, MetricBefore, MetricAfter);
        }
    }
}
