
"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import TopNav from "../components/TopNav";
import Icon from "../components/Icon";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const MONTHS = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

const STATUS_COLORS = {
  Unverified: "#d76b42",
  Verified: "#173b43",
  Disputed: "#b08d2f",
  Dismissed: "#9aa5a0",
};

function countBy(list, key) {
  const counts = {};
  for (const item of list) {
    const value = item[key] || "Unknown";
    counts[value] = (counts[value] || 0) + 1;
  }
  return Object.entries(counts)
    .map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value);
}

function monthlySeries(reports, count = 6) {
  const now = new Date();
  const buckets = [];

  for (let i = count - 1; i >= 0; i--) {
    const d = new Date(
      Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - i, 1)
    );
    buckets.push({
      key: `${d.getUTCFullYear()}-${d.getUTCMonth()}`,
      label: `${MONTHS[d.getUTCMonth()]} ${String(d.getUTCFullYear()).slice(2)}`,
      value: 0,
    });
  }

  for (const report of reports) {
    const d = new Date(report.created_at);
    if (Number.isNaN(d.getTime())) continue;
    const bucket = buckets.find(
      (b) => b.key === `${d.getUTCFullYear()}-${d.getUTCMonth()}`
    );
    if (bucket) bucket.value += 1;
  }

  return buckets;
}

function StatCard({ label, value, icon }) {
  return (
    <div className="bg-white border border-[#e0e3dc] p-5 flex items-center gap-4">
      <span className="flex items-center justify-center w-11 h-11 shrink-0 bg-[#fbeae4] text-[#d76b42]">
        <Icon name={icon} className="w-5 h-5" />
      </span>
      <div>
        <p className="text-[10px] tracking-[2px] font-bold text-[#87948b]">{label}</p>
        <p className="text-3xl font-semibold mt-1">{value}</p>
      </div>
    </div>
  );
}

function BarList({ rows }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <div className="space-y-4">
      {rows.map((row) => (
        <div key={row.label}>
          <div className="flex justify-between text-xs mb-1">
            <span>{row.label}</span>
            <span className="font-semibold">{row.value}</span>
          </div>
          <div className="h-2 bg-[#e9ebe6]">
            <div
              className="h-2 bg-[#173b43]"
              style={{ width: `${(row.value / max) * 100}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const [reports, setReports] = useState([]);
  const [monthly, setMonthly] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;

    async function loadReports() {
      try {
        const res = await fetch(`${API_URL}/reports`);
        if (!res.ok) throw new Error("Could not load reports.");
        const data = await res.json();
        if (!ignore) {
          const list = Array.isArray(data.reports) ? data.reports : [];
          setReports(list);
          setMonthly(monthlySeries(list, 6));
        }
      } catch {
        if (!ignore) {
          setError(
            "We couldn't load live statistics. Please check that the backend is running."
          );
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    loadReports();
    return () => {
      ignore = true;
    };
  }, []);

  const unverified = reports.filter(
    (r) => (r.status || "").toLowerCase() === "unverified"
  ).length;
  const totalLoss = reports.reduce((sum, r) => sum + (r.amount_bdt || 0), 0);
  const byCategory = countBy(reports, "scam_type");
  const byStatus = countBy(reports, "status");
  const byPlatform = countBy(reports, "platform").slice(0, 6);

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/dashboard" />

      <section className="max-w-5xl mx-auto px-6 md:px-12 pt-14 pb-20">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />
          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            TRENDS DASHBOARD
          </p>
        </div>

        <h1 className="text-4xl md:text-6xl font-semibold tracking-[-2px] leading-[1.05]">
          Scam
          <span className="text-[#d76b42] italic font-normal"> trends.</span>
        </h1>
        <p className="mt-5 max-w-xl text-[#66766f] leading-7 text-sm">
          Numbers and charts come from submitted reports.
        </p>

        <div className="mt-10 flex flex-wrap items-center gap-3">
          <h2 className="text-xl font-semibold">Live from submitted reports</h2>
          <span className="text-[10px] tracking-[2px] font-bold bg-[#e3f1e8] text-[#1f6b43] px-2 py-1">
            LIVE DATA
          </span>
        </div>

        {loading && (
          <p className="mt-4 text-sm text-[#66766f]">Loading statistics...</p>
        )}

        {error && (
          <div className="mt-4 p-4 bg-[#fbeae4] border border-[#efc9bb] text-[#a63d1f] text-sm">
            {error}
          </div>
        )}

        {!loading && !error && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-5">
              <StatCard label="TOTAL REPORTS" value={reports.length} icon="flag" />
              <StatCard label="UNVERIFIED" value={unverified} icon="alert" />
              <StatCard
                label="REPORTED LOSS (BDT)"
                value={totalLoss.toLocaleString("en-US")}
                icon="wallet"
              />
              <StatCard label="CATEGORIES" value={byCategory.length} icon="chart" />
            </div>

            <div className="bg-white border border-[#e0e3dc] p-6 mt-4">
              <h3 className="font-semibold mb-5">Reports by category</h3>
              {byCategory.length > 0 ? (
                <BarList rows={byCategory} />
              ) : (
                <p className="text-sm text-[#66766f]">
                  No reports yet. Submit one from the Report page to see it
                  here.
                </p>
              )}
            </div>

            <div className="mt-12 flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-semibold">Trends</h2>
              <span className="text-[10px] tracking-[2px] font-bold bg-[#e3f1e8] text-[#1f6b43] px-2 py-1">
                LIVE DATA
              </span>
            </div>

            {reports.length === 0 ? (
              <p className="mt-4 text-sm text-[#66766f]">
                Charts appear once reports are submitted.
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-5">
                <div className="bg-white border border-[#e0e3dc] p-6">
                  <h3 className="font-semibold mb-5">Reports per month</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={monthly}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e9ebe6" />
                        <XAxis dataKey="label" fontSize={11} />
                        <YAxis allowDecimals={false} fontSize={11} />
                        <Tooltip />
                        <Bar
                          dataKey="value"
                          name="Reports"
                          fill="#d76b42"
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="bg-white border border-[#e0e3dc] p-6">
                  <h3 className="font-semibold mb-5">Reports by status</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={byStatus}
                          dataKey="value"
                          nameKey="label"
                          outerRadius={80}
                        >
                          {byStatus.map((entry) => (
                            <Cell
                              key={entry.label}
                              fill={STATUS_COLORS[entry.label] || "#71817d"}
                            />
                          ))}
                        </Pie>
                        <Tooltip />
                        <Legend />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="bg-white border border-[#e0e3dc] p-6 md:col-span-2">
                  <h3 className="font-semibold mb-5">
                    Most reported platforms
                  </h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={byPlatform} layout="vertical">
                        <CartesianGrid strokeDasharray="3 3" stroke="#e9ebe6" />
                        <XAxis type="number" allowDecimals={false} fontSize={11} />
                        <YAxis
                          type="category"
                          dataKey="label"
                          width={120}
                          fontSize={11}
                        />
                        <Tooltip />
                        <Bar
                          dataKey="value"
                          name="Reports"
                          fill="#173b43"
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            )}
          </>
        )}

        <p className="mt-10 text-xs text-[#87948b] leading-6">
          Community reports are unverified and are not proof of fraud.
        </p>
      </section>
    </main>
  );
}
