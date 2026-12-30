import React from "react";
import { useErpStore } from "../../store/erpUiStore";
import { ERPCard } from "../../components/enterprise/DesignSystem";
import DynamicTable from "../../components/enterprise/DynamicTable";

const money = (value) => `Rs ${Number(value || 0).toLocaleString("en-IN")}`;

export default function CRM360Page({ customerId }) {
  const live = useErpStore((state) => state.liveData) || {};
  const customer = (live.customers || []).find((item) => String(item.id) === String(customerId));
  const leads = live.leads || [];
  const lead = customer && (leads.find((item) => item.mobile && item.mobile === customer.mobile) || leads.find((item) => item.email && item.email === customer.email));
  const deals = live.deals || [];
  const interactions = live.interactions || [];
  const followups = live.followups || [];
  const orders = (live.orders || []).filter((item) => !customer?.name || item.customer === customer.name);
  const payments = live.payments || [];
  const quotations = live.quotations || [];
  const insight = live.crm_insight || {};
  const displayName = customer?.name || lead?.name || "Customer";

  return (
    <div className="crm-360 py-4">
      <style>{`.crm-360 .metric-card{border:1px solid #e4e7eb;border-radius:12px;background:#fff;transition:box-shadow .18s ease,transform .18s ease}.crm-360 .metric-card:hover{box-shadow:0 4px 12px rgba(0,0,0,.06);transform:translateY(-1px)}.crm-360 .hero-bar{background:linear-gradient(135deg,#13213d,#302060 60%,#0b7285);color:#fff;border-radius:14px}.crm-360 .timeline{border-left:3px solid #6f42c1;padding-left:16px;margin-left:4px}.crm-360 .badge{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.025em}.crm-360 .detail-row{display:flex;justify-content:space-between;gap:12px;padding:.55rem 0;border-bottom:1px solid #eef0f3}.crm-360 .detail-row:last-child{border-bottom:0}`}</style>

      <div className="hero-bar p-4 mb-4">
        <div className="d-flex flex-wrap justify-content-between gap-3">
          <div><span className="text-uppercase small opacity-75">CRM 360 · Live customer profile</span><h2 className="h3 mb-1 mt-1">{displayName}</h2><div className="opacity-75 small">{customer?.email || lead?.email || "—"} · {customer?.mobile || lead?.mobile || "—"}<span className="badge bg-light text-dark ms-2">{customer?.lifecycle_stage || lead?.status || "Customer"}</span></div></div>
          <div className="align-self-center d-flex flex-wrap gap-2">{(customer?.email || lead?.email) && <a href={`mailto:${customer?.email || lead?.email}`} className="btn btn-light btn-sm">Email</a>}{(customer?.mobile || lead?.mobile) && <a href={`tel:${customer?.mobile || lead?.mobile}`} className="btn btn-light btn-sm">Call</a>}<a href="/crm/leads/" className="btn btn-light btn-sm">Lead Inbox</a></div>
        </div>
      </div>

      <div className="row g-3 mb-4"><Metric label="Lead Score" value={`${lead?.score ?? insight.score ?? "—"}/100`} tone="text-danger" /><Metric label="Deals" value={deals.length} /><Metric label="Orders" value={orders.length} /><Metric label="Payments" value={payments.length} /></div>

      <div className="row g-3"><div className="col-xl-8">
        <ERPCard title="Activity Timeline"><div className="timeline">{interactions.map((item) => <div key={item.id} className="mb-3"><div className="d-flex justify-content-between gap-2"><strong className="text-capitalize">{item.channel || "Note"} · {item.subject || "Activity"}</strong><small className="text-muted text-nowrap">{item.created_at?.slice(0, 16) || "—"}</small></div><p className="text-muted small mb-0">{item.body || "Activity recorded in CRM."}</p></div>)}{lead && <div><strong>Lead captured</strong><p className="text-muted small mb-0">{lead.source} · {lead.created_at?.slice(0, 16) || "—"}</p></div>}{!interactions.length && !lead && <p className="text-muted mb-0">No interactions yet.</p>}</div></ERPCard>
        <ERPCard title="Follow-ups" className="mt-3">{followups.map((followup) => <div key={followup.id} className="d-flex justify-content-between border-bottom py-2 gap-3"><div><strong>{followup.title}</strong><br /><small className="text-muted">{followup.due_at?.slice(0, 16) || "—"}</small></div>{followup.completed_at ? <span className="badge bg-success align-self-center">Done</span> : <span className="badge bg-warning text-dark align-self-center">Open</span>}</div>)}{!followups.length && <p className="text-muted mb-0">No follow-ups scheduled.</p>}</ERPCard>
      </div><div className="col-xl-4">
          <ERPCard title="Commercial"><div className="detail-row"><span>Quotations</span><strong>{quotations.length}</strong></div><div className="detail-row"><span>Total Order Value</span><strong>{money(orders.reduce((sum, item) => sum + Number(item.amount || item.total_amount || 0), 0))}</strong></div><div className="detail-row"><span>Payments Received</span><strong>{money(payments.reduce((sum, item) => sum + Number(item.amount || 0), 0))}</strong></div></ERPCard>
          {lead && <ERPCard title="Lead Details" className="mt-3"><div className="detail-row"><span className="text-muted">Source</span><strong>{lead.source || "—"}</strong></div><div className="detail-row"><span className="text-muted">Campaign</span><strong>{lead.campaign || "—"}</strong></div><div className="detail-row"><span className="text-muted">Ad Set / Ad</span><strong>{lead.ad_set || "—"} / {lead.ad || "—"}</strong></div><div className="detail-row"><span className="text-muted">UTM</span><strong>{lead.utm_source || "—"} / {lead.utm_campaign || "—"}</strong></div><div className="detail-row"><span className="text-muted">Priority</span><strong>{lead.priority || "normal"}</strong></div></ERPCard>}
          <ERPCard title="AI CRM Insight" className="mt-3"><div className="detail-row"><span>Intent</span><strong className="text-success">{insight.intent || "Developing"}</strong></div><div className="detail-row"><span>Best channel</span><strong>{insight.channel || "Phone / Email"}</strong></div><div className="detail-row"><span>Next best action</span><strong>{insight.next_action || "Capture the first lead"}</strong></div></ERPCard>
          <ERPCard title="Quick Actions" className="mt-3"><div className="d-grid gap-2"><a className="btn btn-outline-primary btn-sm" href="/crm/leads/">Manage Leads</a><a className="btn btn-outline-success btn-sm" href="/crm/followups/">Schedule Follow-up</a><a className="btn btn-outline-dark btn-sm" href="/marketing/">Open Marketing</a></div></ERPCard>
        </div></div>

      <ERPCard title="Deals" className="mt-3"><DynamicTable title="Deals" rows={deals} /></ERPCard>
    </div>
  );
}

function Metric({ label, value, tone = "" }) {
  return <div className="col-6 col-md-3"><div className="metric-card p-3"><small className="text-muted">{label}</small><div className={`fw-bold ${tone}`}>{value}</div></div></div>;
}