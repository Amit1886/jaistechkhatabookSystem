import React from "react";
import { useErpStore } from "../../store/erpUiStore";
import { ERPCard } from "../../components/enterprise/DesignSystem";
import DynamicTable from "../../components/enterprise/DynamicTable";

export default function CRM360Page({ customerId }) {
  const live = useErpStore((state) => state.liveData) || {};
  const customer = live.customers?.find((c) => c.id == customerId);
  const lead = live.leads?.[0];
  const deals = live.deals || [];
  const interactions = live.interactions || [];
  const orders = live.orders || [];
  const payments = live.payments || [];
  const quotations = live.quotations || [];
  const followups = live.followups || [];

  return (
    <div className="crm-360 py-4">
      <style>{`
        .crm-360 .metric-card { border:1px solid #e4e7eb; border-radius:12px; background:#fff; }
        .crm-360 .metric-card:hover { box-shadow:0 4px 12px rgba(0,0,0,.06); }
        .crm-360 .hero-bar { background:linear-gradient(135deg,#13213d,#302060 60%,#0b7285); color:#fff; border-radius:14px; }
        .crm-360 .timeline { border-left:3px solid #6f42c1; padding-left:16px; margin-left:4px; }
        .crm-360 .badge { font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.025em; }
      `}</style>

      <div className="hero-bar p-4 mb-4">
        <div className="d-flex flex-wrap justify-content-between gap-3">
          <div>
            <h2 className="h3 mb-1">{customer?.name || "Customer"}</h2>
            <div className="opacity-75 small">
              {customer?.email || "—"} · {customer?.mobile || "—"}
              <span className="badge bg-light text-dark ms-2">{customer?.lifecycle_stage || "Customer"}</span>
            </div>
          </div>
          <div className="align-self-center d-flex gap-2">
            <a href={`mailto:${customer?.email}`} className="btn btn-light btn-sm">Email</a>
            <a href={`tel:${customer?.mobile}`} className="btn btn-light btn-sm">Call</a>
            <button className="btn btn-light btn-sm">WhatsApp</button>
          </div>
        </div>
      </div>

      <div className="row g-3 mb-4">
        <div className="col-6 col-md-3">
          <div className="metric-card p-3">
            <small className="text-muted">Lead Score</small>
            <div className="fw-bold">{lead?.score || "—"}/100</div>
          </div>
        </div>
        <div className="col-6 col-md-3">
          <div className="metric-card p-3">
            <small className="text-muted">Deals</small>
            <div className="fw-bold">{deals.length}</div>
          </div>
        </div>
        <div className="col-6 col-md-3">
          <div className="metric-card p-3">
            <small className="text-muted">Orders</small>
            <div className="fw-bold">{orders.length}</div>
          </div>
        </div>
        <div className="col-6 col-md-3">
          <div className="metric-card p-3">
            <small className="text-muted">Payments</small>
            <div className="fw-bold">{payments.length}</div>
          </div>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-xl-8">
          <ERPCard title="Activity Timeline">
            <div className="timeline">
              {interactions.map((item) => (
                <div key={item.id} className="mb-3">
                  <div className="d-flex justify-content-between">
                    <strong className="text-capitalize">{item.channel || "Note"} · {item.subject || "Activity"}</strong>
                    <small className="text-muted">{item.created_at?.slice(0, 16) || "—"}</small>
                  </div>
                  <p className="text-muted small mb-0">{item.body || ""}</p>
                  {item.metadata?.meeting_url && (
                    <a href={item.metadata.meeting_url} target="_blank" className="btn btn-sm btn-outline-primary">Join Video</a>
                  )}
                </div>
              ))}
              {interactions.length === 0 && <p className="text-muted">No interactions yet.</p>}
            </div>
          </ERPCard>

          <ERPCard title="Follow-ups" className="mt-3">
            {followups.map((fu) => (
              <div key={fu.id} className="d-flex justify-content-between border-bottom py-2">
                <div>
                  <strong>{fu.title}</strong><br/>
                  <small className="text-muted">{fu.due_at?.slice(0, 16) || "—"}</small>
                </div>
                {fu.completed_at ? <span className="badge bg-success">Done</span> : <span className="badge bg-warning">Open</span>}
              </div>
            ))}
            {followups.length === 0 && <p className="text-muted">No follow-ups.</p>}
          </ERPCard>
        </div>

        <div className="col-xl-4">
          <ERPCard title="Commercial">
            <div className="d-flex justify-content-between py-2 border-bottom">
              <span>Quotations</span><strong>{quotations.length}</strong>
            </div>
            <div className="d-flex justify-content-between py-2 border-bottom">
              <span>Total Order Value</span>
              <strong>₹{orders.reduce((s, o) => s + Number(o.total_amount || o.amount || 0), 0).toFixed(0)}</strong>
            </div>
            <div className="d-flex justify-content-between py-2">
              <span>Payments Received</span>
              <strong>₹{payments.reduce((s, p) => s + Number(p.amount || 0), 0).toFixed(0)}</strong>
            </div>
          </ERPCard>

          {lead && (
            <ERPCard title="Lead Details" className="mt-3">
              <p><span className="text-muted">Source:</span> <strong>{lead.source || "—"}</strong></p>
              <p><span className="text-muted">Status:</span> <strong>{lead.status || "—"}</strong></p>
              <p><span className="text-muted">Campaign:</span> <strong>{lead.campaign?.name || "—"}</strong></p>
              <p><span className="text-muted">Assigned To:</span> <strong>{lead.assigned_to?.username || "—"}</strong></p>
            </ERPCard>
          )}

          <ERPCard title="Quick Actions" className="mt-3">
            <div className="d-grid gap-2">
              <button className="btn btn-outline-primary btn-sm">Create Quotation</button>
              <button className="btn btn-outline-dark btn-sm">Create Order</button>
              <button className="btn btn-outline-success btn-sm">Schedule Follow-up</button>
              <button className="btn btn-outline-secondary btn-sm">Log Activity</button>
            </div>
          </ERPCard>
        </div>
      </div>

      <ERPCard title="Deals" className="mt-3">
        <DynamicTable title="Deals" rows={deals} />
      </ERPCard>
    </div>
  );
}
