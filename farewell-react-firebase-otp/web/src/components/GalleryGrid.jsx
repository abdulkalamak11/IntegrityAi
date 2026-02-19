import React from "react";

export default function GalleryGrid({ photos }) {
  if (!photos?.length) return <p className="muted">No photos yet.</p>;

  return (
    <div className="gallery-grid">
      {photos.map((p) => (
        <div className="gallery-item" key={p.id}>
          <img src={p.imageUrl} alt="Farewell" />
        </div>
      ))}
    </div>
  );
}

