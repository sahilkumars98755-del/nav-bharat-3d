using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace NavBharat.EditorTools
{
    /// <summary>
    /// Batch-mode Android build, driven by build.sh:
    ///   Unity -batchmode -quit -projectPath unity -executeMethod
    ///         NavBharat.EditorTools.PlayerBuilder.BuildAndroid -nbProfile full
    ///
    /// Also creates the entry scene if the repo does not have one, because the whole app bootstraps
    /// itself at runtime and needs exactly one empty scene to exist.
    /// </summary>
    public static class PlayerBuilder
    {
        private const string ScenePath = "Assets/Scenes/Main.unity";

        [MenuItem("Nav-Bharat/Build Android")]
        public static void BuildAndroid()
        {
            string profile = Argument("-nbProfile") ?? "Dev";
            bool release = profile.Equals("Release", System.StringComparison.OrdinalIgnoreCase)
                        || profile.Equals("full", System.StringComparison.OrdinalIgnoreCase);

            EnsureScene();
            ConfigurePlayer(release);

            string outputDir = Path.Combine(Directory.GetCurrentDirectory(), "Builds", "Android");
            Directory.CreateDirectory(outputDir);
            string output = Path.Combine(outputDir, release ? "NavBharat3D-release.aab"
                                                            : "NavBharat3D-dev.apk");

            var options = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = output,
                target = BuildTarget.Android,
                targetGroup = BuildTargetGroup.Android,
                options = release ? BuildOptions.None : BuildOptions.Development,
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            BuildSummary summary = report.summary;
            Debug.Log(string.Format("[NavBharat] build {0}: {1:0.0} MB, {2}",
                                    summary.result, summary.totalSize / 1e6, output));
            if (summary.result != BuildResult.Succeeded)
            {
                EditorApplication.Exit(1);
            }
        }

        private static void EnsureScene()
        {
            if (File.Exists(ScenePath)) return;
            Directory.CreateDirectory("Assets/Scenes");
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();
            Debug.Log("[NavBharat] created entry scene " + ScenePath);
        }

        private static void ConfigurePlayer(bool release)
        {
            PlayerSettings.companyName = "NavBharat";
            PlayerSettings.productName = "Nav-Bharat 3D";
            PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.Android, "in.navbharat.sim3d");
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel26;
            PlayerSettings.Android.targetSdkVersion = AndroidSdkVersions.AndroidApiLevelAuto;
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.SetScriptingBackend(BuildTargetGroup.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.bundleVersionCode = 1;
            PlayerSettings.bundleVersion = release ? "1.0.0" : "0.1.0-dev";
            PlayerSettings.SetManagedStrippingLevel(BuildTargetGroup.Android,
                release ? ManagedStrippingLevel.Medium : ManagedStrippingLevel.Low);

            PlayerSettings.Android.textureCompressionFormats = new[]
            {
                TextureCompressionFormat.ASTC, TextureCompressionFormat.ETC2,
            };

            EditorUserBuildSettings.buildAppBundle = release;
            QualitySettings.vSyncCount = 0;
        }

        private static string Argument(string name)
        {
            string[] args = System.Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == name) return args[i + 1];
            }
            return null;
        }
    }
}
