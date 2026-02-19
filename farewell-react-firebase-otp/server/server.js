const express = require("express");
const cors = require("cors");
const helmet = require("helmet");
const nodemailer = require("nodemailer");
const crypto = require("crypto");
const path = require("path");
const fs = require("fs");
const xlsx = require("xlsx");

require("dotenv").config();

const PORT = Number(process.env.PORT || 5000);
const WEB_ORIGIN = process.env.WEB_ORIGIN || "http://localhost:5173";
const COLLEGE_EMAIL_DOMAIN = process.env.COLLEGE_EMAIL_DOMAIN || "mits.ac.in";
const DEFAULT_BATCH = process.env.DEFAULT_BATCH || "2023-2027";

const NOMINAL_ROLLS_XLSX_PATH = process.env.NOMINAL_ROLLS_XLSX_PATH;
if (!NOMINAL_ROLLS_XLSX_PATH) {
  throw new Error("Missing NOMINAL_ROLLS_XLSX_PATH in .env");
}

const OTP_TTL_SECONDS = Number(process.env.OTP_TTL_SECONDS || 300);
const OTP_RESEND_COOLDOWN_SECONDS = Number(
  process.env.OTP_RESEND_COOLDOWN_SECONDS || 30
);
const OTP_MAX_VERIFY_ATTEMPTS = Number(process.env.OTP_MAX_VERIFY_ATTEMPTS || 5);
const OTP_SECRET = process.env.OTP_SECRET || "dev_only_secret_change_me";

// Firebase Admin init
const admin = require("firebase-admin");
const serviceAccountPath = process.env.FIREBASE_SERVICE_ACCOUNT_PATH;
if (!serviceAccountPath) {
  throw new Error("Missing FIREBASE_SERVICE_ACCOUNT_PATH in .env");
}

const resolvedServiceAccountPath = path.isAbsolute(serviceAccountPath)
  ? serviceAccountPath
  : path.resolve(__dirname, serviceAccountPath);

if (!fs.existsSync(resolvedServiceAccountPath)) {
  throw new Error(
    `Service account JSON not found at: ${resolvedServiceAccountPath}`
  );
}

admin.initializeApp({
  credential: admin.credential.cert(require(resolvedServiceAccountPath))
});

const db = admin.firestore();

// SMTP
const transporter = nodemailer.createTransport({
  host: process.env.SMTP_HOST,
  port: Number(process.env.SMTP_PORT || 587),
  secure: String(process.env.SMTP_SECURE || "false") === "true",
  auth: {
    user: process.env.SMTP_USER,
    pass: process.env.SMTP_PASS
  }
});

function randomOtp() {
  return Math.floor(100000 + Math.random() * 900000).toString();
}

function otpHash({ roll, code }) {
  // HMAC to avoid storing OTP in plaintext
  return crypto
    .createHmac("sha256", OTP_SECRET)
    .update(`${roll}:${code}`)
    .digest("hex");
}

function rollEmail(roll) {
  return `${roll}@${COLLEGE_EMAIL_DOMAIN}`;
}

function loadNominalRollsSet(xlsxPath) {
  const resolved = path.isAbsolute(xlsxPath)
    ? xlsxPath
    : path.resolve(process.cwd(), xlsxPath);
  if (!fs.existsSync(resolved)) {
    throw new Error(`Nominal rolls .xlsx not found at: ${resolved}`);
  }

  const wb = xlsx.readFile(resolved, { cellDates: false });
  const rolls = new Set();

  // Extract all cells across all sheets; keep values that look like roll numbers
  // Works for common formats like "23KQ1A05A1" or numeric rolls.
  // If your sheet contains other long codes, tighten this pattern.
  const rollRegex = /\b[0-9A-Za-z]{6,16}\b/g;

  for (const sheetName of wb.SheetNames) {
    const sheet = wb.Sheets[sheetName];
    if (!sheet || !sheet["!ref"]) continue;

    const range = xlsx.utils.decode_range(sheet["!ref"]);
    for (let r = range.s.r; r <= range.e.r; r++) {
      for (let c = range.s.c; c <= range.e.c; c++) {
        const addr = xlsx.utils.encode_cell({ r, c });
        const cell = sheet[addr];
        if (!cell || cell.v == null) continue;
        const str = String(cell.v);
        const matches = str.match(rollRegex);
        if (matches) {
          for (const m of matches) {
            rolls.add(m);
          }
        }
      }
    }
  }

  return rolls;
}

const app = express();
app.use(
  cors({
    origin: WEB_ORIGIN,
    credentials: false
  })
);
app.use(helmet());
app.use(express.json());

app.get("/health", (_req, res) => {
  res.json({ ok: true });
});

const allowedRolls = loadNominalRollsSet(NOMINAL_ROLLS_XLSX_PATH);
console.log(`Loaded ${allowedRolls.size} roll numbers from nominal rolls file.`);

