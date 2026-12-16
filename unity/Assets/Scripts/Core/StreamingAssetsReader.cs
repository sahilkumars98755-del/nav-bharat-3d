using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.Networking;

namespace NavBharat.Core
{
    /// <summary>
    /// Reads StreamingAssets on every platform. On Android the folder lives inside the APK, so a
    /// plain File.ReadAllText fails there -- UnityWebRequest is the only portable path.
    /// </summary>
    public static class StreamingAssetsReader
    {
        public static string PathFor(string relative)
        {
            return Path.Combine(Application.streamingAssetsPath, relative);
        }

        /// <summary>Desktop/editor only. Use ReadAsync everywhere else.</summary>
        public static string ReadSync(string relative)
        {
            string path = PathFor(relative);
            if (!File.Exists(path))
            {
                Debug.LogWarning("[NavBharat] StreamingAssets file missing: " + path);
                return null;
            }
            return File.ReadAllText(path);
        }

        public static IEnumerator ReadAsync(string relative, System.Action<string> onDone)
        {
            string path = PathFor(relative);
            if (!path.Contains("://"))
            {
                onDone(File.Exists(path) ? File.ReadAllText(path) : null);
                yield break;
            }

            using (UnityWebRequest request = UnityWebRequest.Get(path))
            {
                yield return request.SendWebRequest();
#if UNITY_2020_2_OR_NEWER
                bool failed = request.result != UnityWebRequest.Result.Success;
#else
                bool failed = request.isNetworkError || request.isHttpError;
#endif
                if (failed)
                {
                    Debug.LogError("[NavBharat] cannot read " + relative + ": " + request.error);
                    onDone(null);
                    yield break;
                }
                onDone(request.downloadHandler.text);
            }
        }
    }
}
