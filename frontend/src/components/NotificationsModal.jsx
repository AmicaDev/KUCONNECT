import React, { useEffect, useState } from "react";
import { Bell, Check, Trash2, X } from "lucide-react";
import { api } from "../api";

export default function NotificationsModal({ open, onClose }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const list = await api.getNotifications();
      setItems(Array.isArray(list) ? list : []);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) load();
  }, [open]);

  if (!open) return null;

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div
        className="ku-modal-box"
        onClick={(e) => e.stopPropagation()}
        style={{ maxWidth: 520, maxHeight: "85vh", display: "flex", flexDirection: "column" }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Bell size={18} color="#4b6bfb" />
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Notifications ({items.length})</h3>
          </div>
          <button type="button" className="msg-icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <div style={{ overflowY: "auto", display: "flex", flexDirection: "column", gap: 8, flex: 1 }}>
          {loading ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)" }}>Loading notifications...</p>
          ) : items.length === 0 ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)" }}>No notifications right now.</p>
          ) : (
            items.map((n) => (
              <div
                key={n.id}
                style={{
                  padding: "10px 12px",
                  borderRadius: 12,
                  background: n.is_read ? "var(--bg-surface-alt)" : "rgba(75,107,251,0.08)",
                  border: "1px solid var(--border-color)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                  <div>
                    <div style={{ fontSize: 11, fontWeight: 800, color: "#0d9488", textTransform: "uppercase" }}>
                      {(n.category || "SYSTEM").replace(/_/g, " ")}
                    </div>
                    <strong style={{ fontSize: 13.5 }}>{n.title}</strong>
                  </div>
                  <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={async () => {
                          await api.markNotificationRead(n.id);
                          setItems((prev) => prev.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)));
                        }}
                        className="msg-icon-btn"
                        title="Mark as read"
                      >
                        <Check size={14} color="#059669" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={async () => {
                        await api.deleteNotification(n.id);
                        setItems((prev) => prev.filter((x) => x.id !== n.id));
                      }}
                      className="msg-icon-btn"
                      title="Delete notification"
                      style={{ color: "var(--danger)" }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
                <p style={{ margin: "6px 0 4px", fontSize: 12.5, color: "var(--text-secondary)", whiteSpace: "pre-wrap" }}>
                  {n.message}
                </p>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                  {new Date(n.created_at).toLocaleString()}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
