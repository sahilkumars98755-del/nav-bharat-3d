using System;
using System.Collections.Generic;
using System.IO;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace NavBharat.Telemetry
{
    /// <summary>
    /// Append-only JSONL telemetry. This is the ONLY channel out of the simulation, and it is
    /// one-way: the app writes, an external read-only process may read a copy. Nothing in this
    /// project reads the file back, and nothing reads anything such a process produces.
    ///
    /// Location: Application.persistentDataPath/telemetry.jsonl
    ///   Android: /sdcard/Android/data/&lt;package&gt;/files/telemetry.jsonl
    ///   Editor/desktop: ~/.config/unity3d/&lt;company&gt;/&lt;product&gt;/telemetry.jsonl
    /// </summary>
    public sealed class TelemetryWriter : MonoBehaviour
    {
        public string FilePath { get; private set; }
        public int LinesWritten { get; private set; }
        public bool Enabled = true;

        private StreamWriter _writer;
        private readonly object _gate = new object();
        private float _startTime;

        private void Awake()
        {
            _startTime = Time.realtimeSinceStartup;
            FilePath = Path.Combine(Application.persistentDataPath, "telemetry.jsonl");
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(FilePath) ?? ".");
                _writer = new StreamWriter(FilePath, true, new UTF8Encoding(false)) { AutoFlush = true };
                Debug.Log("[NavBharat] telemetry -> " + FilePath);
            }
            catch (Exception ex)
            {
                Debug.LogWarning("[NavBharat] telemetry disabled: " + ex.Message);
                Enabled = false;
            }
        }

        /// <summary>Write one event. `fieldsJson` is a JSON object body without braces, e.g.
        /// "\"districtId\":\"state.kerala\",\"severity\":0.7".</summary>
        public void Write(string kind, string fieldsJson = "")
        {
            if (!Enabled || _writer == null) return;
            double t = Time.realtimeSinceStartup - _startTime;
            var sb = new StringBuilder(160);
            sb.Append("{\"t\":").Append(t.ToString("0.000", CultureInfo.InvariantCulture));
            sb.Append(",\"kind\":\"").Append(Escape(kind)).Append('"');
            if (!string.IsNullOrEmpty(fieldsJson))
            {
                sb.Append(',').Append(fieldsJson);
            }
            sb.Append(",\"wallClock\":\"").Append(DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ"))
              .Append("\"}");

            lock (_gate)
            {
                try
                {
                    _writer.WriteLine(sb.ToString());
                    LinesWritten++;
                }
                catch (Exception ex)
                {
                    Debug.LogWarning("[NavBharat] telemetry write failed: " + ex.Message);
                    Enabled = false;
                }
            }
        }

        public static string Escape(string value)
        {
            if (string.IsNullOrEmpty(value)) return "";
            var sb = new StringBuilder(value.Length + 8);
            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 32) sb.Append(' ');
                        else sb.Append(c);
                        break;
                }
            }
            return sb.ToString();
        }

        public void Flush()
        {
            lock (_gate)
            {
                if (_writer != null) _writer.Flush();
            }
        }

        private void OnApplicationPause(bool paused) { if (paused) Flush(); }

        private void OnDestroy()
        {
            lock (_gate)
            {
                if (_writer != null)
                {
                    _writer.Flush();
                    _writer.Dispose();
                    _writer = null;
                }
            }
        }
    }
}
