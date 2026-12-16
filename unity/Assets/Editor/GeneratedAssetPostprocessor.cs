using System.Collections.Generic;
using System.IO;
using NavBharat.Geo;
using UnityEditor;
using UnityEngine;

namespace NavBharat.EditorTools
{
    /// <summary>
    /// Import settings for generated content, plus the mesh registry rebuild.
    ///
    /// Texture maps are identified by filename suffix, so the Python generator does not need to write
    /// .meta files: anything ending _N is a normal map, _R roughness, _AO occlusion, _H height.
    /// </summary>
    public sealed class GeneratedAssetPostprocessor : AssetPostprocessor
    {
        private const string GeneratedRoot = "Assets/Generated";

        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(GeneratedRoot)) return;
            var importer = (TextureImporter)assetImporter;
            string name = Path.GetFileNameWithoutExtension(assetPath).ToLowerInvariant();

            importer.textureType = TextureImporterType.Default;
            importer.sRGBTexture = name.EndsWith("_albedo");
            importer.mipmapEnabled = true;
            importer.maxTextureSize = 4096;
            importer.textureCompression = TextureImporterCompression.CompressedHQ;
            importer.wrapMode = TextureWrapMode.Repeat;
            importer.filterMode = FilterMode.Trilinear;
            importer.anisoLevel = 4;

            if (name.EndsWith("_normal"))
            {
                importer.textureType = TextureImporterType.NormalMap;
                importer.sRGBTexture = false;
            }
            else if (name.EndsWith("_height"))
            {
                importer.sRGBTexture = false;
                importer.textureType = TextureImporterType.SingleChannel;
                importer.singleChannelComponent = TextureImporterSingleChannelComponent.Red;
            }
            else if (name.EndsWith("_rough") || name.EndsWith("_ao"))
            {
                importer.sRGBTexture = false;
                importer.textureType = TextureImporterType.SingleChannel;
                importer.singleChannelComponent = TextureImporterSingleChannelComponent.Red;
            }
        }

        private void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(GeneratedRoot)) return;
            var importer = (ModelImporter)assetImporter;
            importer.importNormals = ModelImporterNormals.Import;
            importer.importTangents = ModelImporterTangents.CalculateMikk;
            importer.importAnimation = false;
            importer.importBlendShapes = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.meshCompression = ModelImporterMeshCompression.Off;
            importer.isReadable = false;
            importer.weldVertices = false;
            importer.indexFormat = ModelImporterIndexFormat.UInt32;
            importer.globalScale = 1f;
        }

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted,
                                                   string[] moved, string[] movedFrom)
        {
            bool touched = false;
            for (int i = 0; i < imported.Length; i++)
            {
                if (imported[i].StartsWith(GeneratedRoot + "/Meshes")) { touched = true; break; }
            }
            if (!touched) return;
            EditorApplication.delayCall += RebuildMeshRegistry;
        }

        [MenuItem("Nav-Bharat/Rebuild Mesh Registry")]
        public static void RebuildMeshRegistry()
        {
            const string manifestPath = "Assets/Generated/mesh_manifest.json";
            if (!File.Exists(manifestPath))
            {
                Debug.LogWarning("[NavBharat] no mesh_manifest.json; skipping registry rebuild");
                return;
            }

            var manifest = JsonUtility.FromJson<MeshManifest>(File.ReadAllText(manifestPath));
            if (manifest == null || manifest.meshes == null) return;

            Directory.CreateDirectory("Assets/Resources");
            const string assetPath = "Assets/Resources/NavBharatMeshRegistry.asset";
            var registry = AssetDatabase.LoadAssetAtPath<MeshRegistry>(assetPath);
            if (registry == null)
            {
                registry = ScriptableObject.CreateInstance<MeshRegistry>();
                AssetDatabase.CreateAsset(registry, assetPath);
            }

            var entries = new List<MeshRegistry.Entry>();
            for (int i = 0; i < manifest.meshes.Length; i++)
            {
                var m = manifest.meshes[i];
                string objPath = m.path.Replace("\\", "/");
                if (!objPath.StartsWith("Assets/")) objPath = "Assets/" + objPath;
                var meshes = AssetDatabase.LoadAllAssetsAtPath(objPath);
                Mesh found = null;
                for (int k = 0; k < meshes.Length; k++)
                {
                    var mesh = meshes[k] as Mesh;
                    if (mesh != null) { found = mesh; break; }
                }
                if (found == null) continue;

                var entry = new MeshRegistry.Entry
                {
                    nodeId = m.nodeId,
                    level = m.level,
                    lod = m.lod,
                    mesh = found,
                    metresPerPixel = m.metresPerPixel,
                    centreMetres = new Vector2(m.bounds.x + m.bounds.w * 0.5f,
                                               m.bounds.y + m.bounds.h * 0.5f),
                };
                entries.Add(entry);
            }

            registry.entries = entries.ToArray();
            registry.generatedAt = manifest.generatedAt;
            EditorUtility.SetDirty(registry);
            AssetDatabase.SaveAssets();
            Debug.Log(string.Format("[NavBharat] mesh registry rebuilt: {0} entries", entries.Count));
        }

        [System.Serializable]
        private class MeshManifest
        {
            public int schemaVersion;
            public string generatedAt;
            public MeshEntry[] meshes;
        }

        [System.Serializable]
        private class MeshEntry
        {
            public string path;
            public string nodeId;
            public string level;
            public int lod;
            public float metresPerPixel;
            public MeshBounds bounds;
        }

        [System.Serializable]
        private class MeshBounds
        {
            public float x, y, w, h;
        }
    }
}
