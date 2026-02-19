import React, { useEffect, useState } from "react";
import {
  db,
  storage,
  collection,
  addDoc,
  doc,
  setDoc,
  getDocs,
  query,
  where,
  orderBy,
  ref,
  uploadBytes,
  getDownloadURL,
  serverTimestamp
} from "../firebase";
import GalleryGrid from "./GalleryGrid";

export default function AdminDashboard() {
  const [batchId, setBatchId] = useState("");
  const [driveUrl, setDriveUrl] = useState("");
  const [batches, setBatches] = useState([]);

  const [photoBatch, setPhotoBatch] = useState("");
  const [file, setFile] = useState(null);
  const [photos, setPhotos] = useState([]);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    const loadBatches = async () => {
      const snap = await getDocs(collection(db, "batches"));
      setBatches(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
    };
    loadBatches();
  }, []);

  const handleSaveBatch = async (e) => {
    e.preventDefault();
    setMsg("");
    const id = batchId.trim();
    const url = driveUrl.trim();
    if (!id || !url) return;
    try {
      await setDoc(doc(db, "batches", id), { id, driveUrl: url }, { merge: true });
      setMsg(`Batch ${id} saved.`);
      setBatches((prev) => {
        const rest = prev.filter((b) => b.id !== id);
        return [...rest, { id, driveUrl: url }];
      });
    } catch (err) {
      console.error(err);
      setMsg("Error saving batch");
    }
  };

  const handleLoadPhotos = async () => {
    setMsg("");
    const id = photoBatch.trim();
    if (!id) return;
    const photosQ = query(
      collection(db, "photos"),
      where("batchId", "==", id),
      orderBy("createdAt", "desc")
    );
    const snap = await getDocs(photosQ);
    setPhotos(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
  };

  const handleUploadPhoto = async (e) => {
    e.preventDefault();
    setMsg("");
    const id = photoBatch.trim();
    if (!id || !file) return;
    try {
      const storageRef = ref(storage, `photos/${id}/${Date.now()}_${file.name}`);
      await uploadBytes(storageRef, file);
      const url = await getDownloadURL(storageRef);
      await addDoc(collection(db, "photos"), {
        batchId: id,
        imageUrl: url,
        createdAt: serverTimestamp()
      });
      setMsg("Photo uploaded.");
      setFile(null);
      await handleLoadPhotos();
    } catch (err) {
      console.error(err);
      setMsg("Error uploading photo");
    }
  };

  return (
    <div className="page">
      <h2>Admin Dashboard</h2>

      <div className="card">
        <h3>Create / Edit Batch</h3>
        <form onSubmit={handleSaveBatch}>
          <input
            placeholder="Batch ID (e.g., 2023-2027 or 2024)"
            value={batchId}
            onChange={(e) => setBatchId(e.target.value)}
          />
          <input
            placeholder="Google Drive folder URL"
            value={driveUrl}
            onChange={(e) => setDriveUrl(e.target.value)}
          />
          <button type="submit">Save Batch</button>
        </form>

        <h4>Existing batches</h4>
        <ul>
          {batches
            .slice()
            .sort((a, b) => String(a.id).localeCompare(String(b.id)))
            .map((b) => (
              <li key={b.id}>
                <strong>{b.id}</strong>{" "}
                {b.driveUrl ? (
                  <>
                    –{" "}
                    <a href={b.driveUrl} target="_blank" rel="noreferrer">
                      Drive link
                    </a>
                  </>
                ) : null}
              </li>
            ))}
        </ul>
      </div>

      <div className="card">
        <h3>Upload Photos</h3>
        <div className="row">
          <select value={photoBatch} onChange={(e) => setPhotoBatch(e.target.value)}>
            <option value="">Select batch</option>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.id}
              </option>
            ))}
          </select>
          <button type="button" onClick={handleLoadPhotos}>
            Load Photos
          </button>
        </div>

        <form onSubmit={handleUploadPhoto}>
          <input
            type="file"
            accept="image/*"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <button type="submit">Upload Photo</button>
        </form>

        {msg ? <p className="msg">{msg}</p> : null}
        <GalleryGrid photos={photos} />
      </div>

      <div className="card">
        <h3>Optional: Add student directory</h3>
        <p className="muted">
          For OTP login, the server validates roll numbers from your nominal-roll Excel
          file and sends OTP to <strong>ROLL@mits.ac.in</strong>. No per-student Firestore
          seeding is required.
        </p>
      </div>
    </div>
  );
}

