const LOGO_URL = "/images/ku-app-icon-192.png";

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = (err) => reject(err);
    img.src = src;
  });
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.lineTo(x + w - radius, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + radius);
  ctx.lineTo(x + w, y + h - radius);
  ctx.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
  ctx.lineTo(x + radius, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - radius);
  ctx.lineTo(x, y + radius);
  ctx.quadraticCurveTo(x, y, x + radius, y);
  ctx.closePath();
}

function triggerDownload(url, filename) {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

function normalizeDownloadName(filename) {
  const base = (filename || "kuconnect-image").replace(/\.[^/.]+$/, "");
  return `${base}-ku.png`;
}

export async function downloadImageWithLogo(imageUrl, filename = "kuconnect-image.png") {
  if (!imageUrl) return;
  const outName = normalizeDownloadName(filename);

  try {
    const [photo, logo] = await Promise.all([loadImage(imageUrl), loadImage(LOGO_URL)]);
    const w = photo.naturalWidth || photo.width;
    const h = photo.naturalHeight || photo.height;
    if (!w || !h) {
      triggerDownload(imageUrl, filename || "kuconnect-image.png");
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      triggerDownload(imageUrl, filename || "kuconnect-image.png");
      return;
    }

    ctx.drawImage(photo, 0, 0, w, h);

    // Stamp the Kampala University logo badge onto the bottom-right corner
    const badgeSize = Math.max(44, Math.min(120, Math.round(Math.min(w, h) * 0.14)));
    const margin = Math.max(10, Math.round(badgeSize * 0.2));
    const x = Math.max(4, w - badgeSize - margin);
    const y = Math.max(4, h - badgeSize - margin);
    const cornerRadius = Math.round(badgeSize * 0.18);

    ctx.save();
    ctx.shadowColor = "rgba(0, 0, 0, 0.38)";
    ctx.shadowBlur = 8;
    ctx.shadowOffsetY = 2;
    drawRoundedRect(ctx, x - 2, y - 2, badgeSize + 4, badgeSize + 4, cornerRadius + 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.restore();

    ctx.save();
    drawRoundedRect(ctx, x, y, badgeSize, badgeSize, cornerRadius);
    ctx.clip();
    ctx.drawImage(logo, x, y, badgeSize, badgeSize);
    ctx.restore();

    await new Promise((resolve) => {
      canvas.toBlob(
        (blob) => {
          if (blob) {
            const blobUrl = URL.createObjectURL(blob);
            triggerDownload(blobUrl, outName);
            setTimeout(() => URL.revokeObjectURL(blobUrl), 4000);
          } else {
            triggerDownload(imageUrl, filename || "kuconnect-image.png");
          }
          resolve();
        },
        "image/png",
        0.95
      );
    });
  } catch {
    triggerDownload(imageUrl, filename || "kuconnect-image.png");
  }
}
