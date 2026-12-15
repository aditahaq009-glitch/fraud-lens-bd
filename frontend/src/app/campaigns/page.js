"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import TopNav from "../components/TopNav";
import Icon from "../components/Icon";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const ENTITY_COLORS = {
  number: "#d76b42",
  domain: "#173b43",
  name: "#7a8f84",
};

const ENTITY_LABELS = {
  number: "Phone / wallet number",
  domain: "Website / domain",
  name: "Seller / page name",
};

const STATUS_COLORS = {
  Unverified: "#d9a441",
  Verified: "#2f6b52",
  Disputed: "#c2662d",
  Dismissed: "#9aa59f",
};

const RISK_STYLES = {
  High: "bg-[#fbeae4] text-[#a63d1f]",
  Medium: "bg-[#f8ecd2] text-[#8a6212]",
  Low: "bg-[#e9ebe6] text-[#66766f]",
};

function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function countsText(counts) {
  return Object.entries(counts || {})
    .map(([name, count]) => `${count} ${name.toLowerCase()}`)
    .join(", ");
}

export default function CampaignsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [campaignId, setCampaignId] = useState("all");
  const [selected, setSelected] = useState(null);

  const containerRef = useRef(null);
  const cyRef = useRef(null);

  // Load campaigns + graph data
  useEffect(() => {
    let ignore = false;

    async function load() {
      try {
        const res = await fetch(`${API_URL}/campaigns`);
        if (!res.ok) throw new Error("Could not load campaigns.");
        const json = await res.json();
        if (!ignore) setData(json);
      } catch {
        if (!ignore) {
          setError(
            "We could not load the campaign graph. Please check that the backend is running."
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

  // Draw the Cytoscape graph
  useEffect(() => {
    if (!data || !data.nodes || data.nodes.length === 0) return;

    let cancelled = false;

    async function draw() {
      const cytoscape = (await import("cytoscape")).default;
      if (cancelled || !containerRef.current) return;

      const nodes = data.nodes.filter(
        (n) => campaignId === "all" || n.data.campaign_id === campaignId
      );
      const ids = new Set(nodes.map((n) => n.data.id));
      const edges = data.edges.filter(
        (e) => ids.has(e.data.source) && ids.has(e.data.target)
      );

      if (cyRef.current) cyRef.current.destroy();

      const cy = cytoscape({
        container: containerRef.current,
        elements: [...nodes, ...edges],
        wheelSensitivity: 0.3,
        layout: {
          name: "cose",
          animate: false,
          padding: 30,
          nodeRepulsion: 9000,
          idealEdgeLength: 90,
        },
        style: [
          {
            selector: "node",
            style: {
              label: "data(label)",
              "font-size": 10,
              color: "#172b35",
              "text-valign": "bottom",
              "text-margin-y": 6,
              "text-wrap": "wrap",
              "text-max-width": 110,
            },
          },
          {
            selector: 'node[kind = "entity"]',
            style: {
              shape: "round-rectangle",
              width: (ele) => 28 + ele.data("report_count") * 6,
              height: (ele) => 28 + ele.data("report_count") * 6,
              "background-color": (ele) =>
                ENTITY_COLORS[ele.data("type")] || "#7a8f84",
            },
          },
          {
            selector: 'node[kind = "report"]',
            style: {
              shape: "ellipse",
              width: 18,
              height: 18,
              "background-color": (ele) =>
                STATUS_COLORS[ele.data("status")] || "#d9a441",
            },
          },
          {
            selector: "edge",
            style: { width: 1.5, "line-color": "#c5ccc3" },
          },
          {
            selector: "node:selected",
            style: { "border-width": 3, "border-color": "#172b35" },
          },
        ],
      });

      cy.on("tap", "node", (evt) => setSelected(evt.target.data()));
      cy.on("tap", (evt) => {
        if (evt.target === cy) setSelected(null);
      });

      cyRef.current = cy;
    }

    draw();

    return () => {
      cancelled = true;
    };
  }, [data, campaignId]);

  // Clean up the graph when leaving the page
  useEffect(() => {
    return () => {
      if (cyRef.current) {
        cyRef.current.destroy();
        cyRef.current = null;
      }
    };
  }, []);

  function chooseCampaign(id) {
    setCampaignId(id);
    setSelected(null);
  }

  function fitGraph() {
    if (cyRef.current) cyRef.current.fit(undefined, 30);
  }

  const campaigns = data?.campaigns || [];
  const hasGraph = !loading && !error && campaigns.length > 0;

  return (
    <main className="min-h-screen bg-[#f3f2ec] text-[#172b35]">
      <TopNav active="/campaigns" />

      <section className="max-w-7xl mx-auto px-6 md:px-12 pt-14 pb-20">
        <div className="flex items-center gap-3 mb-5">
          <span className="w-8 h-[2px] bg-[#d76b42]" />
          <p className="text-xs font-bold tracking-[3px] text-[#71817d]">
            CAMPAIGN INTELLIGENCE
          </p>
        </div>

        <h1 className="text-4xl md:text-6xl font-semibold tracking-[-2px] leading-[1.05]">
          Connected
          <span className="text-[#d76b42] italic font-normal"> reports.</span>
        </h1>
        <p className="mt-5 max-w-2xl text-[#66766f] leading-7 text-sm">
          Reports that share a number, website or page are grouped here. Click a
          node in the graph for details.
        </p>

        <div className="mt-6 p-4 bg-[#fbf3de] border border-[#efdcae] text-[#8a6212] text-xs leading-6 max-w-3xl">
          Connections come from unverified community reports. A shared number
          or page does not prove that anyone committed fraud.
        </div>

        {loading && (
          <p className="mt-8 text-sm text-[#66766f]">Loading campaigns...</p>
        )}

        {error && (
          <div className="mt-8 p-4 bg-[#fbeae4] border border-[#efc9bb] text-[#a63d1f] text-sm">
            {error}
          </div>
        )}

        {!loading && !error && campaigns.length === 0 && (
          <div className="mt-8 bg-white border border-[#e0e3dc] p-6 text-sm text-[#66766f] leading-7 max-w-3xl">
            No campaigns yet. A campaign appears when at least two reports
            mention the same phone number, website or page name.{" "}
            <Link href="/report" className="font-semibold text-[#d76b42] underline">
              Submit a report
            </Link>
            .
          </div>
        )}

        {hasGraph && (
          <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr] gap-6 mt-8">
            {/* Campaign list */}
            <div className="space-y-3">
              <button
                type="button"
                onClick={() => chooseCampaign("all")}
                className={`w-full text-left border p-4 text-sm font-semibold ${
                  campaignId === "all"
                    ? "bg-[#173b43] text-white border-[#173b43]"
                    : "bg-white border-[#e0e3dc] hover:border-[#d76b42]"
                }`}
              >
                All campaigns ({campaigns.length})
              </button>

              {campaigns.map((campaign) => (
                <button
                  key={campaign.id}
                  type="button"
                  onClick={() => chooseCampaign(campaign.id)}
                  className={`w-full text-left border p-4 ${
                    campaignId === campaign.id
                      ? "border-[#d76b42] bg-white"
                      : "border-[#e0e3dc] bg-white hover:border-[#d76b42]"
                  }`}
                >
                  <div className="flex justify-between items-start gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <Icon
                        name="link"
                        className="w-4 h-4 shrink-0 text-[#d76b42]"
                      />
                      <p className="font-semibold text-sm break-words">
                        {campaign.name}
                      </p>
                    </div>
                    <span
                      className={`text-[10px] font-bold px-2 py-1 ${
                        RISK_STYLES[campaign.risk_level] || RISK_STYLES.Low
                      }`}
                    >
                      {campaign.risk_level}
                    </span>
                  </div>
                  <p className="text-xs text-[#66766f] mt-2 leading-5">
                    {campaign.report_count} reports · {campaign.entity_count}{" "}
                    shared items
                    <br />
                    {countsText(campaign.status_counts)}
                    <br />
                    Last reported {formatDate(campaign.last_reported)}
                  </p>
                </button>
              ))}
            </div>

            {/* Graph + details */}
            <div className="space-y-4">
              <div className="bg-white border border-[#e0e3dc]">
                <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 border-b border-[#e9ebe6] text-xs text-[#66766f]">
                  <div className="flex flex-wrap items-center gap-4">
                    {Object.entries(ENTITY_LABELS).map(([key, label]) => (
                      <span key={key} className="flex items-center gap-2">
                        <span
                          className="inline-block w-3 h-3"
                          style={{ backgroundColor: ENTITY_COLORS[key] }}
                        />
                        {label}
                      </span>
                    ))}
                    <span className="flex items-center gap-2">
                      <span
                        className="inline-block w-3 h-3 rounded-full"
                        style={{ backgroundColor: STATUS_COLORS.Unverified }}
                      />
                      Report (unverified)
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={fitGraph}
                    className="border border-[#cbd3c9] px-3 py-1 font-semibold hover:border-[#d76b42] hover:text-[#d76b42]"
                  >
                    Fit to screen
                  </button>
                </div>

                <div
                  ref={containerRef}
                  className="w-full h-[480px]"
                  aria-label="Campaign graph showing reports connected to shared phone numbers, websites and page names"
                />
              </div>

              <div className="bg-white border border-[#e0e3dc] p-5 text-sm">
                {!selected && (
                  <p className="text-[#66766f]">
                    Click a node in the graph to see its details here. Scroll
                    to zoom and drag to move.
                  </p>
                )}

                {selected && selected.kind === "entity" && (
                  <div className="space-y-2">
                    <p className="text-[10px] tracking-[2px] font-bold text-[#d76b42]">
                      SHARED ITEM
                    </p>
                    <p className="font-semibold text-lg break-all">
                      {selected.value}
                    </p>
                    <p className="text-xs text-[#66766f]">
                      {ENTITY_LABELS[selected.type] || selected.type} ·
                      mentioned in {selected.report_count} report
                      {selected.report_count === 1 ? "" : "s"}
                    </p>
                  </div>
                )}

                {selected && selected.kind === "report" && (
                  <div className="space-y-2">
                    <p className="text-[10px] tracking-[2px] font-bold text-[#d76b42]">
                      COMMUNITY REPORT
                    </p>
                    <p className="font-semibold">{selected.scam_type}</p>
                    <p className="text-xs text-[#66766f] leading-6">
                      Status: {selected.status}
                      <br />
                      Platform: {selected.platform}
                      <br />
                      Identifier: {selected.identifier || "not provided"}
                      <br />
                      Reported on {formatDate(selected.created_at)}
                    </p>
                    <Link
                      href="/registry"
                      className="inline-block text-xs font-semibold text-[#d76b42] hover:underline"
                    >
                      Open the registry →
                    </Link>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </section>
    </main>
  );
}