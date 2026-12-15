
"use client";

import { useEffect, useState } from "react";
import TopNav from "../components/TopNav";
import DisputeForm from "../components/DisputeForm";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export default function CommunityPage() {
  const [reports, setReports] = useState([]);
  const [votes, setVotes] = useState({});
  const [messages, setMessages] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(null);
  const [evidence, setEvidence] = useState({});
  const [evidenceLoading, setEvidenceLoading] = useState({});
  const [voteFiles, setVoteFiles] = useState({});
  const [activeDispute, setActiveDispute] = useState(null);
  function handleDisputeSuccess(reportId) {
  setReports((previous) =>
    previous.map((report) =>
      report.id === reportId
        ? { ...report, status: "Disputed" }
        : report
    )
  );

  setActiveDispute(null);

  alert("Your dispute has been submitted for moderator review.");
}
  async function loadVotes(reportId) {
    const response = await fetch(
      `${API}/reports/${reportId}/votes`
    );

    if (!response.ok) return;

    const data = await response.json();

    setVotes((previous) => ({
      ...previous,
      [reportId]: data,
    }));
  }

  useEffect(() => {
    async function loadReports() {
      try {
        const response = await fetch(`${API}/reports`);

        if (!response.ok) {
          throw new Error("Could not load reports.");
        }

        const data = await response.json();

        setReports(data.reports);

        await Promise.all(
          data.reports.map((report) => loadVotes(report.id))
        );
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadReports();
  }, []);

  async function loadEvidence(reportId) {
  const token = sessionStorage.getItem("access_token");

  if (!token) {
    window.location.href = "/login";
    return;
  }

  setEvidenceLoading((previous) => ({
    ...previous,
    [reportId]: true,
  }));

  try {
    const response = await fetch(
      `${API}/reports/${reportId}/evidence`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
        cache: "no-store",
      }
    );

    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Could not load evidence.");
    }

    setEvidence((previous) => ({
      ...previous,
      [reportId]: data.evidence,
    }));
  } catch (err) {
    alert(err.message);
  } finally {
    setEvidenceLoading((previous) => ({
      ...previous,
      [reportId]: false,
    }));
  }
}

async function downloadEvidence(reportId, evidenceId) {
  const token = sessionStorage.getItem("access_token");

  if (!token) {
    window.location.href = "/login";
    return;
  }

  try {
    const response = await fetch(
      `${API}/reports/${reportId}/evidence/${evidenceId}`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
        cache: "no-store",
      }
    );

    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }

    if (!response.ok) {
      throw new Error("Evidence is unavailable or access is denied.");
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    const extensions = {
      "image/png": ".png",
      "image/jpeg": ".jpg",
      "application/pdf": ".pdf",
    };

    const link = document.createElement("a");
    link.href = url;
    link.download =
      `evidence-${evidenceId}${extensions[blob.type] || ""}`;

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (err) {
    alert(err.message);
  }
}

  async function submitVote(reportId, voteType) {
  const token = sessionStorage.getItem("access_token");

  if (!token) {
    window.location.href = "/login";
    return;
  }

  const selectedFiles = voteFiles[reportId] || [];

  if (selectedFiles.length === 0) {
    setMessages((previous) => ({
      ...previous,
      [reportId]: {
        text: "Please attach supporting evidence before voting.",
        success: false,
      },
    }));
    return;
  }

  setPending(reportId);
  setMessages((previous) => ({
  ...previous,
  [reportId]: null,
}));

  try {
    const uploadedFiles = [];

    // Upload supporting evidence
    for (const file of selectedFiles) {
      const uploadData = new FormData();
      uploadData.append("file", file);

      const uploadResponse = await fetch(
        `${API}/evidence/upload`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
          body: uploadData,
        }
      );

      if (uploadResponse.status === 401) {
        window.location.href = "/login";
        return;
      }

      const uploadResult = await uploadResponse.json();

      if (!uploadResponse.ok) {
        throw new Error(
          uploadResult.detail || "Evidence upload failed."
        );
      }

      uploadedFiles.push(uploadResult.filename);
    }

    // Submit evidence-backed vote
    const response = await fetch(
      `${API}/reports/${reportId}/vote`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          vote_type: voteType,
          evidence_files: uploadedFiles,
        }),
      }
    );

    const data = await response.json();

    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }

    if (!response.ok) {
      throw new Error(
        typeof data.detail === "string"
          ? data.detail
          : "Voting failed."
      );
    }

    setMessages((previous) => ({
      ...previous,
      [reportId]: {
        text: "Your evidence-backed vote has been recorded.",
        success: true,
      },
    }));

    setVoteFiles((previous) => ({
      ...previous,
      [reportId]: [],
    }));

    await loadVotes(reportId);

  } catch (err) {
    setMessages((previous) => ({
      ...previous,
      [reportId]: {
        text: err.message,
        success: false,
      },
    }));
  } finally {
    setPending(null);
  }
}


  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/community" />

      {/* Page introduction */}
      <section className="max-w-5xl mx-auto px-6 md:px-12 pt-14 pb-9">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />
          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            COMMUNITY VERIFICATION / 002
          </p>
        </div>

        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
          <div>
            <h1 className="text-5xl md:text-7xl font-semibold tracking-[-3px] leading-[1.05]">
              Every voice
              <br />
              <span className="text-[#d76b42] italic font-normal">
                builds trust.
              </span>
            </h1>

            <p className="mt-5 max-w-xl text-[#66766f] leading-7 text-sm">
              Review reported incidents and help build a
              safer, more accountable digital community.
            </p>
          </div>

          <div className="md:text-right pb-2">
            <p className="text-xs tracking-widest text-[#87948b]">
              COMMUNITY INCIDENTS
            </p>
            <p className="text-3xl font-semibold mt-1">
              {loading ? "—" : reports.length}
            </p>
          </div>
        </div>
      </section>

      <section className="max-w-5xl mx-auto px-6 md:px-12 pb-20">

        {/* Trust and safety notice */}
        <div className="bg-[#e9e8df] border border-[#d9ddd5] p-6 mb-8">
          <p className="text-[10px] tracking-[2px] font-bold text-[#d76b42]">
            IMPORTANT / TRUST & SAFETY
          </p>

          <h2 className="text-xl font-semibold mt-2">
            A report isn&apos;t a verdict.
          </h2>

          <p className="text-xs text-[#69776e] leading-6 mt-2">
            Community votes reflect the credibility of
            a report. They do not establish guilt or
            replace moderator verification.
          </p>
        </div>

        {loading && (
          <p className="text-sm text-[#66766f]">
            Loading community reports...
          </p>
        )}

        {error && (
          <p className="text-sm text-red-700">{error}</p>
        )}

        {!loading && !error && reports.length === 0 && (
          <div className="bg-white border border-[#e0e3dc] p-10 text-center">
            <p className="text-[#66766f] text-sm">
              No reports have been submitted yet.
            </p>
          </div>
        )}

        {/* Community report cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {reports.map((report, index) => (
            <article
              key={report.id}
              className="bg-white border border-[#e0e3dc] p-6 md:p-8 flex flex-col"
            >
              <div className="flex justify-between items-center gap-3 border-b border-[#e9ebe6] pb-4 mb-5">
                <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
                  INCIDENT / {String(index + 1).padStart(3, "0")}
                </p>

                <span className="text-[10px] font-bold bg-[#f8e8d7] text-[#a65c36] px-3 py-2">
                  {report.status.toUpperCase()}
                </span>
              </div>

              <h2 className="text-2xl font-semibold leading-tight">
                {report.scam_type}
              </h2>

              <p className="text-xs text-[#71817d] mt-3">
                PLATFORM / {report.platform}
              </p>

              <p className="text-sm text-[#66766f] leading-7 mt-5 whitespace-pre-wrap break-words">
                {report.description}
              </p>

              {report.amount_bdt != null && (
                <div className="bg-[#f3f5ef] p-4 mt-5">
                  <p className="text-[10px] tracking-widest text-[#84918a]">
                    REPORTED LOSS
                  </p>
                  <p className="text-xl font-semibold mt-1">
                    ৳{report.amount_bdt.toLocaleString()}
                  </p>
                </div>
              )}

              <p className="text-[11px] text-[#89948e] mt-4 mb-6">
                Reported on{" "}
                {new Date(report.created_at).toLocaleDateString()}
              </p>

              {/* Supporting evidence */}
