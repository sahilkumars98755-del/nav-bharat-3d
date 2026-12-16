using System;
using System.Collections;
using System.Collections.Generic;
using NavBharat.Core;
using UnityEngine;

namespace NavBharat.Law
{
    [Serializable]
    public class LawMechanism
    {
        public string chain;
        public float nudgeStrength;
        public float responseSlaSec;
        public int penaltyTier;
    }

    [Serializable]
    public class LawArticle
    {
        public string id;
        public string title;
        public string guarantee;
        public string duty;
        public string note;
        public LawMechanism mechanism;
    }

    [Serializable]
    public class LawDuty
    {
        public string id;
        public string title;
        public string habit;
    }

    [Serializable]
    public class LawFile
    {
        public int schemaVersion;
        public bool fictional;
        public string notice;
        public LawArticle[] articles;
        public LawDuty[] duties;
    }

    /// <summary>
    /// The in-game civic charter. THIS IS FICTION: invented mechanics for a simulation whose world
    /// has no parties and no officeholders. It is not law, not a draft constitution and not a claim
    /// about India. See docs/ARCHITECTURE.md section 9 before changing anything here.
    ///
    /// Mechanically it only tunes numbers the sim already understands: how hard the nudge pushes,
    /// how fast a response is expected, and which penalty tier a repeat habit reaches.
    /// </summary>
    public sealed class GovernanceModel : MonoBehaviour
    {
        public bool IsReady { get; private set; }
        public bool IsFictional { get { return _fictional; } }

        private readonly Dictionary<string, LawArticle> _byChain = new Dictionary<string, LawArticle>();
        private readonly Dictionary<string, LawArticle> _byDuty = new Dictionary<string, LawArticle>();
        private bool _fictional = true;

        public void Initialise()
        {
            StartCoroutine(Load());
        }

        private IEnumerator Load()
        {
            string json = null;
            yield return StreamingAssetsReader.ReadAsync("law_registry.json", text => json = text);
            if (string.IsNullOrEmpty(json))
            {
                Debug.LogWarning("[NavBharat] law_registry.json missing; using neutral defaults");
                IsReady = true;
                yield break;
            }

            var file = JsonUtility.FromJson<LawFile>(json);
            if (file == null || file.articles == null)
            {
                Debug.LogWarning("[NavBharat] law_registry.json malformed; using defaults");
                IsReady = true;
                yield break;
            }

            _fictional = file.fictional;
            for (int i = 0; i < file.articles.Length; i++)
            {
                var article = file.articles[i];
                if (article.mechanism != null && !string.IsNullOrEmpty(article.mechanism.chain))
                {
                    _byChain[article.mechanism.chain] = article;
                }
                if (!string.IsNullOrEmpty(article.duty)) _byDuty[article.duty] = article;
            }
            IsReady = true;
            Debug.Log(string.Format("[NavBharat] charter: {0} articles (fictional={1})",
                                    file.articles.Length, _fictional));
        }

        public LawArticle ArticleForChain(string chainId)
        {
            LawArticle article;
            return _byChain.TryGetValue(chainId, out article) ? article : null;
        }

        public float NudgeStrength(string chainId)
        {
            var article = ArticleForChain(chainId);
            return article != null && article.mechanism != null ? article.mechanism.nudgeStrength : 0.6f;
        }

        public float ResponseSlaSec(string chainId)
        {
            var article = ArticleForChain(chainId);
            return article != null && article.mechanism != null ? article.mechanism.responseSlaSec : 600f;
        }

        public int PenaltyTier(string chainId)
        {
            var article = ArticleForChain(chainId);
            return article != null && article.mechanism != null ? article.mechanism.penaltyTier : 0;
        }

        public string GuaranteeFor(string chainId)
        {
            var article = ArticleForChain(chainId);
            return article != null ? article.guarantee : "";
        }
    }
}
