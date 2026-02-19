## Farewell Memories (React + Firebase) with College Email OTP

This project provides:

- **Student login via OTP** sent to **college email**
- **Admin login via email/password** (Firebase Auth)
- Batch-wise **Drive link** + **photo gallery**

### Project layout

```
farewell-react-firebase-otp/
  server/   # Express OTP + Firebase custom token
  web/      # React (Vite) frontend
```

---

## Setup

### 1) Firebase

In Firebase Console:

- Enable **Authentication → Email/Password** (for Admin)
- Create **Firestore**
- Create **Storage**

Create a **service account** for Admin SDK and download JSON:

- Firebase Console → Project settings → Service accounts → *Generate new private key*

Save it locally and point `FIREBASE_SERVICE_ACCOUNT_PATH` to it (see `.env.example`).

### 2) Seed student directory

Create Firestore documents in collection `students` with doc id = roll number:

- `students/101`:

```json
{ "roll": "101", "email": "101@college.edu", "batch": "2021" }
```

### 3) Run server

```bash
cd server
npm install
cp .env.example .env
npm run dev
```

### 4) Run web

```bash
cd web
npm install
cp .env.example .env
npm run dev
```

Open the Vite URL (usually `http://localhost:5173`).

---

## OTP flow

1. Student enters **Roll Number**
2. Server looks up `students/{roll}` → gets email + batch
3. Server emails a 6-digit OTP and stores a hashed OTP in Firestore `otpRequests/{roll}`
4. Student enters OTP → server verifies → returns **Firebase custom token**
5. Web signs in via `signInWithCustomToken` and loads user profile

