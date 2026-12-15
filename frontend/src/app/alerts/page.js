
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import TopNav from "../components/TopNav";
import Icon from "../components/Icon";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const SEVERITY_STYLES = {
  high: "bg-[#fbeae4] text-[#a63d1f]",
  medium: "bg-[#f8ecd2] text-[#8a6212]",
  low: "bg-[#e9ebe6] text-[#66766f]",
};

const RULE_LABELS = {
  entity_threshold: "Repeated number / website / page",
  category_surge: "Scam type rising",
  campaign_detected: "Connected campaign",
};

function timeAgo(value) {
  if (!value) return "";
  const then = new Date(value).getTime();
  if (Number.isNaN(then)) return "";

  const minutes = Math.floor((Date.now() - then) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;

  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? "" : "s"} ago`;

  const days = Math.floor(hours / 24);
  return `${days} day${days === 1 ? "" : "s"} ago`;
}

export default function AlertsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    let ignore = false;

    async function load() {
      try {
        const res = await fetch(`${API_URL}/alerts`);
        if (!res.ok) throw new Error("Could not load alerts.");
        const json = await res.json();
        if (!ignore) setData(json);
      } catch {
        if (!ignore) {
          setError(
            "We could not load the alert feed. Please check that the backend is running."
          );
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    load();
    return () => {
      ignore = true;
    };
  }, []);

  const alerts = data?.alerts || [];
  const rules = data?.rules;
  const visible = alerts.filter(
    (alert) => filter === "all" || alert.severity === filter
  );

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/alerts" />

      <section className="max-w-4xl mx-auto px-6 md:px-12 pt-14 pb-20">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />
          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            COMMUNITY ALERTS
          </p>
        </div>

        <h1 className="text-4xl md:text-6xl font-semibold tracking-[-2px] leading-[1.05]">
          Early
          <span className="text-[#d76b42] italic font-normal"> warnings.</span>
        </h1>
        <p className="mt-5 max-w-xl text-[#66766f] leading-7 text-sm">
          Alerts appear when many community reports point to the same number,
          website or page, or when one type of scam suddenly rises.
        </p>

        {loading && (
          <p className="mt-8 text-sm text-[#66766f]">Loading alerts...</p>
        )}

        {error && (
          <div className="mt-8 p-4 bg-[#fbeae4] border border-[#efc9bb] text-[#a63d1f] text-sm">
            {error}
          </div>
        )}

        {!loading && !error && (
          <>
            <div className="flex flex-wrap gap-2 mt-8 text-xs">
              {[
                ["all", "All"],
                ["high", "High"],
                ["medium", "Medium"],
              ].map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setFilter(value)}
                  className={`px-4 py-2 border font-semibold ${
                    filter === value
                      ? "bg-[#173b43] text-white border-[#173b43]"
                      : "bg-white border-[#cbd3c9] hover:border-[#d76b42]"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <p className="text-sm font-semibold mt-6 mb-4">
              {visible.length} alert{visible.length === 1 ? "" : "s"}
            </p>

            <div className="space-y-4">
              {visible.map((alert) => (
                <div
                  key={alert.id}
                  className="bg-white border border-[#e0e3dc] p-5 md:p-6"
                >
                  <div className="flex flex-wrap justify-between items-start gap-3">
                    <div className="flex items-center gap-3">
                      <Icon name="alert" className="w-5 h-5 text-[#d76b42] shrink-0" />
                      <p className="font-semibold text-lg">{alert.title}</p>
                    </div>
                    <span
                      className={`text-xs font-semibold px-3 py-1 uppercase ${
                        SEVERITY_STYLES[alert.severity] || SEVERITY_STYLES.low
                      }`}
                    >
                      {alert.severity}
                    </span>
                  </div>

                  <p className="text-sm text-[#526761] leading-7 mt-3">
                    {alert.message}
                  </p>

                  <div className="flex flex-wrap items-center gap-x-5 gap-y-2 mt-4 text-xs text-[#71817d]">
                    <span className="tracking-[2px] font-bold text-[#d76b42]">
                      {(RULE_LABELS[alert.rule] || alert.rule).toUpperCase()}
                    </span>
                    <span>{alert.report_count} reports</span>
                    <span>{timeAgo(alert.created_at)}</span>
                    <Link
                      href={
                        alert.rule === "campaign_detected"
                          ? "/campaigns"
                          : "/search"
                      }
                      className="font-semibold text-[#173b43] hover:text-[#d76b42]"
                    >
                      {alert.rule === "campaign_detected"
                        ? "View campaign graph →"
                        : "Search the registry →"}
                    </Link>
                  </div>
                </div>
              ))}

              {visible.length === 0 && (
                <div className="bg-white border border-[#e0e3dc] p-6 text-sm text-[#66766f] leading-7">
                  No alerts right now. An alert appears when enough community
                  reports match one of the rules below.{" "}
                  <Link href="/report" className="font-semibold text-[#d76b42] underline">
                    Submit a report
                  </Link>
                  .
                </div>
              )}
            </div>

            {rules && (
              <details className="mt-10 bg-white border border-[#e0e3dc] p-5 text-xs text-[#66766f] leading-6">
                <summary className="cursor-pointer text-[10px] tracking-[2px] font-bold text-[#d76b42]">
                  HOW ALERTS WORK
                </summary>
                <ul className="list-disc pl-5 space-y-1">
                  <li>
                    The same number, website or page appears in{" "}
                    {rules.entity_threshold} or more reports.
                  </li>
                  <li>
                    {rules.surge_threshold} or more reports of one scam type
                    arrive within {rules.surge_days} days.
                  </li>
                  <li>
                    {rules.campaign_threshold} or more reports are connected
                    through {rules.campaign_min_entities} or more shared
                    items.
                  </li>
                </ul>
                <p className="mt-3">
                  Alerts are based on unverified community reports and are not
                  proof of fraud.
                </p>
              </details>
            )}
          </>
        )}
      </section>
    </main>
  );
}
