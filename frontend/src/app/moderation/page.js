"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import TopNav from "../components/TopNav";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export default function ModerationPage() {
  const router = useRouter();
  const [reports, setReports] = useState([]);
  const [selected, setSelected] = useState(null);
  const [evidence, setEvidence] = useState(null);
  const [history, setHistory] = useState([]);
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [aiReview, setAiReview] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  // Dispute review states
const [disputes, setDisputes] = useState([]);
const [selectedDispute, setSelectedDispute] = useState(null);
const [disputeEvidence, setDisputeEvidence] = useState(null);
const [disputeReason, setDisputeReason] = useState("");
const [disputesLoading, setDisputesLoading] = useState(true);
const [disputeLoading, setDisputeLoading] = useState(false);
const [disputeSubmitting, setDisputeSubmitting] = useState(false);
const [disputeError, setDisputeError] = useState("");
const [disputeMessage, setDisputeMessage] = useState("");
  async function request(path, options = {}) {
    const token = sessionStorage.getItem("access_token");

    if (!token) {
      router.replace("/login");
      throw new Error("Authentication required.");
    }

    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        Authorization: `Bearer ${token}`,
        ...options.headers,
      },
      cache: "no-store",
    });

    if (response.status === 401) {
      router.replace("/login");
      throw new Error("Session expired.");
    }

    if (!response.ok) {
      const data = await response.json();

      throw new Error(
        typeof data.detail === "string"
          ? data.detail
          : "Request failed."
      );
    }

    return response;
  }

  async function loadReports() {
    try {
      const response = await request("/moderation/reports");
      const data = await response.json();
      setReports(data.reports);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadDisputes() {
  setDisputesLoading(true);
  setDisputeError("");

  try {
    const response = await request("/disputes/pending");
    const data = await response.json();

    setDisputes(data.disputes || []);
  } catch (err) {
    setDisputeError(err.message);
  } finally {
    setDisputesLoading(false);
  }
}

async function reviewDispute(dispute) {
  setSelectedDispute(dispute);
  setDisputeEvidence(null);
  setDisputeReason("");
  setDisputeError("");
  setDisputeMessage("");
  setDisputeLoading(true);

  try {
    const response = await request(
      `/disputes/${dispute.id}/evidence`
    );

    const data = await response.json();
    setDisputeEvidence(data.evidence || []);
  } catch (err) {
    setDisputeError(err.message);
  } finally {
    setDisputeLoading(false);
  }
}

async function downloadDisputeEvidence(item) {
  try {
    const response = await request(`/evidence/${item.id}`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = url;
    link.download = item.original_name || "counter-evidence";

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (err) {
    setDisputeError(err.message);
  }
}

async function resolveDispute(decision) {
  if (!selectedDispute || disputeSubmitting) return;

  if (disputeReason.trim().length < 10) {
    alert("Resolution reason must contain at least 10 characters.");
    return;
  }

  if (!window.confirm(`Are you sure you want to ${decision.toLowerCase()} this dispute?`)) {
    return;
  }

  setDisputeSubmitting(true);
  setDisputeError("");
  setDisputeMessage("");

  try {
    await request(
      `/disputes/${selectedDispute.id}/resolve`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          decision,
          reason: disputeReason.trim(),
        }),
      }
    );

    setDisputeMessage(
      `Dispute ${decision.toLowerCase()} successfully.`
    );

    setSelectedDispute(null);
    setDisputeEvidence(null);
    setDisputeReason("");

    await loadDisputes();
    await loadReports();

  } catch (err) {
    setDisputeError(err.message);
  } finally {
    setDisputeSubmitting(false);
  }
}

  useEffect(() => {
  let live = true;

  queueMicrotask(() => {
    if (!live) return;
    loadReports();
    loadDisputes();
  });

  return () => {
    live = false;
  };
}, []);

  async function reviewReport(report) {
    setSelected(report);
    setAiReview(null);
    setAiError("");
    setEvidence(null);
    setHistory([]);
    setReason("");
    setMessage("");
    setError("");
    setReviewLoading(true);

    try {
      const [evidenceResponse, historyResponse] =
        await Promise.all([
          request(`/moderation/reports/${report.id}/evidence`),
          request(`/moderation/reports/${report.id}/history`),
        ]);

      setEvidence(await evidenceResponse.json());
      setHistory(await historyResponse.json());
    } catch (err) {
      setError(err.message);
    } finally {
      setReviewLoading(false);
    }
  }

  async function generateAIReview() {
    if (!selected?.can_moderate || aiLoading || pending || reviewLoading) return;
    if (!window.confirm("Generate an advisory review? The report description, with basic redaction, and evidence/vote counts will be sent to Gemini. Do not proceed if sensitive information remains in the description.")) return;
    setAiLoading(true);
    setAiError("");
    setAiReview(null);

    try {
      const response = await request(
        `/moderation/reports/${selected.id}/ai-review`,
        { method: "POST" }
      );
      setAiReview(await response.json());
    } catch (err) {
      setAiError(err.message);
    } finally {
      setAiLoading(false);
    }
  }

  async function downloadEvidence(item) {
    try {
      const response = await request(`/evidence/${item.id}`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = url;
      link.download = item.original_name || "evidence";

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setError(err.message);
    }
  }

  async function submitDecision(status) {
    if (!selected || pending || aiLoading) return;

    if (reason.trim().length < 10) {
  alert("Please provide a reason of at least 10 characters.");
  return;
  }

    if (!window.confirm(`Mark this report as ${status}?`)) {
      return;
    }

    setPending(true);
    setError("");
    setMessage("");

    try {
      const response = await request(
        `/moderation/reports/${selected.id}/decision`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            new_status: status,
            reason: reason.trim(),
          }),
        }
      );

      const decision = await response.json();

      setHistory((previous) => [
        decision,
        ...previous,
      ]);

      setSelected((previous) => ({
        ...previous,
        status,
        can_moderate: false,
      }));

      setMessage(
        `Report marked as ${status}. Decision recorded successfully.`
      );

      setReason("");
      await loadReports();
    } catch (err) {
      setError(err.message);
    } finally {
      setPending(false);
    }
  }

  function renderEvidence(items) {
    if (!items?.length) {
      return (
        <p className="text-xs text-[#84918a] py-3">
          No registered supporting evidence.
        </p>
      );
    }

    return items.map((item) => (
      <div
        key={item.id}
        className="flex justify-between items-center gap-3 bg-[#f3f5ef] p-3 mt-2"
      >
        <div className="min-w-0">
          <p className="text-xs font-semibold break-all">
            {item.original_name}
          </p>

          <p className="text-[10px] text-[#84918a] mt-1">
            {item.content_type} ·{" "}
            {(item.file_size / 1024).toFixed(1)} KB
          </p>
        </div>

        <button
          onClick={() => downloadEvidence(item)}
          className="text-xs font-semibold text-[#d76b42] hover:underline"
        >
          Download
        </button>
      </div>
    ));
  }

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/moderation" />

      {/* Page introduction */}
      <section className="max-w-7xl mx-auto px-6 md:px-12 pt-14 pb-9">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />

          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            MODERATION DESK / 003
          </p>
        </div>

        <h1 className="text-5xl md:text-7xl font-semibold tracking-[-3px] leading-[1.05]">
          Review with
          <br />
          <span className="text-[#d76b42] italic font-normal">
            responsibility.
          </span>
        </h1>

        <p className="mt-5 max-w-xl text-sm text-[#66766f] leading-7">
          Examine community reports, inspect evidence and
          make accountable verification decisions.
        </p>
      </section>

      <section className="max-w-7xl mx-auto px-6 md:px-12 pb-20">

        {/* Safety notice */}
        <div className="bg-[#e9e8df] border border-[#d9ddd5] p-6 mb-6">
          <p className="text-[10px] tracking-[2px] font-bold text-[#d76b42]">
            MODERATOR ACCESS / TRUST & SAFETY
          </p>

          <p className="text-sm leading-6 mt-2">
            Community votes and reporter trust scores are
            supporting indicators, not proof of fraud.
            Review the available evidence independently
            before making a decision.
          </p>
        </div>


        {/* Dispute and Appeal Review */}
        <div className="bg-white border border-[#e0e3dc] p-6 mb-8">
          <div className="flex justify-between items-center border-b border-[#e9ebe6] pb-5 mb-5">
            <div>
              <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
                SECTION 00 / DISPUTES & APPEALS
              </p>
              <h2 className="text-2xl font-semibold mt-1">
                Dispute review queue
              </h2>
            </div>

            <span className="text-3xl font-semibold">
              {disputes.length}
            </span>
          </div>

          {disputeError && (
            <div className="bg-[#fff1ed] text-[#a65c36] p-3 mb-4 text-sm">
              {disputeError}
            </div>
          )}

          {disputeMessage && (
            <div className="bg-[#edf5ed] text-[#315d3d] p-3 mb-4 text-sm">
              {disputeMessage}
            </div>
          )}

          {disputesLoading ? (
            <p className="text-sm text-[#84918a]">
              Loading disputes...
            </p>
          ) : !disputes.length ? (
            <p className="text-sm text-[#84918a] py-6">
              No pending disputes or appeals.
            </p>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

              {/* Dispute queue */}
              <div className="space-y-3 max-h-[550px] overflow-y-auto pr-2">
                {disputes.map((dispute) => (
                  <button
                    key={dispute.id}
                    onClick={() => reviewDispute(dispute)}
                    disabled={disputeSubmitting || disputeLoading}
                    className={`w-full text-left border p-4 transition-colors ${
                      selectedDispute?.id === dispute.id
                        ? "border-[#173b43] bg-[#f3f5ef]"
                        : "border-[#e0e3dc] hover:bg-[#f3f5ef]"
                    }`}
                  >
                    <div className="flex justify-between items-center">
                      <span className="text-[10px] font-bold text-[#d76b42]">
                        {dispute.dispute_type.toUpperCase()}
                      </span>

                      <span className="text-[10px] text-[#84918a]">
                        PENDING
                      </span>
                    </div>

                    <p className="font-semibold text-sm mt-2">
                      {dispute.scam_type}
                    </p>

                    <p className="text-xs text-[#84918a] mt-1">
                      {dispute.platform}
                    </p>

                    <p className="text-xs mt-3 text-[#66766f]">
                      Previous status: {dispute.previous_report_status}
                    </p>

                    <p className="text-xs mt-1 text-[#66766f]">
                      Counter-evidence: {dispute.evidence_count} file(s)
                    </p>
                  </button>
                ))}
              </div>

              {/* Selected dispute details */}
              <div className="border border-[#e0e3dc] p-5">

                {!selectedDispute ? (
                  <div className="py-16 text-center">
                    <h3 className="text-xl font-semibold">
                      Select a dispute
                    </h3>
                    <p className="text-sm text-[#84918a] mt-2">
                      Select a pending dispute to inspect its details and evidence.
                    </p>
                  </div>
                ) : (
                  <>
                    <p className="text-[10px] tracking-[2px] font-bold text-[#d76b42]">
                      INVESTIGATION / {selectedDispute.dispute_type.toUpperCase()}
                    </p>

                    <h3 className="text-xl font-semibold mt-3">
                      {selectedDispute.scam_type}
                    </h3>

                    <p className="text-xs text-[#84918a] mt-2 break-all">
                      REPORT ID / {selectedDispute.report_id}
                    </p>

                    <div className="bg-[#f3f5ef] p-4 mt-5">
                      <p className="text-xs font-bold">
                        Previous report status
                      </p>
                      <p className="text-sm mt-2">
                        {selectedDispute.previous_report_status}
                      </p>
                    </div>

                    <h4 className="font-semibold text-sm mt-6">
                      Reason for challenge
                    </h4>

                    <p className="text-sm leading-6 mt-2 whitespace-pre-wrap break-words">
                      {selectedDispute.reason}
                    </p>

                    <h4 className="font-semibold text-sm mt-6">
                      Original report description
                    </h4>

                    <p className="text-sm leading-6 mt-2 whitespace-pre-wrap break-words">
                      {selectedDispute.description}
                    </p>

                    <div className="border-t border-[#e9ebe6] mt-6 pt-5">
                      <h4 className="font-semibold text-sm">
                        Counter-evidence
                      </h4>

                      {disputeLoading ? (
                        <p className="text-xs mt-3 text-[#84918a]">
                          Loading evidence...
                        </p>
                      ) : !disputeEvidence?.length ? (
                        <p className="text-xs mt-3 text-[#84918a]">
                          No counter-evidence files available.
                        </p>
                      ) : (
                        disputeEvidence.map((item) => (
                          <div
                            key={item.id}
                            className="flex justify-between items-center gap-3 bg-[#f3f5ef] p-3 mt-3"
                          >
                            <div className="min-w-0">
                              <p className="text-xs font-semibold break-all">
                                {item.original_name}
                              </p>
                              <p className="text-[10px] text-[#84918a] mt-1">
                                {item.content_type} · {(item.file_size / 1024).toFixed(1)} KB
                              </p>
                            </div>

                            <button
                              onClick={() => downloadDisputeEvidence(item)}
                              className="text-xs font-semibold text-[#d76b42] hover:underline"
                            >
                              Download
                            </button>
                          </div>
                        ))
                      )}
                    </div>

                    <div className="border-t border-[#e9ebe6] mt-6 pt-5">
                      <h4 className="font-semibold text-sm">
                        Resolution decision
                      </h4>

                      {selectedDispute.can_resolve ? (
                        <>
                          <textarea
                            value={disputeReason}
                            onChange={(e) => setDisputeReason(e.target.value)}
                            disabled={disputeSubmitting || disputeLoading}
                            maxLength={2000}
                            rows={4}
                            placeholder="Explain your decision (minimum 10 characters)..."
                            className="w-full border border-[#dce1da] bg-[#fafbf8] p-3 text-sm mt-4 outline-none focus:border-[#d76b42]"
                          />

                          <p className="text-[10px] text-[#84918a] mt-2">
                            Resolution reason required · 10–2000 characters
                          </p>

                          <div className="grid grid-cols-2 gap-3 mt-5">
                            <button
                              disabled={disputeSubmitting || disputeLoading || disputeEvidence === null}
                              onClick={() => resolveDispute("Accepted")}
                              className="bg-[#173b43] text-white p-3 text-sm font-semibold disabled:opacity-50"
                            >
                              Accept challenge
                            </button>

                            <button
                              disabled={disputeSubmitting || disputeLoading || disputeEvidence === null}
                              onClick={() => resolveDispute("Rejected")}
                              className="bg-[#faf4ec] border border-[#d76b42] text-[#a65c36] p-3 text-sm font-semibold disabled:opacity-50"
                            >
                              Reject challenge
                            </button>
                          </div>
                        </>
                      ) : (
                        <p className="text-xs text-[#a65c36] mt-3">
                          You cannot resolve a dispute involving your own account.
                        </p>
                      )}
                    </div>
                  </>
                )}
              </div>
            </div>
          )}
        </div>


        {error && (
          <div className="bg-[#fff1ed] border border-[#e6c5b8] text-[#a65c36] p-4 mb-5 text-sm">
            {error}
          </div>
        )}

        {message && (
          <div className="bg-[#edf5ed] border border-[#c8ddca] text-[#315d3d] p-4 mb-5 text-sm">
            {message}
          </div>
        )}

        {loading ? (
          <p className="text-sm">Loading review queue...</p>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.6fr] gap-6">

            {/* Pending reports */}
            <aside className="bg-white border border-[#e0e3dc] p-6 self-start">
              <div className="flex justify-between items-center border-b border-[#e9ebe6] pb-5 mb-5">
                <div>
                  <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
                    SECTION 01
                  </p>

                  <h2 className="text-2xl font-semibold mt-1">
                    Review queue
                  </h2>
                </div>

                <span className="text-3xl font-semibold">
                  {reports.length}
                </span>
              </div>

              {!reports.length && (
                <p className="text-sm text-[#84918a]">
                  No pending reports available.
                </p>
              )}

              <div className="space-y-3 max-h-[650px] overflow-y-auto pr-2">
                {reports.map((report) => (
                  <button
                    key={report.id}
                    disabled={pending || reviewLoading || aiLoading}
                    onClick={() => reviewReport(report)}
                    className={`w-full text-left border p-4 transition-colors ${
                      selected?.id === report.id
                        ? "border-[#173b43] bg-[#f3f5ef]"
                        : "border-[#e0e3dc] hover:bg-[#f3f5ef]"
                    }`}
                  >
                    <p className="text-[10px] font-bold text-[#d76b42]">
                      {report.status.toUpperCase()}
                    </p>

                    <p className="font-semibold text-sm mt-2">
                      {report.scam_type}
                    </p>

                    <p className="text-xs text-[#84918a] mt-2">
                      {report.platform}
                    </p>

                    <p className="text-xs text-[#66766f] mt-3">
                      Evidence: {report.evidence_count}
                      {" · "}
                      Votes:{" "}
                      {report.credible_votes + report.suspicious_votes}
                    </p>
                  </button>
                ))}
              </div>
            </aside>

            {/* Investigation workspace */}
            <article className="bg-white border border-[#e0e3dc] p-6 md:p-8">
              {!selected ? (
                <div className="py-20 text-center">
                  <h2 className="text-2xl font-semibold">
                    Select a report
                  </h2>

                  <p className="text-sm text-[#84918a] mt-3">
                    Choose an incident from the review queue
                    to begin your investigation.
                  </p>
                </div>
              ) : (
                <>
                  <div className="border-b border-[#e9ebe6] pb-5 mb-6">
                    <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
                      SECTION 02 / INVESTIGATION
                    </p>

                    <h2 className="text-3xl font-semibold mt-3">
                      {selected.scam_type}
                    </h2>

                    <p className="text-xs text-[#84918a] mt-3 break-all">
                      REPORT ID / {selected.id}
                    </p>

                    <span className="inline-block mt-3 bg-[#f3f5ef] text-xs font-semibold px-3 py-2">
                      {selected.status.toUpperCase()}
                    </span>
                  </div>

                  <p className="text-xs text-[#84918a]">
                    PLATFORM / {selected.platform}
                  </p>

                  <p className="text-sm leading-7 mt-4 whitespace-pre-wrap break-words">
                    {selected.description}
                  </p>

                  {selected.suspicious_identifier && (
                    <p className="text-xs mt-4 break-all">
                      Identifier: {selected.suspicious_identifier}
                    </p>
                  )}

                  {selected.amount_bdt != null && (
                    <p className="text-sm font-semibold mt-3">
                      Reported loss: ৳
                      {selected.amount_bdt.toLocaleString()}
                    </p>
                  )}

                  {/* Trust and voting indicators */}
                  <div className="grid grid-cols-3 gap-3 my-6">
                    {[
                      [
                        "Reporter trust",
                        selected.reporter_trust?.trust_score ?? "N/A",
                      ],
                      ["Credible", selected.credible_votes],
                      ["Suspicious", selected.suspicious_votes],
                    ].map(([label, value]) => (
                      <div
                        key={label}
                        className="bg-[#f3f5ef] p-4"
                      >
                        <p className="text-[10px] text-[#84918a]">
                          {label}
                        </p>

                        <p className="text-2xl font-semibold mt-2">
                          {value}
                        </p>
                      </div>
                    ))}
                  </div>

                  {/* Evidence review */}
                  <div className="border-t border-[#e9ebe6] pt-6">
                    <h3 className="text-xl font-semibold">
                      Report evidence
                    </h3>

                    {reviewLoading ? (
                      <p className="text-xs mt-4">
                        Loading evidence...
                      </p>
                    ) : evidence ? (
                      <>
                        {renderEvidence(evidence.report_evidence)}

                        <h3 className="text-xl font-semibold mt-8">
                          Community voting evidence
                        </h3>

                        {!evidence.community_votes.length && (
                          <p className="text-xs text-[#84918a] mt-3">
                            No community votes submitted.
                          </p>
                        )}

                        {evidence.community_votes.map((vote) => (
                          <div
                            key={vote.vote_id}
                            className="border border-[#e0e3dc] p-4 mt-3"
                          >
                            <p className="text-xs font-bold text-[#d76b42]">
                              {vote.vote_type.toUpperCase()}
                            </p>

                            {renderEvidence(vote.evidence)}
                          </div>
                        ))}
                      </>
                    ) : (
                      <p className="text-xs text-[#a65c36] mt-3">
                        Evidence could not be loaded.
                      </p>
                    )}
                  </div>

                  {/* AI-assisted review */}
                  <div className="border-t border-[#e9ebe6] mt-8 pt-6">
                    <h3 className="text-xl font-semibold">AI-assisted review</h3>
                    <p className="text-xs text-[#66766f] leading-6 mt-2">
                      Summarizes report text and flags possible concerns. Evidence
                      attachments are not inspected by AI. Findings are advisory,
                      not proof of fraud or false reporting.
                    </p>
                    <button
                      onClick={generateAIReview}
                      disabled={!selected.can_moderate || aiLoading || pending || reviewLoading}
                      className="mt-4 bg-[#173b43] text-white px-5 py-3 text-sm font-semibold hover:bg-[#24545b] disabled:opacity-50"
                    >
                      {aiLoading ? "Generating review..." : aiReview ? "Regenerate AI review" : "Generate AI review"}
                    </button>
                    {aiLoading && <p role="status" className="text-xs mt-3 text-[#66766f]">Analyzing report and checking reporting patterns...</p>}
                    {aiError && <p role="alert" className="text-sm mt-3 text-[#a65c36]">{aiError}</p>}
                    {aiReview && (
                      <div className="bg-[#f3f5ef] border border-[#e0e3dc] p-4 mt-4 space-y-4 break-words" aria-live="polite">
                        <p className="text-[10px] font-bold tracking-[2px] text-[#d76b42]">
                          METHOD / {aiReview.ai_review.method}
                        </p>
                        <div>
                          <h4 className="text-sm font-semibold">Report summary</h4>
                          <p className="text-sm leading-6 mt-2 whitespace-pre-wrap">{aiReview.ai_review.summary}</p>
                        </div>
                        {[
                          ["Potential contradictions", aiReview.ai_review.contradictions],
                          ["Review concerns", aiReview.ai_review.concerns],
                          ["Suspicious reporting patterns", aiReview.pattern_detection.flags],
                        ].map(([label, items]) => (
                          <div key={label}>
                            <h4 className="text-sm font-semibold">{label}</h4>
                            {items?.length ? (
                              <ul className="list-disc pl-5 text-sm leading-6 mt-2">
                                {items.map((item, index) => <li key={index}>{item}</li>)}
                              </ul>
                            ) : <p className="text-xs text-[#66766f] mt-2">None flagged. This does not establish credibility.</p>}
                          </div>
                        ))}
                        <div>
                          <h4 className="text-sm font-semibold">Similar reports</h4>
                          {aiReview.pattern_detection.duplicate_reports?.length ? (
                            <ul className="text-xs mt-2 space-y-2">
                              {aiReview.pattern_detection.duplicate_reports.map((item) => (
                                <li key={item.report_id} className="break-all">{item.report_id} · {item.similarity}% similarity</li>
                              ))}
                            </ul>
                          ) : <p className="text-xs text-[#66766f] mt-2">No similar reports flagged.</p>}
                        </div>
                        <p className="text-sm">Reports sharing identifier in 24-hour window: {aiReview.pattern_detection.burst_count}</p>
                        <p className="text-xs text-[#a65c36] leading-5">{aiReview.disclaimer}</p>
                      </div>
                    )}
                  </div>

                  {/* Moderation decision */}
                  <div className="border-t border-[#e9ebe6] mt-8 pt-6">
                    <h3 className="text-xl font-semibold">
                      Moderation decision
                    </h3>

                    {selected.can_moderate ? (
                      <>
                        <textarea
                          value={reason}
                          onChange={(e) => setReason(e.target.value)}
                          maxLength={2000}
                          disabled={pending || reviewLoading || aiLoading}
                          rows={4}
                          placeholder="Explain the evidence and justification behind your decision..."
                          className="w-full border border-[#dce1da] bg-[#fafbf8] p-4 text-sm mt-4 outline-none focus:border-[#d76b42]"
                        />

                        <p className="text-[10px] text-[#84918a] mt-2">
                          Decision reason required · 10–2000 characters
                        </p>

                        <div className="grid grid-cols-2 gap-3 mt-5">
                          <button
                            disabled={pending || reviewLoading || aiLoading || !evidence}
                            onClick={() => submitDecision("Verified")}
                            className="bg-[#173b43] text-white p-4 text-sm font-semibold hover:bg-[#24545b] disabled:opacity-50"
                          >
                            Verify report
                          </button>

                          <button
                            disabled={pending || reviewLoading || aiLoading || !evidence}
                            onClick={() => submitDecision("Dismissed")}
                            className="bg-[#faf4ec] border border-[#d76b42] text-[#a65c36] p-4 text-sm font-semibold disabled:opacity-50"
                          >
                            Dismiss report
                          </button>
                        </div>
                      </>
                    ) : (
                      <p className="text-xs text-[#84918a] mt-4">
                        This report has already been reviewed or
                        you are not eligible to moderate it.
                      </p>
                    )}
                  </div>

                  {/* Audit history */}
                  <div className="border-t border-[#e9ebe6] mt-8 pt-6">
                    <h3 className="text-xl font-semibold">
                      Moderation history
                    </h3>

                    {!history.length && (
                      <p className="text-xs text-[#84918a] mt-3">
                        No previous decisions recorded.
                      </p>
                    )}

                    {history.map((decision) => (
                      <div
                        key={decision.id}
                        className="bg-[#f3f5ef] p-4 mt-3"
                      >
                        <p className="text-sm font-semibold">
                          {decision.previous_status} →{" "}
                          {decision.new_status}
                        </p>

                        <p className="text-xs leading-6 mt-2 break-words">
                          {decision.reason}
                        </p>

                        <p className="text-[10px] text-[#84918a] mt-2">
                          {new Date(decision.created_at).toLocaleString()}
                        </p>

                        <p className="text-[10px] text-[#84918a] mt-1 break-all">
                          Moderator: {decision.moderator_id}
                        </p>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </article>
          </div>
        )}

        <div className="px-2 py-6 text-[10px] tracking-[2px] text-[#9aa49b] flex justify-between">
          <span>FRAUD LENS BD</span>
          <span>MODERATION / 003</span>
        </div>
      </section>
    </main>
  );
}
