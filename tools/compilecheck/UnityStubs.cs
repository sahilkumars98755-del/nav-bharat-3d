// Minimal Unity API stubs so the game scripts can be type-checked by the real C# compiler.
//
// WHY THIS EXISTS: the sandbox that authors this project has no Unity install, and the CI runner has
// no Unity licence. Without something like this, "the C# compiles" is an untested claim. With it,
// `dotnet build` type-checks every script against signatures that mirror the engine, so a typo, a
// wrong argument type or a missing using fails the build on every push.
//
// WHAT IT IS NOT: a Unity emulator. These types have no behaviour. Anything that would only fail at
// runtime (a null reference, a wrong layer mask) is invisible here. It proves the code is
// well-formed C#, not that it is correct Unity.
//
// Keep in sync with the engine API actually used. If a script needs a member that is missing here,
// add it with the real signature rather than loosening the script.
#pragma warning disable CS0067, CS0169, CS0414, CS0649, CS1591

using System;
using System.Collections;
using System.Collections.Generic;

namespace UnityEngine
{
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
        public static Vector2 zero => new Vector2(0, 0);
        public static Vector2 one => new Vector2(1, 1);
        public float sqrMagnitude => x * x + y * y;
        public float magnitude => (float)Math.Sqrt(x * x + y * y);
        public static Vector2 operator +(Vector2 a, Vector2 b) => new Vector2(a.x + b.x, a.y + b.y);
        public static Vector2 operator -(Vector2 a, Vector2 b) => new Vector2(a.x - b.x, a.y - b.y);
        public static Vector2 operator *(Vector2 a, float f) => new Vector2(a.x * f, a.y * f);
        public static implicit operator Vector3(Vector2 v) => new Vector3(v.x, v.y, 0f);
    }

    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
        public static Vector3 zero => new Vector3(0, 0, 0);
        public static Vector3 one => new Vector3(1, 1, 1);
        public static Vector3 up => new Vector3(0, 1, 0);
        public static Vector3 forward => new Vector3(0, 0, 1);
        public static Vector3 right => new Vector3(1, 0, 0);
        public float sqrMagnitude => x * x + y * y + z * z;
        public float magnitude => (float)Math.Sqrt(sqrMagnitude);
        public Vector3 normalized => magnitude > 0 ? this * (1f / magnitude) : zero;
        public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
        public static Vector3 operator -(Vector3 a, Vector3 b) => new Vector3(a.x - b.x, a.y - b.y, a.z - b.z);
        public static Vector3 operator -(Vector3 a) => new Vector3(-a.x, -a.y, -a.z);
        public static Vector3 operator *(Vector3 a, float f) => new Vector3(a.x * f, a.y * f, a.z * f);
        public static Vector3 operator *(float f, Vector3 a) => a * f;
        public static Vector3 operator /(Vector3 a, float f) => new Vector3(a.x / f, a.y / f, a.z / f);
        public static Vector3 Lerp(Vector3 a, Vector3 b, float t) => a + (b - a) * t;
        public static float Distance(Vector3 a, Vector3 b) => (a - b).magnitude;
        public static Vector3 Cross(Vector3 a, Vector3 b) =>
            new Vector3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
        public static float Dot(Vector3 a, Vector3 b) => a.x * b.x + a.y * b.y + a.z * b.z;
        public static implicit operator Vector2(Vector3 v) => new Vector2(v.x, v.y);
    }

    public struct Vector4
    {
        public float x, y, z, w;
        public Vector4(float x, float y, float z, float w) { this.x = x; this.y = y; this.z = z; this.w = w; }
    }

    public struct Quaternion
    {
        public float x, y, z, w;
        public static Quaternion identity => new Quaternion();
        public static Quaternion Euler(float x, float y, float z) => new Quaternion();
        public static Quaternion Slerp(Quaternion a, Quaternion b, float t) => a;
        public static Quaternion LookRotation(Vector3 forward) => identity;
        public static Quaternion LookRotation(Vector3 forward, Vector3 up) => identity;
    }

    public struct Color
    {
        public float r, g, b, a;
        public Color(float r, float g, float b) { this.r = r; this.g = g; this.b = b; a = 1f; }
        public Color(float r, float g, float b, float a) { this.r = r; this.g = g; this.b = b; this.a = a; }
        public static Color white => new Color(1, 1, 1);
        public static Color black => new Color(0, 0, 0);
        public static Color clear => new Color(0, 0, 0, 0);
        public static Color red => new Color(1, 0, 0);
        public static Color green => new Color(0, 1, 0);
        public static Color blue => new Color(0, 0, 1);
        public static Color yellow => new Color(1, 1, 0);
        public static Color gray => new Color(.5f, .5f, .5f);
        public static Color Lerp(Color a, Color b, float t) => a;
        public static Color HSVToRGB(float h, float s, float v) => white;
        public static Color operator *(Color a, float f) => new Color(a.r * f, a.g * f, a.b * f, a.a);
        public static Color operator *(Color a, Color b) => a;
    }

    public struct Color32
    {
        public byte r, g, b, a;
        public Color32(byte r, byte g, byte b, byte a) { this.r = r; this.g = g; this.b = b; this.a = a; }
        public static implicit operator Color(Color32 c) => new Color(c.r / 255f, c.g / 255f, c.b / 255f, c.a / 255f);
    }

    public struct Rect
    {
        public float x, y, width, height;
        public Rect(float x, float y, float width, float height)
        { this.x = x; this.y = y; this.width = width; this.height = height; }
        public float xMin => x;
        public float yMin => y;
        public float xMax => x + width;
        public float yMax => y + height;
    }

    public struct Matrix4x4
    {
        public static Matrix4x4 identity => new Matrix4x4();
        public static Matrix4x4 TRS(Vector3 pos, Quaternion q, Vector3 scale) => identity;
    }

    public struct Bounds
    {
        public Vector3 center, size, extents, min, max;
        public Bounds(Vector3 center, Vector3 size) { this.center = center; this.size = size; extents = size * .5f; min = center - extents; max = center + extents; }
    }

    public static class Mathf
    {
        public const float PI = 3.14159265f;
        public const float Infinity = float.PositiveInfinity;
        public static float Sin(float f) => (float)Math.Sin(f);
        public static float Cos(float f) => (float)Math.Cos(f);
        public static float Sqrt(float f) => (float)Math.Sqrt(f);
        public static float Abs(float f) => Math.Abs(f);
        public static int Abs(int f) => Math.Abs(f);
        public static float Max(float a, float b) => Math.Max(a, b);
        public static int Max(int a, int b) => Math.Max(a, b);
        public static float Min(float a, float b) => Math.Min(a, b);
        public static int Min(int a, int b) => Math.Min(a, b);
        public static float Clamp(float v, float lo, float hi) => v < lo ? lo : (v > hi ? hi : v);
        public static int Clamp(int v, int lo, int hi) => v < lo ? lo : (v > hi ? hi : v);
        public static float Clamp01(float v) => Clamp(v, 0f, 1f);
        public static float Lerp(float a, float b, float t) => a + (b - a) * Clamp01(t);
        public static float InverseLerp(float a, float b, float v) => a == b ? 0f : Clamp01((v - a) / (b - a));
        public static float SmoothStep(float from, float to, float t) => Lerp(from, to, t);
        public static int FloorToInt(float f) => (int)Math.Floor(f);
        public static int CeilToInt(float f) => (int)Math.Ceiling(f);
        public static int RoundToInt(float f) => (int)Math.Round(f);
        public static float Floor(float f) => (float)Math.Floor(f);
        public static float Round(float f) => (float)Math.Round(f);
        public static float Pow(float a, float b) => (float)Math.Pow(a, b);
        public static float Exp(float f) => (float)Math.Exp(f);
        public static float Log(float f) => (float)Math.Log(f);
        public static float Repeat(float t, float length) => t - (float)Math.Floor(t / length) * length;
        public static float PingPong(float t, float length) => length - Math.Abs(Repeat(t, 2 * length) - length);
        public static float MoveTowards(float cur, float target, float delta) => cur;
        public static float PerlinNoise(float x, float y) => 0f;
        public static float Sign(float f) => f >= 0 ? 1f : -1f;
        public static float Atan2(float y, float x) => (float)Math.Atan2(y, x);
        public static float Rad2Deg => 57.29578f;
        public static float Deg2Rad => 0.0174533f;
    }

    public static class Time
    {
        public static float deltaTime => 0.016f;
        public static float unscaledDeltaTime => 0.016f;
        public static float time => 0f;
        public static float realtimeSinceStartup => 0f;
        public static int frameCount => 0;
        public static float timeScale { get; set; }
    }

    public static class Debug
    {
        public static void Log(object message) { }
        public static void LogWarning(object message) { }
        public static void LogError(object message) { }
        public static void LogException(Exception e) { }
    }

    public static class Resources
    {
        public static T Load<T>(string path) where T : Object => default;
        public static Object Load(string path) => null;
        public static Object[] LoadAll(string path) => new Object[0];
        public static void UnloadUnusedAssets() { }
    }

    public static class Application
    {
        public static string persistentDataPath => "/tmp";
        public static string streamingAssetsPath => "/tmp";
        public static string version => "1.0";
        public static int targetFrameRate { get; set; }
        public static bool isEditor => false;
        public static bool isMobilePlatform => true;
    }

    public static class Screen
    {
        public static int width => 1920;
        public static int height => 1080;
        public static float dpi => 400f;
    }

    public static class QualitySettings
    {
        public static int vSyncCount { get; set; }
        public static int shadowDistance { get; set; }
        public static int antiAliasing { get; set; }
    }

    public static class JsonUtility
    {
        public static T FromJson<T>(string json) => default;
        public static string ToJson(object obj) => "";
        public static string ToJson(object obj, bool prettyPrint) => "";
        public static void FromJsonOverwrite(string json, object target) { }
    }

    public class Object
    {
        public string name { get; set; }
        public HideFlags hideFlags { get; set; }
        public static void Destroy(Object obj) { }
        public static void Destroy(Object obj, float t) { }
        public static void DestroyImmediate(Object obj) { }
        public static void DontDestroyOnLoad(Object obj) { }
        public static T FindAnyObjectByType<T>() where T : Object => default;
        public static T FindFirstObjectByType<T>() where T : Object => default;
        public static Object Instantiate(Object original) => original;
        public static bool operator ==(Object a, Object b) => ReferenceEquals(a, b);
        public static bool operator !=(Object a, Object b) => !ReferenceEquals(a, b);
        public override bool Equals(object o) => ReferenceEquals(this, o);
        public override int GetHashCode() => base.GetHashCode();
        public static implicit operator bool(Object o) => !ReferenceEquals(o, null);
    }

    public enum HideFlags { None = 0, HideInHierarchy = 1 }

    public class Component : Object
    {
        public GameObject gameObject { get; }
        public Transform transform { get; }
        public T GetComponent<T>() => default;
        public T GetComponentInChildren<T>() => default;
        public T[] GetComponentsInChildren<T>() => new T[0];
        public bool TryGetComponent<T>(out T component) { component = default; return false; }
        public string tag { get; set; }
    }

    public class Behaviour : Component { public bool enabled { get; set; } public bool isActiveAndEnabled => enabled; }

    public class MonoBehaviour : Behaviour
    {
        public Coroutine StartCoroutine(IEnumerator routine) => null;
        public void StopCoroutine(IEnumerator routine) { }
        public void StopCoroutine(Coroutine routine) { }
        public void StopAllCoroutines() { }
        public void Invoke(string method, float time) { }
        public void CancelInvoke() { }
    }

    public class Coroutine { }
    public class WaitForSeconds : YieldInstruction { public WaitForSeconds(float s) { } }
    public class WaitForSecondsRealtime : YieldInstruction { public WaitForSecondsRealtime(float s) { } }
    public class WaitForEndOfFrame : YieldInstruction { }
    public class YieldInstruction { }

    public class GameObject : Object
    {
        public GameObject() { }
        public GameObject(string name) { this.name = name; }
        public Transform transform { get; }
        public string tag { get; set; }
        public int layer { get; set; }
        public bool activeSelf => true;
        public bool activeInHierarchy => true;
        public void SetActive(bool value) { }
        public T AddComponent<T>() where T : Component => default;
        public T GetComponent<T>() => default;
        public T GetComponentInChildren<T>() => default;
        public T[] GetComponentsInChildren<T>() => new T[0];
        public static GameObject Find(string name) => null;
        public static GameObject CreatePrimitive(PrimitiveType type) => null;
    }

    public enum PrimitiveType { Sphere, Capsule, Cylinder, Cube, Plane, Quad }

    public class Transform : Component, IEnumerable
    {
        public Vector3 position { get; set; }
        public Vector3 localPosition { get; set; }
        public Vector3 localScale { get; set; }
        public Vector3 lossyScale { get; }
        public Vector3 eulerAngles { get; set; }
        public Vector3 localEulerAngles { get; set; }
        public Quaternion rotation { get; set; }
        public Quaternion localRotation { get; set; }
        public Vector3 forward { get; set; }
        public Vector3 up { get; set; }
        public Vector3 right { get; set; }
        public Transform parent { get; set; }
        public int childCount { get; }
        public Transform GetChild(int index) => null;
        public void SetParent(Transform parent) { }
        public void SetParent(Transform parent, bool worldPositionStays) { }
        public void LookAt(Transform target) { }
        public void LookAt(Vector3 worldPosition) { }
        public void Translate(Vector3 translation) { }
        public void Rotate(Vector3 eulers) { }
        public void RotateAround(Vector3 point, Vector3 axis, float angle) { }
        public IEnumerator GetEnumerator() => null;
    }

    public class Renderer : Component
    {
        public Material material { get; set; }
        public Material sharedMaterial { get; set; }
        public Material[] materials { get; set; }
        public bool enabled { get; set; }
        public Bounds bounds { get; }
        public bool shadowCastingMode { get; set; }
        public bool receiveShadows { get; set; }
    }

    public class MeshRenderer : Renderer { }
    public class MeshFilter : Component { public Mesh mesh { get; set; } public Mesh sharedMesh { get; set; } }
    public class Collider : Component { public bool enabled { get; set; } public Bounds bounds { get; } }
    public class BoxCollider : Collider { public Vector3 size { get; set; } public Vector3 center { get; set; } }
    public class SphereCollider : Collider { public float radius { get; set; } public Vector3 center { get; set; } }
    public class MeshCollider : Collider { public Mesh sharedMesh { get; set; } public bool convex { get; set; } }
    public class Rigidbody : Component { public bool isKinematic { get; set; } public Vector3 velocity { get; set; } }

    public class Mesh : Object
    {
        public Vector3[] vertices { get; set; }
        public int[] triangles { get; set; }
        public Vector2[] uv { get; set; }
        public Vector2[] uv2 { get; set; }
        public Color[] colors { get; set; }
        public Vector3[] normals { get; set; }
        public UnityEngine.Rendering.IndexFormat indexFormat { get; set; }
        public void RecalculateNormals() { }
        public void RecalculateBounds() { }
        public void RecalculateTangents() { }
        public void Clear() { }
        public void SetVertices(List<Vector3> v) { }
        public void SetTriangles(int[] t, int submesh) { }
        public void SetUVs(int channel, List<Vector2> uvs) { }
        public void SetUVs(int channel, List<Vector3> uvs) { }
        public void SetNormals(List<Vector3> normals) { }
    }

    public class Material : Object
    {
        public Material(Shader shader) { }
        public Material(Material source) { }
        public Shader shader { get; set; }
        public Color color { get; set; }
        public Texture mainTexture { get; set; }
        public void SetFloat(string name, float value) { }
        public void SetColor(string name, Color value) { }
        public void SetVector(string name, Vector4 value) { }
        public void SetTexture(string name, Texture value) { }
        public void EnableKeyword(string keyword) { }
        public void DisableKeyword(string keyword) { }
        public bool HasProperty(string name) => false;
    }

    public class Shader : Object { public static Shader Find(string name) => null; }
    public class Texture : Object { public int width { get; } public int height { get; } }
    public enum TextureWrapMode { Repeat, Clamp, Mirror, MirrorOnce }
    public enum FilterMode { Point, Bilinear, Trilinear }
    public class Texture2D : Texture
    {
        public Texture2D(int w, int h) { }
        public void SetPixel(int x, int y, Color c) { }
        public void Apply() { }
    }

    public class ScriptableObject : Object
    {
        public static T CreateInstance<T>() where T : ScriptableObject => default;
        public static ScriptableObject CreateInstance(Type type) => null;
    }

    public class Camera : Behaviour
    {
        public static Camera main => null;
        public float fieldOfView { get; set; }
        public float nearClipPlane { get; set; }
        public float farClipPlane { get; set; }
        public bool orthographic { get; set; }
        public float orthographicSize { get; set; }
        public CameraClearFlags clearFlags { get; set; }
        public Color backgroundColor { get; set; }
        public int cullingMask { get; set; }
        public Ray ScreenPointToRay(Vector3 pos) => default;
        public Ray ScreenPointToRay(Vector2 pos) => default;
        public Vector3 WorldToScreenPoint(Vector3 pos) => default;
    }

    public enum CameraClearFlags { Skybox = 1, SolidColor = 2, Depth = 3, Nothing = 4 }

    public class Light : Behaviour
    {
        public LightType type { get; set; }
        public Color color { get; set; }
        public float intensity { get; set; }
        public float range { get; set; }
        public float spotAngle { get; set; }
        public LightShadows shadows { get; set; }
        public float shadowStrength { get; set; }
    }

    public enum LightType { Spot, Directional, Point, Area }
    public enum LightShadows { None, Hard, Soft }

    public class AudioListener : Behaviour { }
    public class AudioSource : Behaviour { public void Play() { } public void Stop() { } public AudioClip clip { get; set; } public float volume { get; set; } }
    public class AudioClip : Object { }

    public struct Ray
    {
        public Vector3 origin, direction;
        public Ray(Vector3 origin, Vector3 direction) { this.origin = origin; this.direction = direction; }
        public Vector3 GetPoint(float distance) => origin + direction * distance;
    }

    public struct RaycastHit
    {
        public Collider collider { get; }
        public Vector3 point { get; }
        public Vector3 normal { get; }
        public float distance { get; }
        public Transform transform { get; }
    }

    public static class Physics
    {
        public static bool Raycast(Ray ray, out RaycastHit hit) { hit = default; return false; }
        public static bool Raycast(Ray ray, out RaycastHit hit, float maxDistance) { hit = default; return false; }
        public static bool Raycast(Vector3 origin, Vector3 dir, out RaycastHit hit, float maxDistance) { hit = default; return false; }
        public static RaycastHit[] RaycastAll(Ray ray, float maxDistance) => new RaycastHit[0];
    }

    public static class Input
    {
        public static int touchCount => 0;
        public static Touch GetTouch(int index) => default;
        public static bool GetMouseButtonDown(int button) => false;
        public static bool GetMouseButton(int button) => false;
        public static Vector3 mousePosition => default;
        public static float GetAxis(string name) => 0f;
        public static bool GetKeyDown(KeyCode key) => false;
    }

    public struct Touch { public Vector2 position; public TouchPhase phase; public int fingerId; }
    public enum TouchPhase { Began, Moved, Stationary, Ended, Canceled }
    public enum KeyCode { None, Escape, Space }

    public static class GUI
    {
        public static Matrix4x4 matrix { get; set; }
        public static Color color { get; set; }
        public static GUISkin skin { get; set; }
        public static bool Button(Rect r, string text) => false;
        public static bool Button(Rect r, GUIContent c) => false;
        public static void Box(Rect r, GUIContent c) { }
        public static void Box(Rect r, GUIContent c, GUIStyle style) { }
        public static void Box(Rect r, string text, GUIStyle style) { }
        public static void Box(Rect r, string text) { }
        public static void Label(Rect r, string text) { }
        public static void Label(Rect r, string text, GUIStyle style) { }
        public static void Label(Rect r, GUIContent c, GUIStyle style) { }
        public static Vector2 BeginScrollView(Rect pos, Vector2 scroll, Rect viewRect) => scroll;
        public static void EndScrollView() { }
        public static void DrawTexture(Rect r, Texture t) { }
    }

    public class GUIStyle
    {
        public GUIStyle() { }
        public GUIStyle(GUIStyle other) { }
        public GUIStyleState normal = new GUIStyleState();
        public int fontSize { get; set; }
        public bool wordWrap { get; set; }
        public FontStyle fontStyle { get; set; }
        public TextAnchor alignment { get; set; }
    }

    public class GUIStyleState { public Color textColor { get; set; } public Texture2D background { get; set; } }
    public class GUISkin : Object { public GUIStyle box, label, button, window; }
    public class GUIContent
    {
        public GUIContent() { }
        public GUIContent(string text) { }
        public static GUIContent none => new GUIContent();
        public string text { get; set; }
    }
    public enum FontStyle { Normal, Bold, Italic, BoldAndItalic }
    public enum TextAnchor { UpperLeft, UpperCenter, UpperRight, MiddleLeft, MiddleCenter, MiddleRight, LowerLeft, LowerCenter, LowerRight }

    public class SerializeField : Attribute { }
    public class HeaderAttribute : Attribute { public HeaderAttribute(string header) { } }
    public class TooltipAttribute : Attribute { public TooltipAttribute(string tooltip) { } }
    public class RangeAttribute : Attribute { public RangeAttribute(float min, float max) { } }
    public class SpaceAttribute : Attribute { public SpaceAttribute() { } public SpaceAttribute(float h) { } }
    public class CreateAssetMenuAttribute : Attribute { public string fileName { get; set; } public string menuName { get; set; } public int order { get; set; } }
    public class RequireComponent : Attribute { public RequireComponent(Type t) { } }
    public class ExecuteAlways : Attribute { }
    public class RuntimeInitializeOnLoadMethodAttribute : Attribute
    {
        public RuntimeInitializeOnLoadMethodAttribute() { }
        public RuntimeInitializeOnLoadMethodAttribute(RuntimeInitializeLoadType type) { }
    }
    public enum RuntimeInitializeLoadType { AfterSceneLoad, BeforeSceneLoad, AfterAssembliesLoaded, BeforeSplashScreen, SubsystemRegistration }

    public static class Random
    {
        public static float value => 0.5f;
        public static float Range(float min, float max) => min;
        public static int Range(int min, int max) => min;
        public static void InitState(int seed) { }
    }
}

