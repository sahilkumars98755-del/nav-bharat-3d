using System.Collections.Generic;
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

        /// <summary>Closed cylinder standing on the origin, used for tanks and poles.</summary>
        public static Mesh Cylinder(float radius, float height, int sides)
        {
            sides = Mathf.Max(6, sides);
            var verts = new List<Vector3>();
            var uvs = new List<Vector2>();
            var tris = new List<int>();

            for (int i = 0; i < sides; i++)
            {
                float a = (i / (float)sides) * Mathf.PI * 2f;
                float x = Mathf.Cos(a) * radius;
                float z = Mathf.Sin(a) * radius;
                verts.Add(new Vector3(x, 0f, z));
                verts.Add(new Vector3(x, height, z));
                uvs.Add(new Vector2(i / (float)sides, 0f));
                uvs.Add(new Vector2(i / (float)sides, 1f));
            }
            for (int i = 0; i < sides; i++)
            {
                int a = i * 2, b = a + 1;
                int c = ((i + 1) % sides) * 2, d = c + 1;
                tris.AddRange(new[] { a, c, d, a, d, b });
            }
            int topCentre = verts.Count;
            verts.Add(new Vector3(0f, height, 0f)); uvs.Add(new Vector2(0.5f, 0.5f));
            int bottomCentre = verts.Count;
            verts.Add(Vector3.zero); uvs.Add(new Vector2(0.5f, 0.5f));
            for (int i = 0; i < sides; i++)
            {
                int a = i * 2, c = ((i + 1) % sides) * 2;
                tris.AddRange(new[] { topCentre, a + 1, c + 1 });
                tris.AddRange(new[] { bottomCentre, c, a });
            }

            var mesh = new Mesh { name = "Cylinder" };
            mesh.SetVertices(verts);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(tris.ToArray(), 0);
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
