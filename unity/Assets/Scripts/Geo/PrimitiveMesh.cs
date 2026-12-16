using UnityEngine;

namespace NavBharat.Geo
{
    /// <summary>
    /// Runtime meshes for procedural content. Buildings, streets and placeholder plates are built
    /// from these so a fresh clone renders something before a single art asset exists.
    /// </summary>
    public static class PrimitiveMesh
    {
        public static Mesh Plane(float width, float depth, int segmentsX, int segmentsZ)
        {
            segmentsX = Mathf.Max(1, segmentsX);
            segmentsZ = Mathf.Max(1, segmentsZ);
            var vertices = new Vector3[(segmentsX + 1) * (segmentsZ + 1)];
            var uvs = new Vector2[vertices.Length];
            var triangles = new int[segmentsX * segmentsZ * 6];

            for (int z = 0, i = 0; z <= segmentsZ; z++)
            {
                for (int x = 0; x <= segmentsX; x++, i++)
                {
                    vertices[i] = new Vector3(
                        (x / (float)segmentsX - 0.5f) * width, 0f,
                        (z / (float)segmentsZ - 0.5f) * depth);
                    uvs[i] = new Vector2(x / (float)segmentsX, z / (float)segmentsZ);
                }
            }

            for (int z = 0, t = 0, v = 0; z < segmentsZ; z++, v++)
            {
                for (int x = 0; x < segmentsX; x++, v++, t += 6)
                {
                    triangles[t + 0] = v;
                    triangles[t + 1] = v + segmentsX + 1;
                    triangles[t + 2] = v + 1;
                    triangles[t + 3] = v + 1;
                    triangles[t + 4] = v + segmentsX + 1;
                    triangles[t + 5] = v + segmentsX + 2;
                }
            }

            var mesh = new Mesh { name = "Plane" };
            if (vertices.Length > 65000) mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.vertices = vertices;
            mesh.uv = uvs;
            mesh.triangles = triangles;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        public static Mesh Box(float width, float height, float depth)
        {
            float x = width * 0.5f, y = height * 0.5f, z = depth * 0.5f;
            var v = new[]
            {
                new Vector3(-x, 0f, -z), new Vector3(x, 0f, -z), new Vector3(x, height, -z), new Vector3(-x, height, -z),
                new Vector3(-x, 0f,  z), new Vector3(x, 0f,  z), new Vector3(x, height,  z), new Vector3(-x, height,  z),
            };
            var tris = new[]
            {
                0, 1, 2, 0, 2, 3,   // back
                5, 4, 7, 5, 7, 6,   // front
                4, 0, 3, 4, 3, 7,   // left
                1, 5, 6, 1, 6, 2,   // right
                3, 2, 6, 3, 6, 7,   // top
                4, 5, 1, 4, 1, 0,   // bottom
            };
            var uvs = new Vector2[v.Length];
            for (int i = 0; i < v.Length; i++) uvs[i] = new Vector2(v[i].x / width + 0.5f, v[i].y / Mathf.Max(0.01f, height));

            var mesh = new Mesh { name = "Box" };
            mesh.vertices = v;
            mesh.triangles = tris;
            mesh.uv = uvs;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }
    }
}