namespace UnityEngine.Rendering
{
    public enum IndexFormat { UInt16, UInt32 }

    public class VolumeParameter<T>
    {
        public T value;
        public VolumeParameter() { }
        public VolumeParameter(T v) { value = v; }
    }
    public class FloatParameter : VolumeParameter<float> { public FloatParameter(float v) : base(v) { } }
    public class ClampedFloatParameter : VolumeParameter<float>
    { public ClampedFloatParameter(float v, float min, float max) : base(v) { } }
    public class MinFloatParameter : VolumeParameter<float> { public MinFloatParameter(float v, float min) : base(v) { } }
    public class BoolParameter : VolumeParameter<bool> { public BoolParameter(bool v) : base(v) { } }
    public class ColorParameter : VolumeParameter<Color> { public ColorParameter(Color c) : base(c) { } }
    public class Vector2Parameter : VolumeParameter<Vector2> { public Vector2Parameter(Vector2 v) : base(v) { } }
    public class Vector3Parameter : VolumeParameter<Vector3> { public Vector3Parameter(Vector3 v) : base(v) { } }

    public class VolumeComponent : ScriptableObject { public bool active = true; }

    public class VolumeProfile : ScriptableObject
    {
        public T Add<T>(bool overrides = false) where T : VolumeComponent => default;
        public bool TryGet<T>(out T component) where T : VolumeComponent { component = default; return false; }
        public void Remove<T>() where T : VolumeComponent { }
    }

