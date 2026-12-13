"use client";

import { useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export default function DisputeForm({
  reportId,
  disputeType = "Dispute",
  onSuccess,
  onCancel,
}) {
  const [reason, setReason] = useState("");
  const [files, setFiles] = useState([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  function handleFiles(e) {
    const selected = Array.from(e.target.files || []);

    setError("");

    if (selected.length > 5) {
      setError("You can attach a maximum of 5 files.");
      e.target.value = "";
      setFiles([]);
      return;
    }

    if (selected.some((file) => file.size > 5 * 1024 * 1024)) {
      setError("Each file must be 5 MB or smaller.");
      e.target.value = "";
      setFiles([]);
      return;
    }

    setFiles(selected);
  }

  async function handleSubmit(e) {
    e.preventDefault();

    if (pending) return;

    const token = sessionStorage.getItem("access_token");

    if (!token) {
      window.location.href = "/login";
      return;
    }

    setError("");

    if (reason.trim().length < 10) {
      setError("Please provide a reason of at least 10 characters.");
      return;
    }

    if (files.length === 0) {
      setError("Please attach at least one supporting evidence file.");
      return;
    }

    setPending(true);

    try {
      const uploadedFiles = [];

      for (const file of files) {
        const formData = new FormData();
        formData.append("file", file);

        const response = await fetch(`${API}/evidence/upload`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
          body: formData,
        });

        if (response.status === 401) {
          window.location.href = "/login";
          return;
        }

        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            typeof data.detail === "string"
              ? data.detail
              : "Evidence upload failed."
          );
        }

        uploadedFiles.push(data.filename);
      }

      const response = await fetch(
        `${API}/disputes/reports/${reportId}`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            dispute_type: disputeType,
            reason: reason.trim(),
            evidence_files: uploadedFiles,
          }),
        }
      );

      if (response.status === 401) {
        window.location.href = "/login";
        return;
      }

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Submission failed."
        );
      }

      setReason("");
      setFiles([]);
      e.target.reset();

      onSuccess?.(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setPending(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="bg-[#faf4ec] border border-[#e6c5b8] p-5 mt-4"
    >
      <p className="text-[10px] tracking-[2px] font-bold text-[#d76b42]">
        REQUEST FOR REVIEW
      </p>

      <h3 className="text-lg font-semibold mt-2">
        Submit {disputeType === "Appeal" ? "an appeal" : "a dispute"}
      </h3>

      <p className="text-xs text-[#69776e] leading-6 mt-2 mb-4">
        Explain why this report should be reconsidered.
        Your submission will be reviewed by a moderator.
      </p>

      <label className="block text-xs font-semibold mb-2">
        Reason for {disputeType.toLowerCase()} *
      </label>

      <textarea
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        disabled={pending}
        required
        minLength={10}
        maxLength={2000}
        rows={4}
        placeholder="Explain your reason clearly..."
        className="w-full border border-[#d9ddd5] bg-white p-3 text-sm outline-none focus:border-[#d76b42]"
      />

      <p className="text-[10px] text-[#84918a] text-right mt-1">
        {reason.length}/2000
      </p>

      <label className="block text-xs font-semibold mt-4 mb-2">
        Supporting evidence *
      </label>

      <input
        type="file"
        multiple
        accept="image/png,image/jpeg,application/pdf"
        onChange={handleFiles}
        disabled={pending}
        className="w-full text-xs file:mr-3 file:border-0 file:bg-[#173b43] file:text-white file:p-2 file:cursor-pointer"
      />

      <p className="text-[10px] text-[#84918a] mt-2">
        PNG, JPG, PDF. Maximum 5 files, 5 MB each.
      </p>

      {files.length > 0 && (
        <p className="text-xs text-[#315d3d] mt-2">
          {files.length} file(s) selected
        </p>
      )}

      <div className="bg-white border border-[#e0e3dc] p-3 mt-4">
        <p className="text-[11px] text-[#69776e] leading-5">
          Your evidence will not be published to the community.
          Avoid uploading unnecessary personal or sensitive
          information.
        </p>
      </div>

      {error && (
        <p className="bg-[#fff1ed] border border-[#e6c5b8] text-[#a65c36] p-3 text-xs mt-4">
          {error}
        </p>
      )}

      <div className="grid grid-cols-2 gap-3 mt-5">
        <button
          type="submit"
          disabled={pending}
          className="bg-[#173b43] text-white p-3 text-xs font-semibold hover:bg-[#24545b] disabled:opacity-50"
        >
          {pending ? "Submitting..." : `Submit ${disputeType}`}
        </button>

        <button
          type="button"
          onClick={onCancel}
          disabled={pending}
          className="border border-[#173b43] text-[#173b43] p-3 text-xs font-semibold disabled:opacity-50"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
