"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import TopNav from "../components/TopNav";
import AuthGuard from "../components/AuthGuard";
import Icon from "../components/Icon";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const STATUS_STYLES = {
  Unverified: "bg-[#fbf1e3] text-[#8a5a14]",
  Verified: "bg-[#e3f1e8] text-[#1f6b43]",
  Disputed: "bg-[#fbeae4] text-[#a63d1f]",
  Dismissed: "bg-[#e9ebe6] text-[#526761]",
  Pending: "bg-[#fbf1e3] text-[#8a5a14]",
  Accepted: "bg-[#e3f1e8] text-[#1f6b43]",
  Rejected: "bg-[#e9ebe6] text-[#526761]",
};

function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function StatCard({ label, value, icon }) {
  return (
    <div className="bg-white border border-[#e0e3dc] p-5 flex items-center gap-4">
      {icon && (
        <span className="flex items-center justify-center w-11 h-11 shrink-0 bg-[#fbeae4] text-[#d76b42]">
          <Icon name={icon} className="w-5 h-5" />
        </span>
      )}
      <div>
        <p className="text-[10px] tracking-[2px] font-bold text-[#87948b]">
          {label}
        </p>
        <p className="text-3xl font-semibold mt-1">{value}</p>
      </div>
    </div>
  );
}

function StatusBadge({ status }) {
  return (
    <span
      className={`text-[10px] tracking-[2px] font-bold px-2 py-1 ${
        STATUS_STYLES[status] || "bg-[#e9ebe6] text-[#526761]"
      }`}
    >
      {String(status).toUpperCase()}
    </span>
  );
}

function ProfileContent() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;

    async function loadProfile() {
      const token = sessionStorage.getItem("access_token");

      if (!token) {
        window.location.href = "/login";
        return;
      }

      try {
        const response = await fetch(`${API_URL}/profile/me`, {
          headers: { Authorization: `Bearer ${token}` },
          cache: "no-store",
        });

        if (response.status === 401) {
          sessionStorage.removeItem("access_token");
          sessionStorage.removeItem("user");
          window.location.href = "/login";
          return;
        }

        if (!response.ok) {
          throw new Error("Could not load your profile.");
        }

        const body = await response.json();

        if (!ignore) setData(body);
      } catch (err) {
        if (!ignore) {
          setError(err.message || "Could not load your profile.");
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    loadProfile();

    return () => {
      ignore = true;
    };
  }, []);

  const user = data?.user;
  const trust = data?.trust;
  const isModerator = user?.role === "moderator";

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/profile" />

      <section className="max-w-5xl mx-auto px-6 md:px-12 pt-14 pb-20">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />
          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            MY PROFILE
          </p>
        </div>

        {loading && (
          <p className="text-sm text-[#66766f]">Loading your profile...</p>
        )}

        {error && (
          <div
            role="alert"
            className="p-4 bg-[#fbeae4] border border-[#efc9bb] text-[#a63d1f] text-sm"
          >
            {error}
          </div>
        )}

        {data && (
          <>
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-4xl md:text-5xl font-semibold tracking-[-2px] leading-[1.05]">
                {user.full_name}
              </h1>
              <span className="text-[10px] tracking-[2px] font-bold bg-[#173b43] text-white px-2 py-1">
                {user.role.toUpperCase()}
              </span>
            </div>

            <p className="mt-3 text-sm text-[#66766f]">
              {user.email} · Member since {formatDate(user.created_at)}
            </p>

            <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mt-8">
              <StatCard
                label="TRUST SCORE"
                value={Math.round(trust.trust_score)}
                icon="shield"
              />
              <StatCard
                label="REPORTS"
                value={trust.total_reports}
                icon="flag"
              />
              <StatCard
                label="VERIFIED"
                value={trust.verified_reports}
                icon="check"
              />
              <StatCard
                label="DISMISSED"
                value={trust.dismissed_reports}
                icon="x"
              />
              <StatCard
                label="VOTES CAST"
                value={data.votes_cast}
                icon="chart"
              />
            </div>

            <p className="mt-3 text-xs text-[#87948b] leading-6">
              Your trust score reflects moderated report outcomes, not
              popularity.
            </p>

            {isModerator && data.moderator && (
              <div className="mt-10">
                <h2 className="text-xl font-semibold">Moderator overview</h2>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
                  <StatCard
                    label="DECISIONS MADE"
                    value={data.moderator.decisions_made}
                  />
                  <StatCard
                    label="REPORTS AWAITING REVIEW"
                    value={data.moderator.pending_reports}
                  />
                  <StatCard
                    label="DISPUTES AWAITING REVIEW"
                    value={data.moderator.pending_disputes}
                  />
                </div>

                <Link
                  href="/moderation"
                  className="inline-block mt-4 bg-[#173b43] text-white px-5 py-3 text-sm hover:bg-[#24545b] transition-colors"
                >
                  Open moderation desk
                </Link>
              </div>
            )}

            <div className="mt-10">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-xl font-semibold">My reports</h2>
                <Link
                  href="/report"
                  className="text-sm font-semibold text-[#d76b42] hover:underline"
                >
                  Submit a new report
                </Link>
              </div>

              {data.reports.length === 0 ? (
                <p className="mt-4 text-sm text-[#66766f]">
                  You have not submitted any reports yet.
                </p>
              ) : (
                <div className="mt-4 space-y-3">
                  {data.reports.map((report) => (
                    <div
                      key={report.id}
                      className="bg-white border border-[#e0e3dc] p-5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <p className="font-semibold">{report.scam_type}</p>
                        <StatusBadge status={report.status} />
                      </div>
                      <p className="mt-2 text-sm text-[#66766f]">
                        {report.suspicious_identifier ||
                          "No identifier provided"}{" "}
                        · {report.platform} · {formatDate(report.created_at)}
                        {report.amount_bdt
                          ? ` · BDT ${report.amount_bdt.toLocaleString(
                              "en-US"
                            )}`
                          : ""}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="mt-10">
              <h2 className="text-xl font-semibold">My disputes and appeals</h2>

              {data.disputes.length === 0 ? (
                <p className="mt-4 text-sm text-[#66766f]">
                  You have not submitted any disputes or appeals.
                </p>
              ) : (
                <div className="mt-4 space-y-3">
                  {data.disputes.map((dispute) => (
                    <div
                      key={dispute.id}
                      className="bg-white border border-[#e0e3dc] p-5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <p className="font-semibold">{dispute.dispute_type}</p>
                        <StatusBadge status={dispute.status} />
                      </div>
                      <p className="mt-2 text-sm text-[#66766f]">
                        {dispute.reason}
                      </p>
                      {dispute.resolution_reason && (
                        <p className="mt-2 text-xs text-[#87948b]">
                          Moderator: {dispute.resolution_reason}
                        </p>
                      )}
                      <p className="mt-2 text-xs text-[#87948b]">
                        Submitted {formatDate(dispute.created_at)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <Link
              href="/notifications"
              className="inline-block mt-10 text-sm font-semibold text-[#d76b42] hover:underline"
            >
              View all notifications
            </Link>
          </>
        )}
      </section>
    </main>
  );
}

export default function ProfilePage() {
  return (
    <AuthGuard>
      <ProfileContent />
    </AuthGuard>
  );
}