    public class Volume : MonoBehaviour
    {
        public VolumeProfile profile { get; set; }
        public VolumeProfile sharedProfile { get; set; }
        public float weight { get; set; }
        public bool isGlobal { get; set; }
        public float priority { get; set; }
    }

    public static class RenderSettings
    {
        public static Color ambientLight { get; set; }
        public static float ambientIntensity { get; set; }
        public static Color fogColor { get; set; }
        public static float fogDensity { get; set; }
        public static float fogStartDistance { get; set; }
        public static float fogEndDistance { get; set; }
        public static FogMode fogMode { get; set; }
        public static bool fog { get; set; }
        public static Material skybox { get; set; }
    }
    public enum FogMode { Linear = 1, Exponential = 2, ExponentialSquared = 3 }
}

namespace UnityEngine.Rendering.Universal
{
    public enum TonemappingMode { None, Neutral, ACES }
    public class TonemappingModeParameter : VolumeParameter<TonemappingMode>
    { public TonemappingModeParameter(TonemappingMode v) : base(v) { } }

    public class Tonemapping : VolumeComponent { public TonemappingModeParameter mode = new TonemappingModeParameter(TonemappingMode.None); }
    public class Bloom : VolumeComponent
    {
        public MinFloatParameter threshold = new MinFloatParameter(0.9f, 0f);
        public MinFloatParameter intensity = new MinFloatParameter(0f, 0f);
        public ClampedFloatParameter scatter = new ClampedFloatParameter(0.7f, 0f, 1f);
        public ColorParameter tint = new ColorParameter(Color.white);
        public BoolParameter highQualityFiltering = new BoolParameter(false);
    }
    public class ColorAdjustments : VolumeComponent
    {
        public FloatParameter postExposure = new FloatParameter(0f);
        public ClampedFloatParameter contrast = new ClampedFloatParameter(0f, -100f, 100f);
        public ClampedFloatParameter saturation = new ClampedFloatParameter(0f, -100f, 100f);
        public ColorParameter colorFilter = new ColorParameter(Color.white);
    }
    public class Vignette : VolumeComponent
    {
        public ClampedFloatParameter intensity = new ClampedFloatParameter(0f, 0f, 1f);
        public ClampedFloatParameter smoothness = new ClampedFloatParameter(0.2f, 0.01f, 1f);
        public ColorParameter color = new ColorParameter(Color.black);
    }
    public class DepthOfField : VolumeComponent
    {
        public ClampedFloatParameter focusDistance = new ClampedFloatParameter(10f, 0.1f, 300f);
        public ClampedFloatParameter aperture = new ClampedFloatParameter(5.6f, 1f, 32f);
    }
}