<div className="border-t border-[#e9ebe6] pt-5 mb-5">
  <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
    SUPPORTING EVIDENCE
  </p>

  {report.share_evidence ? (
    <>
      <p className="text-xs text-[#69776e] mt-2 leading-6">
        The reporter has permitted community evidence review.
      </p>

      <button
        type="button"
        disabled={evidenceLoading[report.id]}
        onClick={() => loadEvidence(report.id)}
        className="w-full mt-3 border border-[#173b43] text-[#173b43] p-3 text-xs font-semibold hover:bg-[#f3f5ef] disabled:opacity-50"
      >
        {evidenceLoading[report.id]
          ? "Loading evidence..."
          : "Review supporting evidence"}
      </button>

      {evidence[report.id]?.length === 0 && (
        <p className="text-xs text-[#84918a] mt-3">
          No supporting files are available.
        </p>
      )}

      {evidence[report.id]?.map((item, index) => (
        <div
          key={item.id}
          className="flex items-center justify-between gap-3 bg-[#f3f5ef] p-3 mt-2"
        >
          <div>
            <p className="text-xs font-semibold">
              Evidence {index + 1}
            </p>

            <p className="text-[10px] text-[#84918a] mt-1">
              {item.content_type} ·{" "}
              {(item.file_size / 1024).toFixed(1)} KB
            </p>
          </div>

          <button
            type="button"
            onClick={() =>
              downloadEvidence(report.id, item.id)
            }
            className="text-xs font-semibold text-[#d76b42] hover:underline"
          >
            Download
          </button>
        </div>
      ))}
    </>
  ) : (
    <div className="bg-[#f3f5ef] p-3 mt-3">
      <p className="text-xs font-semibold">
        Evidence not publicly shared
      </p>

      <p className="text-[11px] text-[#84918a] mt-1">
        Any attached private evidence is available only
        to its owner and moderators.
      </p>
    </div>
  )}
