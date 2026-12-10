import React, { useState } from "react";
import { Calculator, Plus, Trash2, X } from "lucide-react";
import { api } from "../api";

const GRADE_OPTIONS = ["A", "B+", "B", "C+", "C", "D+", "D", "F"];

export default function CgpaSimulatorModal({ open, onClose }) {
  const [currentCgpa, setCurrentCgpa] = useState("3.40");
  const [completedCu, setCompletedCu] = useState("45");
  const [courses, setCourses] = useState([
    { name: "Data Structures & Algorithms", credit_units: 4, grade: "B+", is_retake: false, previous_gp: 0 },
    { name: "Database Systems", credit_units: 3, grade: "A", is_retake: false, previous_gp: 0 },
  ]);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  const updateCourse = (idx, patch) => {
    setCourses((prev) => prev.map((c, i) => (i === idx ? { ...c, ...patch } : c)));
  };

  const addCourse = () => {
    setCourses((prev) => [
      ...prev,
      { name: `Course Unit ${prev.length + 1}`, credit_units: 3, grade: "B", is_retake: false, previous_gp: 0 },
    ]);
  };

  const removeCourse = (idx) => {
    setCourses((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSimulate = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.simulateCgpa({
        current_cgpa: parseFloat(currentCgpa) || 0,
        completed_credit_units: parseFloat(completedCu) || 0,
        courses: courses.map((c) => ({
          name: c.name,
          credit_units: parseFloat(c.credit_units) || 3,
          grade: c.grade,
          is_retake: Boolean(c.is_retake),
          previous_gp: parseFloat(c.previous_gp) || 0,
        })),
      });
      setResult(res);
    } catch (err) {
      setError(err.message || "Could not simulate CGPA.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div
        className="ku-modal-box"
        onClick={(e) => e.stopPropagation()}
        style={{ maxWidth: 620, maxHeight: "90vh", overflowY: "auto" }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 14 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Calculator size={18} color="#0d9488" />
            <div>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>KU CGPA &amp; Retake Impact Simulator</h3>
              <p style={{ margin: "2px 0 0", fontSize: 12, color: "var(--text-muted)" }}>
                Simulate semester grades and retakes on Kampala University&apos;s 5.0 scale.
              </p>
            </div>
          </div>
          <button type="button" className="msg-icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSimulate} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
            <div>
              <label style={{ display: "block", fontSize: 11.5, fontWeight: 700, marginBottom: 4 }}>Current CGPA (0.0 – 5.0)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="5"
                value={currentCgpa}
                onChange={(e) => setCurrentCgpa(e.target.value)}
                className="msg-field-input"
                style={{ margin: 0 }}
              />
            </div>
            <div>
              <label style={{ display: "block", fontSize: 11.5, fontWeight: 700, marginBottom: 4 }}>Completed Credit Units (CU)</label>
              <input
                type="number"
                step="1"
                min="0"
                value={completedCu}
                onChange={(e) => setCompletedCu(e.target.value)}
                className="msg-field-input"
                style={{ margin: 0 }}
              />
            </div>
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontSize: 12.5, fontWeight: 800 }}>Semester Course Units</span>
            <button type="button" onClick={addCourse} className="ku-nav-pill" style={{ padding: "4px 10px", fontSize: 12 }}>
              <Plus size={13} /> Add Unit
            </button>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {courses.map((c, idx) => (
              <div
                key={idx}
                style={{
                  padding: "9px 10px",
                  borderRadius: 12,
                  background: "var(--bg-surface-alt)",
                  border: "1px solid var(--border-color)",
                  display: "grid",
                  gridTemplateColumns: "2fr 70px 82px auto auto",
                  gap: 8,
                  alignItems: "center",
                }}
              >
                <input
                  type="text"
                  value={c.name}
                  onChange={(e) => updateCourse(idx, { name: e.target.value })}
                  placeholder="Course unit"
                  className="msg-field-input"
                  style={{ margin: 0, padding: "6px 8px", fontSize: 12.5 }}
                />
                <input
                  type="number"
                  min="1"
                  max="10"
                  value={c.credit_units}
                  onChange={(e) => updateCourse(idx, { credit_units: e.target.value })}
                  title="Credit Units"
                  className="msg-field-input"
                  style={{ margin: 0, padding: "6px 8px", fontSize: 12.5 }}
                />
                <select
                  value={c.grade}
                  onChange={(e) => updateCourse(idx, { grade: e.target.value })}
                  className="msg-field-input"
                  style={{ margin: 0, padding: "6px 6px", fontSize: 12.5 }}
                >
                  {GRADE_OPTIONS.map((g) => (
                    <option key={g} value={g}>{g}</option>
                  ))}
                </select>
                <label style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 11.5, fontWeight: 700, whiteSpace: "nowrap" }}>
                  <input
                    type="checkbox"
                    checked={c.is_retake}
                    onChange={(e) => updateCourse(idx, { is_retake: e.target.checked })}
                  />
                  Retake
                </label>
                {courses.length > 1 && (
                  <button type="button" onClick={() => removeCourse(idx)} className="msg-icon-btn" style={{ color: "var(--danger)" }}>
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
            ))}
          </div>

          {error && <div style={{ fontSize: 12, color: "var(--danger)" }}>{error}</div>}

          <button type="submit" disabled={loading} className="ku-btn-primary" style={{ justifyContent: "center" }}>
            {loading ? "Calculating..." : "Calculate Projected CGPA"}
          </button>
        </form>

        {result && (
          <div
            style={{
              marginTop: 14,
              padding: 14,
              borderRadius: 14,
              background: "rgba(13, 148, 136, 0.09)",
              border: "1px solid rgba(13, 148, 136, 0.35)",
            }}
          >
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10, textAlign: "center", marginBottom: 10 }}>
              <div>
                <div style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 700 }}>Semester GPA</div>
                <div style={{ fontSize: 20, fontWeight: 800, color: "#0d9488" }}>{result.semester_gpa.toFixed(2)}</div>
              </div>
              <div>
                <div style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 700 }}>Projected CGPA</div>
                <div style={{ fontSize: 20, fontWeight: 800 }}>{result.projected_cgpa.toFixed(2)}</div>
              </div>
              <div>
                <div style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 700 }}>Impact Delta</div>
                <div style={{ fontSize: 20, fontWeight: 800, color: result.cgpa_delta >= 0 ? "#059669" : "#dc2626" }}>
                  {result.cgpa_delta >= 0 ? `+${result.cgpa_delta.toFixed(2)}` : result.cgpa_delta.toFixed(2)}
                </div>
              </div>
            </div>
            <div style={{ fontSize: 13, fontWeight: 800, marginBottom: 4 }}>Classification: {result.classification}</div>
            <div style={{ fontSize: 12.5, color: "var(--text-secondary)", lineHeight: 1.45 }}>{result.advice}</div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 6 }}>Scale: {result.grading_scale_source}</div>
          </div>
        )}
      </div>
    </div>
  );
}