// POST /send-otp { roll }
app.post("/send-otp", async (req, res) => {
  try {
    const roll = String(req.body?.roll || "").trim();
    if (!roll) return res.status(400).json({ success: false, message: "Missing roll" });

    if (!allowedRolls.has(roll)) {
      return res.status(404).json({ success: false, message: "Roll not found" });
    }
    const email = rollEmail(roll);

    const otpRef = db.collection("otpRequests").doc(roll);
    const prev = await otpRef.get();
    if (prev.exists) {
      const data = prev.data();
      const lastSentAt = data?.lastSentAt?.toMillis?.() || 0;
      const now = Date.now();
      if (now - lastSentAt < OTP_RESEND_COOLDOWN_SECONDS * 1000) {
        return res.json({
          success: true,
          message: "OTP already sent recently. Please wait a bit."
        });
      }
    }

    const code = randomOtp();
    const expiresAt = admin.firestore.Timestamp.fromMillis(
      Date.now() + OTP_TTL_SECONDS * 1000
    );

    await otpRef.set(
      {
        roll,
        otpHash: otpHash({ roll, code }),
        expiresAt,
        attempts: 0,
        lastSentAt: admin.firestore.FieldValue.serverTimestamp(),
        email
      },
      { merge: true }
    );

    const from = process.env.MAIL_FROM || process.env.SMTP_USER;
    await transporter.sendMail({
      from,
      to: email,
      subject: "Your Farewell Website OTP",
      text: `Your OTP is ${code}. It expires in ${Math.floor(
        OTP_TTL_SECONDS / 60
      )} minutes.`,
      html: `<p>Your OTP for <strong>Farewell Website</strong> is:</p>
             <h2 style="letter-spacing:2px">${code}</h2>
             <p>This OTP expires in <strong>${Math.floor(
               OTP_TTL_SECONDS / 60
             )} minutes</strong>.</p>`
    });

    return res.json({ success: true, message: "OTP sent to college email" });
  } catch (err) {
    console.error(err);
    return res
      .status(500)
      .json({ success: false, message: "Server error" });
  }
});

// POST /verify-otp { roll, otp }
// Returns { success, token, batch, role }
app.post("/verify-otp", async (req, res) => {
  try {
    const roll = String(req.body?.roll || "").trim();
    const otp = String(req.body?.otp || "").trim();
    if (!roll || !otp) {
      return res
        .status(400)
        .json({ success: false, message: "Missing roll or otp" });
    }

    if (!allowedRolls.has(roll)) {
      return res.status(404).json({ success: false, message: "Roll not found" });
    }
    const email = rollEmail(roll);
    const batch = DEFAULT_BATCH;

    const otpRef = db.collection("otpRequests").doc(roll);
    const snap = await otpRef.get();
    if (!snap.exists) {
      return res.json({ success: false, message: "No OTP requested" });
    }

    const data = snap.data();
    const expiresAtMs = data.expiresAt?.toMillis?.() || 0;
    if (Date.now() > expiresAtMs) {
      await otpRef.delete();
      return res.json({ success: false, message: "OTP expired" });
    }

    if ((data.attempts || 0) >= OTP_MAX_VERIFY_ATTEMPTS) {
      await otpRef.delete();
      return res.json({ success: false, message: "Too many attempts" });
    }

    const incomingHash = otpHash({ roll, code: otp });
    const ok = incomingHash === data.otpHash;
    if (!ok) {
      await otpRef.set(
        { attempts: admin.firestore.FieldValue.increment(1) },
        { merge: true }
      );
      return res.json({ success: false, message: "Invalid OTP" });
    }

    // OTP verified: remove request
    await otpRef.delete();

    // Create or fetch Firebase Auth user by email
    let userRecord;
    try {
      userRecord = await admin.auth().getUserByEmail(email);
    } catch (e) {
      userRecord = await admin.auth().createUser({
        email,
        emailVerified: true
      });
    }

    const uid = userRecord.uid;

    // Ensure app profile
    await db
      .collection("users")
      .doc(uid)
      .set(
        {
          role: "student",
          batch: String(batch),
          roll: String(roll),
          email
        },
        { merge: true }
      );

    // Optional: custom claims
    await admin.auth().setCustomUserClaims(uid, {
      role: "student",
      batch: String(batch)
    });

    const token = await admin.auth().createCustomToken(uid, {
      role: "student",
      batch: String(batch)
    });

    return res.json({
      success: true,
      token,
      role: "student",
      batch: String(batch)
    });
  } catch (err) {
    console.error(err);
    return res
      .status(500)
      .json({ success: false, message: "Server error" });
  }
});

app.listen(PORT, () => {
  console.log(`OTP server running on http://localhost:${PORT}`);
});