namespace UnityEngine.SceneManagement
{
    public static class SceneManager
    {
        public static Scene GetActiveScene() => default;
        public static void LoadScene(string name) { }
    }
    public struct Scene { public string name; public int buildIndex; }
}

namespace UnityEngine.Networking
{
    public class UnityWebRequestAsyncOperation : YieldInstruction { public UnityWebRequest webRequest { get; } }
    public class DownloadHandler { public string text { get; } public byte[] data { get; } }
    public class UnityWebRequest : IDisposable
    {
        public enum Result { InProgress, Success, ConnectionError, ProtocolError, DataProcessingError }
        public static UnityWebRequest Get(string uri) => null;
        public static UnityWebRequest Post(string uri, string data) => null;
        public Result result { get; }
        public string error { get; }
        public long responseCode { get; }
        public DownloadHandler downloadHandler { get; }
        public UnityWebRequestAsyncOperation SendWebRequest() => null;
        public void Dispose() { }
    }
}

namespace UnityEngine.EventSystems { public class EventSystem : MonoBehaviour { } }

namespace UnityEditor
{
    using UnityEngine;

    public class AssetImporter : UnityEngine.Object { public string assetPath { get; set; } public static AssetImporter GetAtPath(string path) => null; public void SaveAndReimport() { } }
    public class TextureImporter : AssetImporter
    {
        public TextureImporterType textureType { get; set; }
        public bool sRGBTexture { get; set; }
        public bool mipmapEnabled { get; set; }
        public int maxTextureSize { get; set; }
        public TextureImporterCompression textureCompression { get; set; }
        public TextureWrapMode wrapMode { get; set; }
        public FilterMode filterMode { get; set; }
        public int anisoLevel { get; set; }
        public TextureImporterSingleChannelComponent singleChannelComponent { get; set; }
        public TextureImporterNPOTScale npotScale { get; set; }
        public bool isReadable { get; set; }
    }
    public enum TextureImporterType { Default, NormalMap, Sprite, SingleChannel, Cookie }
    public enum TextureImporterCompression { Uncompressed, Compressed, CompressedHQ, CompressedLQ }
    public enum TextureImporterSingleChannelComponent { Alpha, Red }
    public enum TextureImporterNPOTScale { None, ToNearest, ToLarger, ToSmaller }