</div>


              {/* Dispute area */}
<div className="border-t border-[#e9ebe6] pt-5 mb-5">
  <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
    CHALLENGE A REPORT
  </p>

  {["Verified", "Unverified"].includes(report.status) && (
    <>
      <p className="text-xs text-[#69776e] leading-6 mt-2">
        Believe this report contains incorrect information?
        Submit a dispute with supporting counter-evidence.
      </p>

      {activeDispute === report.id ? (
        <DisputeForm
          reportId={report.id}
          disputeType="Dispute"
          onSuccess={() => handleDisputeSuccess(report.id)}
          onCancel={() => setActiveDispute(null)}
        />
      ) : (
        <button
          type="button"
          onClick={() => {
            if (!sessionStorage.getItem("access_token")) {
              window.location.href = "/login";
              return;
            }

            setActiveDispute(report.id);
          }}
          className="w-full mt-3 border border-[#d76b42] text-[#a65c36] p-3 text-xs font-semibold hover:bg-[#faf4ec]"
        >
          Dispute this report
        </button>
      )}
    </>
  )}

  {report.status === "Disputed" && (
    <p className="bg-[#faf4ec] text-[#a65c36] p-3 text-xs mt-3">
      This report is currently under dispute review.
    </p>
  )}

  {report.status === "Dismissed" && (
    <p className="bg-[#f3f5ef] text-[#69776e] p-3 text-xs mt-3">
      This report has been dismissed by a moderator.
    </p>
  )}
