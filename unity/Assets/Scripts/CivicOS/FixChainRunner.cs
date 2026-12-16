using System.Collections;
using System.Globalization;
using NavBharat.Core;
using NavBharat.Telemetry;
using NavBharat.Simulation;
using UnityEngine;

namespace NavBharat.CivicOS
{
    /// <summary>
    /// Executes one fix chain against one problem, step by step, in 3D.
    ///
    /// The important part is the VERIFY phase: the chain only closes if the verification measurement
    /// passes. A failed verify re-runs the ACT step once and then escalates, leaving the problem
    /// unresolved and the ledger entry marked unverified. The simulation is allowed to fail a fix.
    /// </summary>
    public sealed class FixChainRunner : MonoBehaviour
    {
        private TelemetryWriter _telemetry;
        private FixChainCatalogue _catalogue;
        private FixLedger _ledger;

        public void Initialise(TelemetryWriter telemetry, FixChainCatalogue catalogue)
        {
            _telemetry = telemetry;
            _catalogue = catalogue;
            _ledger = GetComponent<FixLedger>();
            if (_ledger == null) _ledger = gameObject.AddComponent<FixLedger>();
        }

        public IEnumerator Run(FixChain chain, ProblemInstance problem)
        {
            if (chain == null || problem == null) yield break;

            var rng = new DeterministicRandom(problem.ProblemId.GetHashCode(), "verify");
            var context = new FixContext { Problem = problem, Chain = chain, Anchor = problem.transform };

            _telemetry.Write("fix.start",
                "\"chainId\":\"" + chain.id + "\",\"problemId\":\"" + problem.ProblemId +
                "\",\"problemType\":\"" + problem.ProblemType + "\",\"districtId\":\"" +
                problem.DistrictId + "\"");

            for (int i = 0; i < chain.steps.Length; i++)
            {
                var step = chain.steps[i];
                if (step.phase == "VERIFY") continue;      // verification is handled below

                var actor = FixActorFactory.Get(step.actor);
                yield return actor.Run(step, context);

                problem.AppendStep(step.phase + ": " + step.label);
                _telemetry.Write("fix.step",
                    "\"chainId\":\"" + chain.id + "\",\"stepId\":\"" + step.id +
                    "\",\"problemId\":\"" + problem.ProblemId + "\",\"phase\":\"" + step.phase +
                    "\",\"actor\":\"" + step.actor + "\",\"districtId\":\"" + problem.DistrictId +
                    "\",\"metric\":\"" + (step.evidence ?? "") + "\"");
            }

            // ---- verification loop
            FixStep verifyStep = null;
            for (int i = 0; i < chain.steps.Length; i++)
            {
                if (chain.steps[i].phase == "VERIFY") { verifyStep = chain.steps[i]; break; }
            }

            bool passed = false;
            int attempts = 0;
            while (!passed && attempts < 2)
            {
                attempts++;
                if (verifyStep != null)
                {
                    var verifier = FixActorFactory.Get(verifyStep.actor);
                    yield return verifier.Run(verifyStep, context);
                }

                passed = rng.Chance(0.90f);
                _telemetry.Write("fix.verify",
                    "\"chainId\":\"" + chain.id + "\",\"problemId\":\"" + problem.ProblemId +
                    "\",\"metric\":\"" + chain.resolution.metric + "\",\"passed\":" +
                    (passed ? "true" : "false") + ",\"attempt\":" + attempts);

                if (!passed && attempts < 2)
                {
                    // one retry: re-run the ACT step, which is what a real crew would do
                    for (int i = 0; i < chain.steps.Length; i++)
                    {
                        if (chain.steps[i].phase != "ACT") continue;
                        yield return FixActorFactory.Get(chain.steps[i].actor).Run(chain.steps[i], context);
                        problem.AppendStep("RETRY: " + chain.steps[i].label);
                        break;
                    }
                }
            }

            if (passed)
            {
                float after = chain.resolution.after;
                problem.MarkResolved(after);
                problem.AppendStep("RESOLVED: " + chain.resolution.metric + " " +
                                   chain.resolution.before + " -> " + after);
            }
            else
            {
                problem.AppendStep("ESCALATED: verification failed twice, crew dispatched");
            }

            var entry = new FixLedgerEntry
            {
                chainId = chain.id,
                problemId = problem.ProblemId,
                problemType = problem.ProblemType,
                districtId = problem.DistrictId,
                metric = chain.resolution.metric,
                before = chain.resolution.before,
                after = passed ? chain.resolution.after : chain.resolution.before,
                verified = passed,
                verifyAttempts = attempts,
                wallClock = System.DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ"),
                simTime = Time.time,
            };
            if (_ledger != null) _ledger.Append(entry);

            _telemetry.Write("fix.complete",
                "\"chainId\":\"" + chain.id + "\",\"problemId\":\"" + problem.ProblemId +
                "\",\"districtId\":\"" + problem.DistrictId + "\",\"metric\":\"" +
                chain.resolution.metric + "\",\"before\":" + chain.resolution.before.ToString("0.###", CultureInfo.InvariantCulture) +
                ",\"after\":" + entry.after.ToString("0.###", CultureInfo.InvariantCulture) + ",\"verified\":" +
                (passed ? "true" : "false") + ",\"attempts\":" + attempts);
        }
    }
}
