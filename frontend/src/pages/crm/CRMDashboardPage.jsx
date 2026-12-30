import React, { useState, useEffect, useCallback } from "react";
import { crmApi } from "../../services/enterpriseApi";

const money = (v) => `Rs ${Number(v || 0).toLocaleString("en-IN")}`;
const LEAD_STATUS = {
  new: { bg: "#3b82f6", label: "New" },
  hot: { bg: "#ef4444", label: "Hot" },
  warm: { bg: "#f59e0b", label: "Warm" },
  qualified: { bg: "#8b5cf6", label: "Qualified" },
  won: { bg: "#10b981", label: "Won" },
  lost: { bg: "#6b7280", label: "Lost" },
};

function StatusBadge({ val }) {
  const cfg = LEAD_STATUS[val] || { bg: "#6b7280", label: val || "—" };
  return (
    <span style={{ background: cfg.bg + "22", color: cfg.bg, borderRadius: 20, padding: "2px 10px", fontSize: 11, fontWeight: 700, letterSpacing: ".04em", textTransform: "uppercase" }}>
      {cfg.label}
    </span>
  );
}

export default function CRMDashboardPage({ onNavigate }) {
  const [leads, setLeads] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [deals, setDeals] = useState([]);
  const [followups, setFollowups] = useState([]);
  const [pipelines, setPipelines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [leadsData, custData, dealsData, fupData, pipeData] = await Promise.allSettled([
        crmApi.leads("is_archived=false&ordering=-created_at"),
        crmApi.customers("ordering=-id"),
        crmApi.deals("ordering=-created_at"),
        crmApi.followups("completed_at__isnull=true&ordering=due_at"),
        crmApi.pipelines(),
      ]);
      if (leadsData.status === "fulfilled") setLeads(leadsData.value?.results || leadsData.value || []);
      if (custData.status === "fulfilled") setCustomers(custData.value?.results || custData.value || []);
      if (dealsData.status === "fulfilled") setDeals(dealsData.value?.results || dealsData.value || []);
      if (fupData.status === "fulfilled") setFollowups(fupData.value?.results || fupData.value || []);
      if (pipeData.status === "fulfilled") setPipelines(pipeData.value?.results || pipeData.value || []);
    } catch (err) {
      setError("Failed to load CRM data: " + (err.message || ""));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  const funnel = ["new", "hot", "warm", "qualified", "won", "lost"].map((s) => ({
    status: s, count: leads.filter((l) => l.status === s).length, ...LEAD_STATUS[s],
  }));
  const won = leads.filter((l) => l.status === "won").length;
  const lost = leads.filter((l) => l.status === "lost").length;
  const convRate = (won + lost) > 0 ? ((won / (won + lost)) * 100).toFixed(1) : "0";
  const totalDealValue = deals.reduce((s, d) => s + Number(d.value || 0), 0);
  const openFollowups = followups.filter((f) => !f.completed_at).length;
  const nav = (tab) => onNavigate && onNavigate(tab);

  if (loading) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: 300, gap: 12 }}>
      <div style={{ width: 32, height: 32, border: "3px solid #8b5cf6", borderTopColor: "transparent", borderRadius: "50%", animation: "spin 1s linear infinite" }} />
      <span style={{ color: "#8b5cf6", fontWeight: 600 }}>Loading CRM data…</span>
      <style>{"@keyframes spin{to{transform:rotate(360deg)}}"}</style>
    </div>
  );

  return (
    <div style={{ padding: "4px 0", fontFamily: "Inter,system-ui,sans-serif" }}>
      <style>{`
        .crmdb-hero{background:linear-gradient(135deg,#13213d 0%,#302060 60%,#0b7285 100%);border-radius:18px;color:#fff;padding:24px 28px;margin-bottom:20px;position:relative;overflow:hidden}
        .crmdb-hero::before{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at 80% 40%,rgba(139,92,246,.35),transparent 60%);pointer-events:none}
        .crmdb-card{background:#fff;border-radius:14px;border:1px solid #e8ecf3;padding:18px 20px}
        .crmdb-stat{background:#fff;border-radius:12px;border:1px solid #e8ecf3;padding:14px 16px;cursor:pointer;transition:box-shadow .18s,transform .18s}
        .crmdb-stat:hover{box-shadow:0 6px 18px rgba(139,92,246,.14);transform:translateY(-2px)}
        .crmdb-lead-row{display:flex;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid #f0f2f7;transition:background .12s;border-radius:6px}
        .crmdb-lead-row:last-child{border-bottom:none}
        .crmdb-lead-row:hover{background:#f9f7ff;padding-left:6px}
        .crmdb-avatar{width:34px;height:34px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;flex-shrink:0}
        .crmdb-nav-btn{background:none;border:1.5px solid #8b5cf6;color:#8b5cf6;border-radius:8px;padding:7px 16px;font-weight:600;font-size:13px;cursor:pointer;transition:all .15s}
        .crmdb-nav-btn:hover{background:#8b5cf6;color:#fff}
        .crmdb-empty{text-align:center;padding:28px;color:#9ca3af;font-size:13px}
        .crmdb-section-title{font-size:14px;font-weight:700;color:#1e1b3d;margin-bottom:12px;display:flex;align-items:center;justify-content:space-between}
      `}</style>

      {/* Hero */}
      <div className="crmdb-hero">
        <div style={{ position: "relative", zIndex: 1 }}>
          <div style={{ fontSize: 11, opacity: .7, textTransform: "uppercase", letterSpacing: ".09em", marginBottom: 3 }}>Advanced CRM • Live Intelligence</div>
          <h2 style={{ margin: "0 0 4px", fontSize: 22, fontWeight: 800 }}>CRM Command Center</h2>
          <p style={{ margin: "0 0 16px", opacity: .8, fontSize: 13 }}>Leads · Customers · Deals · Pipeline · Interactions — unified</p>
          <div style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
            {[
              { label: "Leads", val: leads.length, color: "#60a5fa" },
              { label: "Customers", val: customers.length, color: "#a78bfa" },
              { label: "Open Deals", val: deals.filter((d) => !d.is_won && !d.is_lost).length, color: "#34d399" },
              { label: "Conv. Rate", val: `${convRate}%`, color: "#fbbf24" },
              { label: "Pipeline", val: money(totalDealValue), color: "#f87171" },
            ].map((m) => (
              <div key={m.label} style={{ textAlign: "center", minWidth: 80 }}>
                <div style={{ fontSize: 20, fontWeight: 800, color: m.color }}>{m.val}</div>
                <div style={{ fontSize: 10, opacity: .7, textTransform: "uppercase", letterSpacing: ".05em" }}>{m.label}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {error && <div style={{ background: "#fef2f2", border: "1px solid #fca5a5", borderRadius: 10, padding: "10px 14px", color: "#dc2626", marginBottom: 16, fontSize: 13 }}>{error}</div>}

      {/* Quick nav */}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 18 }}>
        {[
          { key: "leads", label: "Lead Inbox", icon: "🎯", count: leads.length },
          { key: "customers", label: "Customers", icon: "👥", count: customers.length },
          { key: "deals", label: "Deals", icon: "💼", count: deals.length },
          { key: "followups", label: "Follow-ups", icon: "📅", count: openFollowups },
        ].map((item) => (
          <button key={item.key} className="crmdb-nav-btn" onClick={() => nav(item.key)}>
            {item.icon} {item.label}
            <span style={{ background: "rgba(139,92,246,.15)", borderRadius: 10, padding: "1px 8px", marginLeft: 6, fontSize: 11 }}>{item.count}</span>
          </button>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(300px,1fr))", gap: 16, marginBottom: 18 }}>
        {/* Lead Funnel */}
        <div className="crmdb-card">
          <div className="crmdb-section-title"><span>🔻 Lead Funnel</span><small style={{ color: "#6b7280", fontWeight: 400 }}>Conv: {convRate}%</small></div>
          {funnel.map((f) => (
            <div key={f.status} style={{ marginBottom: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, fontWeight: 500, marginBottom: 3 }}>
                <span style={{ color: f.bg }}>{f.label}</span>
                <span style={{ fontWeight: 700 }}>{f.count}</span>
              </div>
              <div style={{ background: "#f0f2f7", borderRadius: 4, height: 7, overflow: "hidden" }}>
                <div style={{ background: f.bg, height: "100%", borderRadius: 4, width: `${leads.length ? (f.count / leads.length) * 100 : 0}%`, transition: "width .4s" }} />
              </div>
            </div>
          ))}
        </div>

        {/* Pipeline Overview */}
        <div className="crmdb-card">
          <div className="crmdb-section-title"><span>📊 Pipelines</span><button className="crmdb-nav-btn" style={{ fontSize: 11, padding: "4px 10px" }} onClick={() => nav("deals")}>Kanban →</button></div>
          {pipelines.length ? pipelines.map((p) => {
            const pDeals = deals.filter((d) => d.pipeline === p.id);
            const val = pDeals.reduce((s, d) => s + Number(d.value || 0), 0);
            const pWon = pDeals.filter((d) => d.is_won).length;
            return (
              <div key={p.id} style={{ marginBottom: 12, paddingBottom: 10, borderBottom: "1px solid #f0f2f7" }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, fontWeight: 600 }}>
                  <span>{p.name}</span>
                  <span style={{ color: "#8b5cf6" }}>{money(val)}</span>
                </div>
                <div style={{ fontSize: 11, color: "#6b7280", marginTop: 2 }}>{pDeals.length} deals · {pWon} won</div>
              </div>
            );
          }) : <div className="crmdb-empty">No pipelines yet.</div>}
        </div>

        {/* Open Follow-ups */}
        <div className="crmdb-card">
          <div className="crmdb-section-title"><span>📅 Open Tasks ({openFollowups})</span></div>
          {followups.length ? followups.slice(0, 7).map((fup) => {
            const overdue = new Date(fup.due_at) < new Date() && !fup.completed_at;
            return (
              <div key={fup.id} style={{ padding: "8px 0", borderBottom: "1px solid #f0f2f7", display: "flex", justifyContent: "space-between", gap: 8, alignItems: "flex-start" }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: overdue ? "#ef4444" : "#1e1b3d", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{fup.title}</div>
                  <div style={{ fontSize: 11, color: "#9ca3af" }}>{new Date(fup.due_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}</div>
                </div>
                {overdue && <span style={{ fontSize: 10, fontWeight: 700, color: "#ef4444", border: "1px solid #ef4444", borderRadius: 8, padding: "2px 6px", flexShrink: 0 }}>OVERDUE</span>}
              </div>
            );
          }) : <div className="crmdb-empty">No open follow-ups! 🎉</div>}
        </div>
      </div>

      {/* Recent Leads */}
      <div className="crmdb-card">
        <div className="crmdb-section-title"><span>🎯 Recent Leads</span><button className="crmdb-nav-btn" style={{ fontSize: 11, padding: "4px 10px" }} onClick={() => nav("leads")}>View all →</button></div>
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: "2px solid #f0f2f7" }}>
                {["Lead", "Source", "Status", "Score", "Assigned", "Created"].map((h) => (
                  <th key={h} style={{ padding: "8px 12px", textAlign: "left", fontWeight: 700, fontSize: 11, color: "#6b7280", textTransform: "uppercase", letterSpacing: ".04em", background: "#fafbfc" }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {leads.slice(0, 10).map((lead) => (
                <tr key={lead.id} style={{ borderBottom: "1px solid #f4f5f7" }}>
                  <td style={{ padding: "10px 12px" }}>
                    <div style={{ fontWeight: 600 }}>{lead.name || "—"}</div>
                    <div style={{ fontSize: 11, color: "#9ca3af" }}>{lead.mobile || lead.email || "—"}</div>
                  </td>
                  <td style={{ padding: "10px 12px", color: "#6b7280" }}>{lead.source || "—"}</td>
                  <td style={{ padding: "10px 12px" }}><StatusBadge val={lead.status} /></td>
                  <td style={{ padding: "10px 12px", fontWeight: 700, color: "#8b5cf6" }}>{lead.score || 0}/100</td>
                  <td style={{ padding: "10px 12px", color: "#6b7280" }}>{lead.assigned_to_name || lead.assigned_to || "Unassigned"}</td>
                  <td style={{ padding: "10px 12px", color: "#9ca3af", fontSize: 11 }}>{lead.created_at ? new Date(lead.created_at).toLocaleDateString("en-IN") : "—"}</td>
                </tr>
              ))}
              {!leads.length && <tr><td colSpan={6} style={{ textAlign: "center", padding: 24, color: "#9ca3af" }}>No leads yet. Add your first lead!</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