    public class ModelImporter : AssetImporter
    {
        public ModelImporterNormals importNormals { get; set; }
        public ModelImporterTangents importTangents { get; set; }
        public bool importAnimation { get; set; }
        public bool importBlendShapes { get; set; }
        public bool importCameras { get; set; }
        public bool importLights { get; set; }
        public ModelImporterMeshCompression meshCompression { get; set; }
        public bool isReadable { get; set; }
        public bool weldVertices { get; set; }
        public ModelImporterIndexFormat indexFormat { get; set; }
        public float globalScale { get; set; }
    }
    public enum ModelImporterNormals { Import, Calculate, None }
    public enum ModelImporterTangents { Import, CalculateMikk, CalculateLegacy, None }
    public enum ModelImporterMeshCompression { Off, Low, Medium, High }
    public enum ModelImporterIndexFormat { Auto, UInt16, UInt32 }

    public class AssetPostprocessor
    {
        public string assetPath { get; set; }
        public AssetImporter assetImporter { get; }
    }

    public static class AssetDatabase
    {
        public static void Refresh() { }
        public static void SaveAssets() { }
        public static T LoadAssetAtPath<T>(string path) where T : UnityEngine.Object => default;
        public static UnityEngine.Object[] LoadAllAssetsAtPath(string path) => new UnityEngine.Object[0];
        public static void CreateAsset(UnityEngine.Object asset, string path) { }
        public static string[] FindAssets(string filter) => new string[0];
        public static string[] FindAssets(string filter, string[] searchInFolders) => new string[0];
        public static string GUIDToAssetPath(string guid) => "";
        public static string AssetPathToGUID(string path) => "";
        public static void ImportAsset(string path) { }
    }

