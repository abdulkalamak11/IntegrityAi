import { useEffect, useState } from "react";
import { auth, onAuthStateChanged, db, doc, getDoc } from "../firebase";

export function useAuth() {
  const [user, setUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const unsub = onAuthStateChanged(auth, async (firebaseUser) => {
      if (!firebaseUser) {
        setUser(null);
        setProfile(null);
        setLoading(false);
        return;
      }

      setUser(firebaseUser);

      const userDocRef = doc(db, "users", firebaseUser.uid);
      const snap = await getDoc(userDocRef);
      setProfile(snap.exists() ? snap.data() : null);
      setLoading(false);
    });

    return () => unsub();
  }, []);

  return { user, profile, loading };
}

