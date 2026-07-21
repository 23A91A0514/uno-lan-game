# 📱 How to Build the UNO LAN Multiplayer Android APK

This document provides 3 simple methods to convert this repository into a standalone **Android APK file (`.apk`)**.

---

## ⚡ Method 1: Build APK using PWABuilder (Easiest - No Android Studio Required)

PWABuilder is Microsoft's open-source tool that wraps Web App Manifests into production-grade Android `.apk` / `.aab` packages.

### Steps:
1. Ensure the Flask server is running locally or hosted on your network.
2. Open your mobile browser at `http://<LAN_IP>:5000` (e.g. `http://10.50.17.145:5000`).
3. Tap **"Add to Home Screen"** or **"Install App"** in Chrome/Edge on Android.
4. Alternatively, use [PWABuilder.com](https://www.pwabuilder.com/):
   - Enter your app URL.
   - Click **Package for Stores** $\rightarrow$ **Android**.
   - Download the generated `.apk` file and install it directly on any Android device!

---

## 🛠️ Method 2: Build Native APK using Capacitor & Android Studio

Capacitor turns any web project into a native Android application.

### Prerequisites:
- Node.js installed (`npm`)
- Android Studio installed with Android SDK

### Steps:

1. **Install Capacitor CLI**:
   ```bash
   npm install @capacitor/core @capacitor/cli @capacitor/android
   ```

2. **Initialize Capacitor**:
   ```bash
   npx cap init "UNO LAN Multiplayer" "com.unolan.game" --web-dir static
   ```

3. **Add Android Platform**:
   ```bash
   npx cap add android
   ```

4. **Sync Web Assets**:
   ```bash
   npx cap sync
   ```

5. **Open Android Studio & Build APK**:
   ```bash
   npx cap open android
   ```
   - In Android Studio, go to **Build** $\rightarrow$ **Build Bundle(s) / APK(s)** $\rightarrow$ **Build APK(s)**.
   - The `.apk` output file will be generated in `android/app/build/outputs/apk/debug/app-debug.apk`.

---

## 🚀 Method 3: Build APK using Bubblewrap CLI (Google Trusted Web Activity)

Google's official CLI for wrapping PWA applications into native Android `.apk` files.

### Steps:
1. Install Bubblewrap CLI:
   ```bash
   npm install -g @bubblewrap/cli
   ```

2. Initialize Android Project:
   ```bash
   bubblewrap init --manifest=http://<YOUR_HOST_IP>:5000/static/manifest.json
   ```

3. Build APK:
   ```bash
   bubblewrap build
   ```
   - Generates `app-release-signed.apk` ready to install on Android phones.

---

## 📲 How Players Play via the APK

- **Host (Server Owner)**: Runs `python app.py` on their laptop or Android phone (via Termux or Pydroid 3).
- **Players (Friends)**: Install the `.apk` on their phones, open the app, enter the Host's LAN IP / Room Code, and play!
