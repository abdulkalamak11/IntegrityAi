import React, { useEffect, useState } from "react";
import { db, collection, doc, getDoc, getDocs, query, where, orderBy } from "../firebase";
import GalleryGrid from "./GalleryGrid";

export default function StudentDashboard({ profile }) {
  const [driveUrl, setDriveUrl] = useState("");
  const [photos, setPhotos] = useState([]);
  const batch = profile?.batch;

  useEffect(() => {
    if (!batch) return;

    const fetchData = async () => {
      // Prefer batches/{batch} doc; fallback to query if needed
      const batchDocRef = doc(db, "batches", String(batch));
      const batchSnap = await getDoc(batchDocRef);
      if (batchSnap.exists()) {
        setDriveUrl(batchSnap.data().driveUrl || "");
      } else {
        const q = query(collection(db, "batches"), where("id", "==", String(batch)));
        const snap = await getDocs(q);
        setDriveUrl(!snap.empty ? snap.docs[0].data().driveUrl || "" : "");
      }

      const photosQ = query(
        collection(db, "photos"),
        where("batchId", "==", String(batch)),
        orderBy("createdAt", "desc")
      );
      const photosSnap = await getDocs(photosQ);
      setPhotos(photosSnap.docs.map((d) => ({ id: d.id, ...d.data() })));
    };

    fetchData();
  }, [batch]);

  return (
    <div className="page">
      <h2>Welcome{batch ? `, Batch ${batch}` : ""}</h2>

      {driveUrl ? (
        <>
          <p>
            Your batch Google Drive folder:{" "}
            <a href={driveUrl} target="_blank" rel="noreferrer">
              Open Drive Folder
            </a>
          </p>
          <div className="iframe-wrapper">
            <iframe src={driveUrl} title="Drive" width="100%" height="420" />
          </div>
        </>
      ) : (
        <p className="muted">Drive link not set yet for your batch.</p>
      )}

      <h3>Farewell Photo Gallery</h3>
      <GalleryGrid photos={photos} />
    </div>
  );
}

