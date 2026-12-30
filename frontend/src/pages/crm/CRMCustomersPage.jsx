import React, { useState, useEffect, useCallback, useRef } from "react";
import { crmApi } from "../../services/enterpriseApi";
import CRM360Page from "./CRM360Page";

const LIFECYCLE = ["lead","prospect","active","customer","churned","suspended"];
const LC_COLOR = { lead:"#3b82f6",prospect:"#8b5cf6",active:"#10b981",customer:"#059669",churned:"#6b7280",suspended:"#ef4444" };

function LcBadge({ val }) {
  const c = LC_COLOR[val] || "#6b7280";
  return <span style={{ background:c+"22",color:c,borderRadius:20,padding:"2px 10px",fontSize:11,fontWeight:700,textTransform:"uppercase",letterSpacing:".04em" }}>{val||"—"}</span>;
}

export default function CRMCustomersPage() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [selected, setSelected] = useState(null);
  const [view360, setView360] = useState(false);
  const timer = useRef(null);

  const fetchCustomers = useCallback(async (q, stage) => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ ordering: "-id" });
      if (q) params.set("q", q);
      if (stage) params.set("lifecycle_stage", stage);
      const data = await crmApi.customers(params.toString());
      setCustomers(data?.results || data || []);
    } catch (err) {
      setError("Failed to load customers: " + (err.message || ""));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => fetchCustomers(search, stageFilter), 350);
    return () => clearTimeout(timer.current);
  }, [search, stageFilter, fetchCustomers]);

  if (view360 && selected) {
    return (
      <div>
        <button onClick={() => setView360(false)} style={{ border:"none",background:"none",color:"#8b5cf6",fontWeight:700,cursor:"pointer",fontSize:13,padding:"8px 0",marginBottom:8 }}>
          ← Back to Customers
        </button>
        <CRM360Page customerId={selected.id} />
      </div>
    );
  }

  return (
    <div style={{ display:"flex",gap:0,height:"calc(100vh - 120px)",fontFamily:"Inter,system-ui,sans-serif" }}>
      <style>{`
        .cust-list{flex:1;overflow-y:auto;border-right:1px solid #e8ecf3}
        .cust-item{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid #f0f2f7;cursor:pointer;transition:background .12s}
        .cust-item:hover,.cust-item.active{background:#f8f7ff}
        .cust-item.active{border-right:3px solid #8b5cf6}
        .cust-detail{width:380px;overflow-y:auto;padding:20px 22px;background:#fafbfc}
        .detail-row{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #f0f2f7;font-size:13px}
        .detail-row:last-child{border-bottom:none}
        .crm-btn{border:none;border-radius:8px;padding:8px 16px;font-weight:600;font-size:13px;cursor:pointer;transition:all .15s}
        .crm-btn-primary{background:#8b5cf6;color:#fff}
        .crm-btn-primary:hover{background:#7c3aed}
        .crm-input{width:100%;border:1.5px solid #e0e4ea;border-radius:8px;padding:7px 12px;font-size:13px;outline:none}
        .crm-input:focus{border-color:#8b5cf6;box-shadow:0 0 0 3px rgba(139,92,246,.12)}
        .crm-select{width:100%;border:1.5px solid #e0e4ea;border-radius:8px;padding:7px 12px;font-size:13px;outline:none;background:#fff}
        .crm-select:focus{border-color:#8b5cf6}
      `}</style>

      {/* Left: customer list */}
      <div className="cust-list">
        <div style={{ padding:"14px 16px",borderBottom:"2px solid #e8ecf3",background:"#fff",position:"sticky",top:0,zIndex:10 }}>
          <div style={{ display:"flex",gap:8 }}>
            <input className="crm-input" style={{ flex:1 }} placeholder="Search name, email…" value={search} onChange={(e) => setSearch(e.target.value)} />
            <select className="crm-select" style={{ width:140 }} value={stageFilter} onChange={(e) => setStageFilter(e.target.value)}>
              <option value="">All Stages</option>
              {LIFECYCLE.map((s) => <option key={s} value={s}>{s.charAt(0).toUpperCase()+s.slice(1)}</option>)}
            </select>
          </div>
          <div style={{ marginTop:8,fontSize:12,color:"#6b7280" }}>
            {loading ? "Loading…" : `${customers.length} customer${customers.length !== 1 ? "s" : ""}`}
          </div>
        </div>

        {error && <div style={{ padding:12,background:"#fef2f2",color:"#dc2626",fontSize:13 }}>{error}</div>}

        {customers.map((c) => {
          const initials = (c.name || "?").split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase();
          const col = LC_COLOR[c.lifecycle_stage] || "#8b5cf6";
          return (
            <div key={c.id} className={`cust-item${selected?.id === c.id ? " active" : ""}`} onClick={() => { setSelected(c); setView360(false); }}>
              <div style={{ width:36,height:36,borderRadius:"50%",background:col+"22",color:col,display:"flex",alignItems:"center",justifyContent:"center",fontWeight:700,fontSize:14,flexShrink:0 }}>{initials}</div>
              <div style={{ flex:1,minWidth:0 }}>
                <div style={{ fontWeight:600,fontSize:13,whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis" }}>{c.name || "—"}</div>
                <div style={{ fontSize:11,color:"#9ca3af" }}>{c.email || c.mobile || "—"}</div>
              </div>
              <LcBadge val={c.lifecycle_stage} />
            </div>
          );
        })}
        {!loading && !customers.length && <div style={{ textAlign:"center",padding:40,color:"#9ca3af" }}>No customers found.</div>}
      </div>

      {/* Right: customer detail */}
      {selected ? (
        <div className="cust-detail">
          <div style={{ display:"flex",justifyContent:"space-between",alignItems:"center",marginBottom:16 }}>
            <h3 style={{ margin:0,fontSize:16,fontWeight:800,color:"#1e1b3d" }}>{selected.name}</h3>
            <button className="crm-btn crm-btn-primary" style={{ padding:"7px 14px",fontSize:12 }} onClick={() => setView360(true)}>
              🔍 Open 360°
            </button>
          </div>
          <div style={{ marginBottom:16 }}>
            <LcBadge val={selected.lifecycle_stage} />
          </div>
          {[
            ["Email", selected.email],
            ["Mobile", selected.mobile],
            ["Lifecycle", selected.lifecycle_stage],
            ["Last Contacted", selected.last_contacted_at ? new Date(selected.last_contacted_at).toLocaleDateString("en-IN") : "Never"],
          ].map(([label, val]) => (
            <div key={label} className="detail-row">
              <span style={{ color:"#6b7280" }}>{label}</span>
              <strong>{val || "—"}</strong>
            </div>
          ))}

          <div style={{ marginTop:20, padding:14, background:"#f4f1ff", borderRadius:12, border:"1px solid #e0d7ff" }}>
            <div style={{ fontSize:13, fontWeight:700, color:"#8b5cf6", marginBottom:8 }}>🔍 Open CRM 360° View</div>
            <p style={{ fontSize:12, color:"#6b7280", margin:"0 0 10px" }}>See full customer journey — leads, deals, orders, payments, interactions, and AI insights in one unified view.</p>
            <button className="crm-btn crm-btn-primary" style={{ width:"100%" }} onClick={() => setView360(true)}>
              Launch Customer 360°
            </button>
          </div>

          <div style={{ marginTop:16 }}>
            <div style={{ fontSize:12,color:"#6b7280",fontWeight:600,marginBottom:8 }}>Update lifecycle:</div>
            <div style={{ display:"flex",flexWrap:"wrap",gap:6 }}>
              {LIFECYCLE.filter((s) => s !== selected.lifecycle_stage).map((s) => {
                const col = LC_COLOR[s];
                return (
                  <button key={s} onClick={async () => {
                    try {
                      await crmApi.updateCustomer(selected.id, { lifecycle_stage: s });
                      setSelected((prev) => ({ ...prev, lifecycle_stage: s }));
                      setCustomers((prev) => prev.map((c) => c.id === selected.id ? { ...c, lifecycle_stage: s } : c));
                    } catch (err) { alert("Update failed: " + err.message); }
                  }}
                    style={{ background:col+"22",color:col,border:"1px solid "+col+"44",borderRadius:16,padding:"4px 12px",fontSize:12,fontWeight:600,cursor:"pointer" }}>
                    → {s}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      ) : (
        <div style={{ width:360,display:"flex",alignItems:"center",justifyContent:"center",color:"#9ca3af",fontSize:14,flexDirection:"column",gap:8,background:"#fafbfc" }}>
          <div style={{ fontSize:36 }}>👥</div>
          <div style={{ fontWeight:600 }}>Select a customer to view details</div>
          <div style={{ fontSize:12 }}>Or open their 360° profile</div>
        </div>
      )}
    </div>
  );
}
