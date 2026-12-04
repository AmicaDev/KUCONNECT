import React, { useEffect, useState } from "react";
import { Shield, Search } from "lucide-react";
import { api } from "../api";

const ROLES = ["STUDENT", "LECTURER", "STAFF", "MODERATOR", "KNOWLEDGE_ADMIN", "ADMIN"];

export function AdminUsersPage() {
  const [users, setUsers] = useState([]);
  const [q, setQ] = useState("");
  const [error, setError] = useState("");

  const loadUsers = async (query = q) => {
    setError("");
    try {
      const data = await api.getAdminUsers(query);
      setUsers(Array.isArray(data) ? data : data?.results || []);
    } catch (err) {
      setError(err.message || "Admin access required.");
    }
  };

  useEffect(() => {
    loadUsers("");
  }, []);

  const handleUpdate = async (id, patch) => {
    try {
      const updated = await api.updateAdminUser(id, patch);
      setUsers((prev) => prev.map((u) => (u.id === id ? updated : u)));
    } catch (err) {
      setError(err.message || "Could not update user.");
    }
  };

  return (
    <div className="ku-container">
      <div className="ku-card">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "12px", marginBottom: "18px" }}>
          <h1 style={{ margin: 0, fontSize: "20px", fontWeight: 800, display: "flex", alignItems: "center", gap: "8px" }}>
            <Shield size={20} color="#4b6bfb" /> User Management
          </h1>
          <div className="msg-search-input-wrap" style={{ width: "260px" }}>
            <Search size={15} color="#64748b" />
            <input
              type="text"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                loadUsers(e.target.value);
              }}
              placeholder="Search users..."
            />
          </div>
        </div>

        {error && <p style={{ color: "var(--danger)", fontSize: "13px" }}>{error}</p>}

        <div className="ku-table-wrap">
          <table className="ku-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Verified</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>
                    <div style={{ fontWeight: 700 }}>{u.display_name}</div>
                    <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{u.username}</div>
                  </td>
                  <td>{u.email}</td>
                  <td>
                    <select
                      value={u.role}
                      onChange={(e) => handleUpdate(u.id, { role: e.target.value })}
                      style={{ padding: "5px 8px", borderRadius: "8px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>{r}</option>
                      ))}
                    </select>
                  </td>
                  <td>{u.email_verified ? "Verified" : "Pending"}</td>
                  <td>
                    <button
                      type="button"
                      onClick={() => handleUpdate(u.id, { is_active: !u.is_active })}
                      style={{
                        padding: "5px 10px",
                        borderRadius: "8px",
                        border: "none",
                        fontSize: "12px",
                        fontWeight: 700,
                        background: u.is_active ? "rgba(16, 185, 129, 0.15)" : "rgba(220, 38, 38, 0.15)",
                        color: u.is_active ? "#059669" : "#dc2626",
                      }}
                    >
                      {u.is_active ? "Active" : "Suspended"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
