"use client";

import { useEffect, useState } from "react";
import TopNav from "../components/TopNav";
import AuthGuard from "../components/AuthGuard";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const KIND_LABELS = {
  report: "REPORT",
  moderation: "MODERATION",
  dispute: "DISPUTE",
  queue: "QUEUE",
};

function formatDateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function NotificationsContent() {
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;

    async function loadNotifications() {
      const token = sessionStorage.getItem("access_token");

      if (!token) {
        window.location.href = "/login";
        return;
      }

      try {
        const response = await fetch(`${API_URL}/profile/notifications`, {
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
          throw new Error("Could not load notifications.");
        }

        const body = await response.json();

        if (!ignore) {
          setNotifications(
            Array.isArray(body.notifications) ? body.notifications : []
          );
        }
      } catch (err) {
        if (!ignore) {
          setError(err.message || "Could not load notifications.");
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    loadNotifications();

    return () => {
      ignore = true;
    };
  }, []);

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/notifications" />

      <section className="max-w-3xl mx-auto px-6 md:px-12 pt-14 pb-20">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />
          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            NOTIFICATIONS
          </p>
        </div>

        <h1 className="text-4xl md:text-5xl font-semibold tracking-[-2px] leading-[1.05]">
          What&apos;s new
          <span className="text-[#d76b42] italic font-normal"> for you.</span>
        </h1>

        <p className="mt-5 text-[#66766f] leading-7 text-sm">
          Updates on your reports, moderator decisions, and disputes.
        </p>

        {loading && (
          <p className="mt-8 text-sm text-[#66766f]">
            Loading notifications...
          </p>
        )}

        {error && (
          <div
            role="alert"
            className="mt-8 p-4 bg-[#fbeae4] border border-[#efc9bb] text-[#a63d1f] text-sm"
          >
            {error}
          </div>
        )}

        {!loading && !error && notifications.length === 0 && (
          <p className="mt-8 text-sm text-[#66766f]">
            You have no notifications yet.
          </p>
        )}

        {!loading && !error && notifications.length > 0 && (
          <div className="mt-8 space-y-3">
            {notifications.map((item) => (
              <div
                key={item.id}
                className="bg-white border border-[#e0e3dc] p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="font-semibold">{item.title}</p>
                  <span className="text-[10px] tracking-[2px] font-bold bg-[#e9ebe6] text-[#526761] px-2 py-1">
                    {KIND_LABELS[item.kind] || "UPDATE"}
                  </span>
                </div>
                <p className="mt-2 text-sm text-[#66766f] leading-6">
                  {item.message}
                </p>
                <p className="mt-2 text-xs text-[#87948b]">
                  {formatDateTime(item.created_at)}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

export default function NotificationsPage() {
  return (
    <AuthGuard>
      <NotificationsContent />
    </AuthGuard>
  );
}