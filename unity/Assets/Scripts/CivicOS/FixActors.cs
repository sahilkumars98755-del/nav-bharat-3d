using System.Collections;
using System.Collections.Generic;
using NavBharat.Geo;
using NavBharat.Simulation;
using UnityEngine;

namespace NavBharat.CivicOS
{
    public sealed class FixContext
    {
        public ProblemInstance Problem;
        public FixChain Chain;
        public Transform Anchor;
    }

    public interface IFixActor
    {
        IEnumerator Run(FixStep step, FixContext context);
    }

    /// <summary>
    /// Each phase has a body that performs it. The actors are deliberately simple transforms: a
    /// drone flies, a bollard rises, a paver sweeps. The point is legibility -- the player should be
    /// able to read the fix off the screen without opening a log.
    /// </summary>
    public static class FixActorFactory
    {
        private static readonly Dictionary<string, IFixActor> Cache = new Dictionary<string, IFixActor>();

        public static IFixActor Get(string actorName)
        {
            IFixActor actor;
            if (Cache.TryGetValue(actorName, out actor)) return actor;

            switch (actorName)
            {
                case "SENSOR": actor = new SensorActor(); break;
                case "DRONE": actor = new DroneActor(); break;
                case "BOLLARD": actor = new BollardActor(); break;
                case "PAVER": actor = new PaverActor(); break;
                case "NUDGE": actor = new NudgeActor(); break;
                case "VERIFIER": actor = new VerifierActor(); break;
                default: actor = new QueueActor(); break;
            }
            Cache[actorName] = actor;
            return actor;
        }
    }

    internal static class ActorVisual
    {
        public static GameObject Create(Transform parent, Vector3 size, Color colour, string name)
        {
            var go = new GameObject("Actor_" + name);
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshFilter>().sharedMesh = PrimitiveMesh.Box(size.x, size.y, size.z);
            var renderer = go.AddComponent<MeshRenderer>();
            var shader = Shader.Find("Universal Render Pipeline/Unlit");
            if (shader == null) shader = Shader.Find("Unlit/Color");
            if (shader == null) shader = Shader.Find("Standard");
            renderer.sharedMaterial = new Material(shader) { color = colour };
            return go;
        }

        public static IEnumerator Lerp(Transform target, Vector3 from, Vector3 to, float duration)
        {
            float elapsed = 0f;
            while (elapsed < duration)
            {
                elapsed += Time.deltaTime;
                target.localPosition = Vector3.Lerp(from, to, Mathf.Clamp01(elapsed / duration));
                yield return null;
            }
            target.localPosition = to;
        }
    }

    internal sealed class SensorActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            var ring = ActorVisual.Create(context.Anchor, new Vector3(1f, 0.2f, 1f),
                                          new Color(0.35f, 0.85f, 0.95f), "sensor");
            ring.transform.localPosition = Vector3.up * 1.5f;
            float duration = Mathf.Max(0.4f, step.durationSec);
            float elapsed = 0f;
            while (elapsed < duration)
            {
                elapsed += Time.deltaTime;
                float t = Mathf.Clamp01(elapsed / duration);
                ring.transform.localScale = Vector3.one * (1f + t * 26f);   // expanding ping
                yield return null;
            }
            Object.Destroy(ring);
        }
    }

    internal sealed class DroneActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            var drone = ActorVisual.Create(context.Anchor, new Vector3(1.6f, 0.7f, 1.6f),
                                           new Color(0.85f, 0.85f, 0.90f), "drone");
            Vector3 approach = new Vector3(0f, 70f, -70f);
            Vector3 hover = new Vector3(0f, 14f, 0f);
            float duration = Mathf.Max(0.6f, step.durationSec);
            yield return ActorVisual.Lerp(drone.transform, approach, hover, duration * 0.55f);
            yield return new WaitForSeconds(duration * 0.2f);
            yield return ActorVisual.Lerp(drone.transform, hover, approach, duration * 0.25f);
            Object.Destroy(drone);
        }
    }

    internal sealed class BollardActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            var bollard = ActorVisual.Create(context.Anchor, new Vector3(0.7f, 2.6f, 0.7f),
                                             new Color(0.95f, 0.78f, 0.20f), "bollard");
            float duration = Mathf.Max(0.5f, step.durationSec);
            yield return ActorVisual.Lerp(bollard.transform, new Vector3(0f, -2.6f, 0f),
                                          new Vector3(0f, 0f, 0f), duration * 0.6f);
            yield return new WaitForSeconds(duration * 0.4f);
            Object.Destroy(bollard);
        }
    }

    internal sealed class PaverActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            var paver = ActorVisual.Create(context.Anchor, new Vector3(3.2f, 1.1f, 2.0f),
                                           new Color(0.95f, 0.55f, 0.15f), "paver");
            float duration = Mathf.Max(0.6f, step.durationSec);
            yield return ActorVisual.Lerp(paver.transform, new Vector3(-9f, 0.6f, 0f),
                                          new Vector3(9f, 0.6f, 0f), duration * 0.8f);
            yield return new WaitForSeconds(duration * 0.2f);
            Object.Destroy(paver);
        }
    }

    internal sealed class NudgeActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            var billboard = ActorVisual.Create(context.Anchor, new Vector3(4.5f, 2.4f, 0.2f),
                                               new Color(0.30f, 0.62f, 0.95f), "nudge");
            billboard.transform.localPosition = new Vector3(0f, 5f, 0f);
            float duration = Mathf.Max(0.4f, step.durationSec);
            float elapsed = 0f;
            while (elapsed < duration)
            {
                elapsed += Time.deltaTime;
                float pulse = 1f + 0.12f * Mathf.Sin(elapsed * 8f);
                billboard.transform.localScale = new Vector3(pulse, pulse, 1f);
                yield return null;
            }
            Object.Destroy(billboard);
        }
    }

    internal sealed class QueueActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            yield return new WaitForSeconds(Mathf.Max(0.2f, step.durationSec * 0.5f));
        }
    }

    internal sealed class VerifierActor : IFixActor
    {
        public IEnumerator Run(FixStep step, FixContext context)
        {
            var beacon = ActorVisual.Create(context.Anchor, new Vector3(0.5f, 3.2f, 0.5f),
                                            new Color(0.30f, 0.90f, 0.45f), "verifier");
            beacon.transform.localPosition = new Vector3(2.5f, 1.6f, 0f);
            yield return new WaitForSeconds(Mathf.Max(0.3f, step.durationSec));
            Object.Destroy(beacon);
        }
    }
}
