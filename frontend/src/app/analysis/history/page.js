"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import TopNav from "../../components/TopNav";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const BADGE_STYLES = {
  High: "bg-[#f8e1d8] text-[#a63d1f]",
  Medium: "bg-[#f8ecd2] text-[#8a6212]",
  Low: "bg-[#e2efe3] text-[#315d3d]",
};

function formatPreview(text = "") {
  return text.length > 80 ? `${text.slice(0, 80)}...` : text;
}

function formatDate(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  return Number.isNaN(d.getTime()) ? isoString : d.toLocaleString();
}

export default function AnalysisHistoryPage() {
  const [status, setStatus] = useState("loading");
  const [items, setItems] = useState([]);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    let active = true;

    async function loadHistory() {
      const token = sessionStorage.getItem("access_token");

      if (!token) {
        if (active) {
          queueMicrotask(() => {
            if (active) setStatus("unauthenticated");
          });
        }
        return;
      }

      try {
        const res = await fetch(`${API_URL}/analysis/history`, {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (res.status === 401) {
          if (active) setStatus("unauthenticated");
          return;
        }

        if (!res.ok) {
          throw new Error("Could not load history.");
        }

        const data = await res.json();

        if (active) {
          setItems(Array.isArray(data) ? data : []);
          setStatus("ready");
        }
      } catch (err) {
        if (active) {
          setErrorMsg(err.message || "Failed to load analysis history.");
          setStatus("error");
        }
      }
    }

    loadHistory();

    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/analysis" />

      <section className="max-w-5xl mx-auto px-6 md:px-12 pt-14 pb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-4">
            <span className="w-8 h-[2px] bg-[#d76b42]" />
            <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
              SAVED CHECKS
            </p>
          </div>
          <h1 className="text-4xl md:text-6xl font-semibold tracking-[-2px]">
            My history
          </h1>
        </div>

        <Link
          href="/analysis"
          className="border border-[#cbd3c9] bg-white px-4 py-2 text-xs font-semibold hover:border-[#d76b42]"
        >
          Back to analysis
        </Link>
      </section>

      <section className="max-w-5xl mx-auto px-6 md:px-12 pb-20">
        {status === "loading" && (
          <div className="bg-white border border-[#e0e3dc] p-8 text-sm text-[#66766f]">
            Loading your analysis history...
          </div>
        )}

        {status === "unauthenticated" && (
          <div className="bg-white border border-[#e0e3dc] p-8">
            <p className="text-sm text-[#66766f] mb-4">
              You need to be logged in to view your saved analysis history.
            </p>
            <Link
              href="/login"
              className="inline-block bg-[#173b43] text-white px-5 py-3 text-xs font-semibold hover:bg-[#24545b]"
            >
              Go to login
            </Link>
          </div>
        )}

        {status === "error" && (
          <div className="bg-[#fbeae4] border border-[#efc9bb] p-6 text-sm text-[#a63d1f]">
            {errorMsg}
          </div>
        )}

        {status === "ready" && items.length === 0 && (
          <div className="bg-white border border-[#e0e3dc] p-8 text-sm text-[#66766f]">
            No checks yet
          </div>
        )}

        {status === "ready" && items.length > 0 && (
          <div className="space-y-4">
            {items.map((item) => {
              const badgeClass =
                BADGE_STYLES[item.risk_level] || "bg-[#eceee9] text-[#172b35]";

              return (
                <article
                  key={item.id}
                  className="bg-white border border-[#e0e3dc] p-6 flex flex-col gap-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#66766f]">
                    <span>{formatDate(item.created_at)}</span>
                    <div className="flex items-center gap-3">
                      <span className={`px-2.5 py-1 font-semibold ${badgeClass}`}>
                        {item.risk_level}
                      </span>
                      <span className="font-semibold text-[#172b35]">
                        Score: {item.risk_score}
                      </span>
                      <span>{item.category}</span>
                    </div>
                  </div>

                  <p className="text-sm text-[#172b35] break-words">
                    {formatPreview(item.text)}
                  </p>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}