</div>

              {/* Voting area */}
              <div className="border-t border-[#e9ebe6] pt-5 mt-auto">
                <p className="text-[10px] tracking-[2px] text-[#d76b42] font-bold">
                  COMMUNITY ASSESSMENT
                </p>

                <p className="text-sm font-semibold mt-2 mb-4">
                  How credible is this report?
                </p>
                <div className="bg-[#f3f5ef] border border-[#dce1da] p-4 mb-4">
  <p className="text-xs font-semibold mb-2">
    Attach supporting evidence *
  </p>

  <p className="text-[11px] text-[#69776e] leading-5 mb-3">
    Support your assessment with relevant screenshots
    or documents. Your voting evidence is private
    and accessible to moderators.
  </p>

  <input
     key={`${report.id}-${votes[report.id]?.total_votes ?? 0}`}
    type="file"
    multiple
    accept="image/png,image/jpeg,application/pdf"
    disabled={pending !== null}
    onChange={(e) => {
      const files = Array.from(e.target.files || []);

      if (files.length > 5) {
        alert("You can attach a maximum of 5 files.");
        e.target.value = "";
        setVoteFiles((previous) => ({
          ...previous,
          [report.id]: [],
        }));
        return;
      }

      if (files.some((file) => file.size > 5 * 1024 * 1024)) {
        alert("Each file must be 5 MB or smaller.");
        e.target.value = "";
        setVoteFiles((previous) => ({
          ...previous,
          [report.id]: [],
        }));
        return;
      }

      setVoteFiles((previous) => ({
        ...previous,
        [report.id]: files,
      }));
    }}
    className="w-full text-xs text-[#69776e] file:mr-3 file:border-0 file:bg-[#173b43] file:text-white file:p-2 file:cursor-pointer"
  />

  <p className="text-[10px] text-[#84918a] mt-2">
    PNG, JPG, PDF · Maximum 5 files · 5 MB per file
  </p>

  {voteFiles[report.id]?.length > 0 && (
    <p className="text-xs text-[#315d3d] mt-3">
      {voteFiles[report.id].length} file(s) selected
    </p>
  )}
</div>

                <div className="grid grid-cols-2 gap-3">
                  <button
                    disabled={pending !== null}
                    onClick={() =>
                      submitVote(report.id, "credible")
                    }
                    className="bg-[#173b43] text-white p-4 hover:bg-[#24545b] transition-colors disabled:opacity-50"
                  >
                    <span className="text-xs font-semibold">
                      Credible
                    </span>

                    <span className="block text-2xl font-semibold mt-2">
                      {votes[report.id]?.credible_votes ?? "—"}
                    </span>
                  </button>

                  <button
                    disabled={pending !== null}
                    onClick={() =>
                      submitVote(report.id, "suspicious")
                    }
                    className="bg-[#faf4ec] border border-[#d76b42] text-[#a65c36] p-4 hover:bg-[#f8e8d7] transition-colors disabled:opacity-50"
                  >
                    <span className="text-xs font-semibold">
                      Suspicious
                    </span>

                    <span className="block text-2xl font-semibold mt-2">
                      {votes[report.id]?.suspicious_votes ?? "—"}
                    </span>
                  </button>
                </div>

                <p className="text-[11px] text-[#84918a] mt-4">
                  Total community votes:{" "}
                  {votes[report.id]?.total_votes ?? "—"}
                </p>

                {messages[report.id] && (
                  <div
                    className={`mt-4 p-3 text-xs border ${
                      messages[report.id].success
                        ? "bg-[#edf5ed] border-[#c8ddca] text-[#315d3d]"
                        : "bg-[#fff1ed] border-[#e6c5b8] text-[#a65c36]"
                    }`}
                  >
                    {messages[report.id].text}
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>

        <div className="px-2 py-6 text-[10px] tracking-[2px] text-[#9aa49b] flex justify-between">
          <span>FRAUD LENS BD</span>
          <span>COMMUNITY / 002</span>
        </div>
      </section>
    </main>
  );
}