    public static class EditorApplication
    {
        public static Action delayCall;
        public static Action update;
        public static void Exit(int code) { }
        public static bool isPlaying { get; set; }
    }

    public static class EditorUtility
    {
        public static void SetDirty(UnityEngine.Object o) { }
        public static void DisplayProgressBar(string title, string info, float progress) { }
        public static void ClearProgressBar() { }
        public static bool DisplayDialog(string title, string message, string ok) => true;
    }

    public class MenuItem : Attribute
    {
        public MenuItem(string path) { }
        public MenuItem(string path, bool validate) { }
        public MenuItem(string path, bool validate, int priority) { }
    }

    public class InitializeOnLoadAttribute : Attribute { }
    public class CustomEditor : Attribute { public CustomEditor(Type t) { } }

    public static class PlayerSettings
    {
        public static string companyName { get; set; }
        public static string productName { get; set; }
        public static string bundleVersion { get; set; }
        public static void SetApplicationIdentifier(BuildTargetGroup group, string id) { }
        public static void SetScriptingBackend(BuildTargetGroup group, ScriptingImplementation impl) { }
        public static void SetManagedStrippingLevel(BuildTargetGroup group, ManagedStrippingLevel level) { }
        public static class Android
        {
            public static AndroidSdkVersions minSdkVersion { get; set; }
            public static AndroidSdkVersions targetSdkVersion { get; set; }
            public static AndroidArchitecture targetArchitectures { get; set; }
            public static int bundleVersionCode { get; set; }
            public static TextureCompressionFormat[] textureCompressionFormats { get; set; }
        }
    }

