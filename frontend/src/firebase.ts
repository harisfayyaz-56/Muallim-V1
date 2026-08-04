import { initializeApp } from 'firebase/app';
import { getMessaging, isSupported } from 'firebase/messaging';

// Firebase project configuration.
// All values come from VITE_FIREBASE_* environment variables in frontend/.env
// These are PUBLIC client-side keys — safe to ship in the browser bundle.
const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

// Initialize the Firebase app
const app = initializeApp(firebaseConfig);

// Lazily get the messaging instance only if the browser supports it.
// Push messaging requires a service worker context and HTTPS (or localhost).
const messagingPromise = isSupported().then((supported) => {
  if (supported) {
    return getMessaging(app);
  }
  console.warn('[Firebase] Push Messaging is not supported in this browser.');
  return null;
});

export { app, messagingPromise };
