using System;
using System.Collections;
using System.Collections.Generic;
using NavBharat.Core;
using UnityEngine;

namespace NavBharat.News
{
    [Serializable]
    public class ProblemEventSource
    {
        public string name;
        public string url;
        public string title;
    }

    [Serializable]
    public class ProblemEvent
    {
        public string eventId;
        public string problemType;
        public string stateId;
        public string districtId;
        public double lat;
        public double lon;
        public float severity;
        public float confidence;
        public string observedAt;
        public ProblemEventSource source;
        public bool historical;
        public bool synthetic;          // true for seed-corpus demo events
        public string[] evidence;
        public int seed;
    }

    /// <summary>
    /// Loads problem_events.jsonl: real, classified Indian civic problems (live and historical),
    /// each pinned to a district and a coordinate. These seed the 3D world, so the simulation is
    /// anchored to things that were actually reported rather than to invented disasters.
    /// </summary>
    public sealed class NewsEventLoader : MonoBehaviour
    {
        public bool IsReady { get; private set; }
        public int Count { get { return _events.Count; } }

        private readonly List<ProblemEvent> _events = new List<ProblemEvent>();
        private readonly Dictionary<string, List<ProblemEvent>> _byDistrict =
            new Dictionary<string, List<ProblemEvent>>();
        private readonly Dictionary<string, List<ProblemEvent>> _byState =
            new Dictionary<string, List<ProblemEvent>>();

        public void Initialise()
        {
            StartCoroutine(Load());
        }

        private IEnumerator Load()
        {
            // Two sources, merged: real classified news, then the synthetic seed corpus that keeps the
            // world populated when the news day is thin. Seeded events carry synthetic = true.
            int bad = 0;
            string[] files = { "problem_events.jsonl", "problem_events_seed.jsonl" };
            for (int f = 0; f < files.Length; f++)
            {
                string json = null;
                yield return StreamingAssetsReader.ReadAsync(files[f], text => json = text);
                if (string.IsNullOrEmpty(json)) continue;
                ParseInto(json, ref bad);
            }

            IsReady = true;
            Debug.Log(string.Format("[NavBharat] news events: {0} loaded, {1} districts covered, {2} bad lines",
                                    _events.Count, _byDistrict.Count, bad));
        }

        private void ParseInto(string json, ref int bad)
        {
            string[] lines = json.Split('\n');
            for (int i = 0; i < lines.Length; i++)
            {
                string line = lines[i].Trim();
                if (line.Length == 0) continue;
                try
                {
                    var ev = JsonUtility.FromJson<ProblemEvent>(line);
                    if (ev == null || string.IsNullOrEmpty(ev.eventId)) { bad++; continue; }
                    _events.Add(ev);

                    if (!string.IsNullOrEmpty(ev.districtId))
                    {
                        if (!_byDistrict.ContainsKey(ev.districtId))
                            _byDistrict[ev.districtId] = new List<ProblemEvent>();
                        _byDistrict[ev.districtId].Add(ev);
                    }
                    if (!string.IsNullOrEmpty(ev.stateId))
                    {
                        if (!_byState.ContainsKey(ev.stateId))
                            _byState[ev.stateId] = new List<ProblemEvent>();
                        _byState[ev.stateId].Add(ev);
                    }
                }
                catch (Exception)
                {
                    bad++;
                }
            }

        }

        public List<ProblemEvent> ForDistrict(string districtId)
        {
            List<ProblemEvent> list;
            return _byDistrict.TryGetValue(districtId, out list) ? list : new List<ProblemEvent>();
        }

        public List<ProblemEvent> ForState(string stateId)
        {
            List<ProblemEvent> list;
            return _byState.TryGetValue(stateId, out list) ? list : new List<ProblemEvent>();
        }

        public IReadOnlyList<ProblemEvent> All { get { return _events; } }
    }
}
