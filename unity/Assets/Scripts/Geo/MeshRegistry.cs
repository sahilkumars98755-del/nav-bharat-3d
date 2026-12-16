using System;
using UnityEngine;

namespace NavBharat.Geo
{
    /// <summary>
    /// Generated meshes are imported assets, so they cannot be loaded by path at runtime. The editor
    /// post-processor writes this asset (Resources/NavBharatMeshRegistry.asset) after every import and
    /// the runtime looks meshes up by node id + LOD through it.
    /// </summary>
    [CreateAssetMenu(fileName = "NavBharatMeshRegistry", menuName = "Nav-Bharat/Mesh Registry")]
    public class MeshRegistry : ScriptableObject
    {
        [Serializable]
        public class Entry
        {
            public string nodeId;
            public string level;
            public int lod;
            public Mesh mesh;
            public float metresPerPixel;
            public Vector2 centreMetres;
        }

        public Entry[] entries = new Entry[0];
        public string generatedAt;

        public Entry Find(string nodeId, int lod)
        {
            for (int i = 0; i < entries.Length; i++)
            {
                if (entries[i].nodeId == nodeId && entries[i].lod == lod) return entries[i];
            }
            return null;
        }

        public Entry FindLevel(string nodeId, string level)
        {
            for (int i = 0; i < entries.Length; i++)
            {
                if (entries[i].nodeId == nodeId && entries[i].level == level) return entries[i];
            }
            return null;
        }
    }
}