    public enum AndroidSdkVersions { AndroidApiLevelAuto, AndroidApiLevel26, AndroidApiLevel33 }
    [Flags] public enum AndroidArchitecture { None = 0, ARMv7 = 1, ARM64 = 2, X86 = 4, X86_64 = 8, All = -1 }
    public enum ScriptingImplementation { Mono2x, IL2CPP }
    public enum ManagedStrippingLevel { Disabled, Low, Medium, High }
    public enum TextureCompressionFormat { Unknown, DXT, ETC, ETC2, ASTC, PVRTC }
    public enum BuildTarget { Android, iOS, StandaloneLinux64, StandaloneWindows64 }
    public enum BuildTargetGroup { Unknown, Android, iOS, Standalone }
    public enum BuildOptions { None = 0, Development = 1, AllowDebugging = 2 }


    public static class EditorUserBuildSettings { public static bool buildAppBundle { get; set; } }

    public struct BuildPlayerOptions
    {
        public string[] scenes;
        public string locationPathName;
        public BuildTarget target;
        public BuildTargetGroup targetGroup;
        public BuildOptions options;
    }

    public static class BuildPipeline
    {
        public static Build.Reporting.BuildReport BuildPlayer(BuildPlayerOptions options) => null;
        public static Build.Reporting.BuildReport BuildPlayer(string[] scenes, string path, BuildTarget target) => null;
    }
}

namespace UnityEditor.Build.Reporting
{
    public enum BuildResult { Unknown, Succeeded, Failed, Cancelled }

    public class BuildSummary
    {
        public BuildResult result { get; }
        public ulong totalSize { get; }
        public string outputPath { get; }
        public int totalErrors { get; }
        public int totalWarnings { get; }
    }

    public class BuildReport : UnityEngine.Object { public BuildSummary summary { get; } }
}

namespace UnityEditor.SceneManagement
{
    public enum NewSceneSetup { EmptyScene, DefaultGameObjects }
    public enum NewSceneMode { Single, Additive }
    public static class EditorSceneManager
    {
        public static UnityEngine.SceneManagement.Scene NewScene(NewSceneSetup setup, NewSceneMode mode) => default;
        public static bool SaveScene(UnityEngine.SceneManagement.Scene scene, string path) => true;
        public static bool SaveOpenScenes() => true;
    }
}

namespace TMPro
{
    using UnityEngine;
    public class TMP_Text : MonoBehaviour { public string text { get; set; } public float fontSize { get; set; } }
    public class TextMeshProUGUI : TMP_Text { }
    public class TextMeshPro : TMP_Text { }
}
