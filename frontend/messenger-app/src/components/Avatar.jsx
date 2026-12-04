import React from "react";

const SIZE_MAP = {
  sm: 32,
  md: 40,
  lg: 54,
};

const STATUS_COLOR = {
  ONLINE: "#10b981",
  OFFLINE: "#94a3b8",
};

export function Avatar({
  name,
  url,
  color = "#4b6bfb",
  size = "md",
  status = "OFFLINE",
  showStatus = false,
}) {
  const px = SIZE_MAP[size] || 40;
  const initials = (name || "U")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

  return (
    <div
      style={{
        position: "relative",
        width: `${px}px`,
        height: `${px}px`,
        borderRadius: "50%",
        flexShrink: 0,
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        userSelect: "none",
      }}
    >
      {url ? (
        <img
          src={url}
          alt={name}
          style={{
            width: "100%",
            height: "100%",
            borderRadius: "50%",
            objectFit: "cover",
            border: "1px solid var(--border-color)",
          }}
        />
      ) : (
        <div
          style={{
            width: "100%",
            height: "100%",
            borderRadius: "50%",
            backgroundColor: color || "#4b6bfb",
            color: "#ffffff",
            fontWeight: 700,
            fontSize: size === "sm" ? "11px" : size === "lg" ? "18px" : "13px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {initials}
        </div>
      )}
      {showStatus && (
        <span
          title={status === "ONLINE" ? "Online" : "Offline"}
          style={{
            position: "absolute",
            bottom: 0,
            right: 0,
            width: "10px",
            height: "10px",
            borderRadius: "50%",
            backgroundColor: status === "ONLINE" ? STATUS_COLOR.ONLINE : STATUS_COLOR.OFFLINE,
            border: "2px solid var(--bg-surface)",
          }}
        />
      )}
    </div>
  );
}
