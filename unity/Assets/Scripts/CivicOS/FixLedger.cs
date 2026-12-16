using System;
using System.Collections.Generic;
using UnityEngine;

namespace NavBharat.CivicOS
{
    [Serializable]
    public class FixLedgerEntry
    {
        public string chainId;
        public string problemId;
        public string problemType;
        public string districtId;
        public string metric;
        public float before;
        public float after;
        public bool verified;
        public int verifyAttempts;
        public string wallClock;
        public float simTime;

        public float Delta { get { return after - before; } }

        public string Describe()
        {
            return string.Format("{0}  {1}: {2:0.##} -> {3:0.##}  ({4})",
                                 problemType, metric, before, after, verified ? "verified" : "UNVERIFIED");
        }
    }

    /// <summary>
    /// Append-only record of every fix the Civic OS claims to have made. The HUD's before/after
    /// panel reads this, and it is what makes the claim auditable rather than narrated.
    /// </summary>
    public sealed class FixLedger : MonoBehaviour
    {
        public static FixLedger Instance { get; private set; }

        private readonly List<FixLedgerEntry> _entries = new List<FixLedgerEntry>(512);
        public event Action<FixLedgerEntry> Appended;

        public IReadOnlyList<FixLedgerEntry> Entries { get { return _entries; } }
        public int Count { get { return _entries.Count; } }

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(this);
                return;
            }
            Instance = this;
        }

        public void Append(FixLedgerEntry entry)
        {
            _entries.Add(entry);
            if (Appended != null) Appended(entry);
        }

        public int VerifiedCount
        {
            get
            {
                int n = 0;
                for (int i = 0; i < _entries.Count; i++) if (_entries[i].verified) n++;
                return n;
            }
        }

        public IReadOnlyList<FixLedgerEntry> Recent(int count)
        {
            int start = Mathf.Max(0, _entries.Count - count);
            return _entries.GetRange(start, _entries.Count - start);
        }
    }
}
