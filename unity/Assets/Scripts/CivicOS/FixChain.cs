using System;
using System.Collections;
using System.Collections.Generic;
using NavBharat.Core;
using UnityEngine;

namespace NavBharat.CivicOS
{
    [Serializable]
    public class FixStep
    {
        public string id;
        public string phase;      // DETECT..LEDGER
        public string actor;      // SENSOR | DRONE | BOLLARD | PAVER | NUDGE | QUEUE | VERIFIER
        public string label;
        public float durationSec;
        public string anim;
        public string evidence;
        public string emits;
    }

    [Serializable]
    public class FixResolution
    {
        public string[] requires;
        public string metric;
        public float before;
        public float after;
        public string unit;
    }

    [Serializable]
    public class FixTrigger
    {
        public string kind;         // problem | habit
        public string problemType;
        public string habitType;
    }

    [Serializable]
    public class FixChain
    {
        public string id;
        public string title;
        public FixTrigger trigger;
        public float estimatedSec;
        public FixStep[] steps;
        public FixResolution resolution;

        public string TriggerKey
        {
            get { return trigger == null ? "" : (trigger.problemType ?? trigger.habitType); }
        }
    }

    [Serializable]
    public class FixChainFile
    {
        public int schemaVersion;
        public int chainCount;
        public int stepCount;
        public float totalEstimatedSec;
        public FixChain[] chains;
    }

    /// <summary>
    /// Loads fixchains.json (produced by tools/civic/fixchain_compiler.py) and indexes it by trigger.
    /// The runtime never invents a chain: if the compiler did not emit one, there is nothing to play.
    /// </summary>
    public sealed class FixChainCatalogue : MonoBehaviour
    {
        public bool IsReady { get; private set; }
        public int ChainCount { get; private set; }
        public int StepCount { get; private set; }

        private readonly Dictionary<string, FixChain> _byTrigger = new Dictionary<string, FixChain>();

        private void Awake()
        {
            StartCoroutine(Load());
        }

        private IEnumerator Load()
        {
            string json = null;
            yield return StreamingAssetsReader.ReadAsync("fixchains.json", text => json = text);
            if (string.IsNullOrEmpty(json))
            {
                Debug.LogError("[NavBharat] fixchains.json missing. Run the pipeline.");
                yield break;
            }

            var file = JsonUtility.FromJson<FixChainFile>(json);
            if (file == null || file.chains == null)
            {
                Debug.LogError("[NavBharat] fixchains.json malformed");
                yield break;
            }

            _byTrigger.Clear();
            for (int i = 0; i < file.chains.Length; i++)
            {
                var chain = file.chains[i];
                string key = chain.TriggerKey;
                if (string.IsNullOrEmpty(key)) continue;
                _byTrigger[key] = chain;
            }
            ChainCount = _byTrigger.Count;
            StepCount = file.stepCount;
            IsReady = true;
            Debug.Log(string.Format("[NavBharat] fix chains: {0} chains, {1} steps", ChainCount, StepCount));
        }

        public FixChain ForTrigger(string problemOrHabitType)
        {
            if (string.IsNullOrEmpty(problemOrHabitType)) return null;
            FixChain chain;
            return _byTrigger.TryGetValue(problemOrHabitType, out chain) ? chain : null;
        }

        public IEnumerable<FixChain> All { get { return _byTrigger.Values; } }
    }
}
