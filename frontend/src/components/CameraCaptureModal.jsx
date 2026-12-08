import React, { useEffect, useRef, useState } from "react";
import { Camera, RefreshCw, Square, Video, X } from "lucide-react";
import { compressImageFile, getSupportedVideoMime } from "../utils/mediaCompress";

export function CameraCaptureModal({ open, onClose, onCapture }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const fallbackPhotoRef = useRef(null);
  const fallbackVideoRef = useRef(null);

  const [facingMode, setFacingMode] = useState("environment");
  const [mode, setMode] = useState("photo"); // "photo" | "video"
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [camError, setCamError] = useState("");
  const [busy, setBusy] = useState(false);

  const stopStream = () => {
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = null;
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      try {
        recorderRef.current.stop();
      } catch {
        // ignore stop errors
      }
    }
    recorderRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setRecording(false);
    setElapsed(0);
  };

  useEffect(() => {
    if (!open) {
      stopStream();
      return;
    }
    let cancelled = false;
    setCamError("");
    const start = async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCamError("Live camera unavailable in this browser. Use quick capture below.");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode, width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: mode === "video",
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {});
        }
      } catch (err) {
        setCamError(err?.message || "Camera permission denied or unavailable.");
      }
    };
    start();
    return () => {
      cancelled = true;
      stopStream();
    };
  }, [open, facingMode, mode]);

  if (!open) return null;

  const handleTakePhoto = async () => {
    const vid = videoRef.current;
    if (!vid || !vid.videoWidth) return;
    setBusy(true);
    try {
      const canvas = document.createElement("canvas");
      const maxDim = 1280;
      const scale = Math.min(1, maxDim / Math.max(vid.videoWidth, vid.videoHeight));
      canvas.width = Math.round(vid.videoWidth * scale);
      canvas.height = Math.round(vid.videoHeight * scale);
      const ctx = canvas.getContext("2d");
      ctx.drawImage(vid, 0, 0, canvas.width, canvas.height);
      const rawBlob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.78));
      if (rawBlob) {
        const rawFile = new File([rawBlob], `camera-${Date.now()}.jpg`, { type: "image/jpeg" });
        const compressed = await compressImageFile(rawFile, { maxDim: 1280, quality: 0.72 });
        stopStream();
        await onCapture(compressed, "IMAGE");
        onClose();
      }
    } finally {
      setBusy(false);
    }
  };

  const handleStartVideo = () => {
    if (!streamRef.current || typeof MediaRecorder === "undefined") {
      setCamError("Video recording is not supported here. Use device camera upload below.");
      return;
    }
    const mime = getSupportedVideoMime();
    const opts = { videoBitsPerSecond: 600000, audioBitsPerSecond: 64000 };
    if (mime) opts.mimeType = mime;

    chunksRef.current = [];
    let rec;
    try {
      rec = new MediaRecorder(streamRef.current, opts);
    } catch {
      rec = new MediaRecorder(streamRef.current);
    }
    recorderRef.current = rec;
    rec.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
    };
    rec.onstop = async () => {
      const usedMime = rec.mimeType || mime || "video/webm";
      const ext = usedMime.includes("mp4") ? "mp4" : "webm";
      const blob = new Blob(chunksRef.current, { type: usedMime });
      if (blob.size > 0) {
        const file = new File([blob], `video-${Date.now()}.${ext}`, { type: usedMime });
        setBusy(true);
        try {
          await onCapture(file, "VIDEO");
          onClose();
        } finally {
          setBusy(false);
        }
      }
    };
    rec.start(500);
    setRecording(true);
    setElapsed(0);
    timerRef.current = setInterval(() => {
      setElapsed((prev) => {
        if (prev + 1 >= 45) {
          handleStopVideo();
          return 45;
        }
        return prev + 1;
      });
    }, 1000);
  };

  const handleStopVideo = () => {
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = null;
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setRecording(false);
  };

  return (
    <div className="ku-modal-backdrop" onClick={() => { stopStream(); onClose(); }}>
      <div className="ku-modal-box" style={{ maxWidth: "500px" }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>Camera ({mode === "photo" ? "Compressed Photo" : "Compressed Video"})</h3>
          <div style={{ display: "flex", gap: "6px" }}>
            <button
              type="button"
              onClick={() => setFacingMode((m) => (m === "environment" ? "user" : "environment"))}
              className="msg-icon-btn"
              title="Switch Camera"
              disabled={recording}
            >
              <RefreshCw size={16} />
            </button>
            <button type="button" onClick={() => { stopStream(); onClose(); }} className="msg-icon-btn">
              <X size={18} />
            </button>
          </div>
        </div>

        <div style={{ display: "flex", gap: "8px", marginBottom: "10px" }}>
          <button
            type="button"
            disabled={recording}
            onClick={() => setMode("photo")}
            className="ku-nav-pill"
            style={{
              background: mode === "photo" ? "var(--brand-blue)" : "var(--bg-input)",
              color: mode === "photo" ? "#fff" : "var(--text-primary)",
            }}
          >
            <Camera size={14} /> Photo
          </button>
          <button
            type="button"
            disabled={recording}
            onClick={() => setMode("video")}
            className="ku-nav-pill"
            style={{
              background: mode === "video" ? "var(--brand-blue)" : "var(--bg-input)",
              color: mode === "video" ? "#fff" : "var(--text-primary)",
            }}
          >
            <Video size={14} /> Video (max 45s)
          </button>
        </div>

        {camError ? (
          <div style={{ padding: "18px", borderRadius: "14px", background: "var(--bg-input)", textAlign: "center", marginBottom: "12px" }}>
            <p style={{ margin: "0 0 12px", fontSize: "13px", color: "var(--danger)" }}>{camError}</p>
            <div style={{ display: "flex", justifyContent: "center", gap: "8px", flexWrap: "wrap" }}>
              <button type="button" className="ku-btn-primary" onClick={() => fallbackPhotoRef.current?.click()}>
                <Camera size={14} /> Capture Photo
              </button>
              <button type="button" className="ku-nav-pill" onClick={() => fallbackVideoRef.current?.click()}>
                <Video size={14} /> Record Video
              </button>
            </div>
          </div>
        ) : (
          <div style={{ position: "relative", borderRadius: "14px", overflow: "hidden", background: "#000", marginBottom: "12px" }}>
            <video ref={videoRef} muted playsInline style={{ width: "100%", maxHeight: "320px", objectFit: "cover", display: "block" }} />
            {recording && (
              <span
                style={{
                  position: "absolute",
                  top: "10px",
                  left: "10px",
                  padding: "4px 10px",
                  borderRadius: "999px",
                  background: "#dc2626",
                  color: "#fff",
                  fontSize: "12px",
                  fontWeight: 700,
                }}
              >
                REC {elapsed}s / 45s
              </span>
            )}
          </div>
        )}

        <input
          ref={fallbackPhotoRef}
          type="file"
          accept="image/*"
          capture="environment"
          style={{ display: "none" }}
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f) {
              const comp = await compressImageFile(f);
              await onCapture(comp, "IMAGE");
              onClose();
            }
            e.target.value = "";
          }}
        />
        <input
          ref={fallbackVideoRef}
          type="file"
          accept="video/*"
          capture="environment"
          style={{ display: "none" }}
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f) {
              await onCapture(f, "VIDEO");
              onClose();
            }
            e.target.value = "";
          }}
        />

        {!camError && (
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
            <button type="button" onClick={() => { stopStream(); onClose(); }} className="ku-nav-pill">
              Cancel
            </button>
            {mode === "photo" ? (
              <button type="button" disabled={busy} onClick={handleTakePhoto} className="ku-btn-primary">
                <Camera size={15} /> {busy ? "Compressing..." : "Snap & Send Photo"}
              </button>
            ) : recording ? (
              <button
                type="button"
                disabled={busy}
                onClick={handleStopVideo}
                className="ku-btn-primary"
                style={{ background: "#dc2626" }}
              >
                <Square size={14} /> Stop &amp; Send ({elapsed}s)
              </button>
            ) : (
              <button type="button" disabled={busy} onClick={handleStartVideo} className="ku-btn-primary">
                <Video size={15} /> Start Video Recording
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
