// firebase-messaging-sw.js
// This file MUST live in /public/ so it is served from the root domain.
// FCM uses this service worker to show notifications when the app is not in focus.

importScripts('https://www.gstatic.com/firebasejs/10.13.0/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.13.0/firebase-messaging-compat.js');

// Firebase config is injected by the Vite build process.
// Since service workers cannot read import.meta.env, we use a hardcoded config here.
// These are PUBLIC client-side keys and are safe to expose.
// ⚠️ Replace the placeholder values below with your Firebase project config
// once you have set up your Firebase project.
const firebaseConfig = {
  apiKey: self.__FIREBASE_API_KEY__ || "AIzaSyB1JL4plqNVKPyXFLuH5a0mTrwEMHUB9jQ",
  authDomain: self.__FIREBASE_AUTH_DOMAIN__ || "muallim-v1-8428b.firebaseapp.com",
  projectId: self.__FIREBASE_PROJECT_ID__ || "muallim-v1-8428b",
  storageBucket: self.__FIREBASE_STORAGE_BUCKET__ || "muallim-v1-8428b.firebasestorage.app",
  messagingSenderId: self.__FIREBASE_MESSAGING_SENDER_ID__ || "398301571236",
  appId: self.__FIREBASE_APP_ID__ || "1:398301571236:web:1dd916b6e139623bed1e31",
};

firebase.initializeApp(firebaseConfig);

const messaging = firebase.messaging();

// Handle background/notification-click messages
messaging.onBackgroundMessage((payload) => {
  console.log('[firebase-messaging-sw.js] Received background message ', payload);

  const notificationTitle = payload.notification?.title || 'Muallim Notification';
  const notificationOptions = {
    body: payload.notification?.body || '',
    icon: '/favicon.ico',
    badge: '/favicon.ico',
    data: payload.data || {},
  };

  self.registration.showNotification(notificationTitle, notificationOptions);
});

// Handle notification click: bring app into focus
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if (client.url.includes(self.location.origin) && 'focus' in client) {
          return client.focus();
        }
      }
      if (clients.openWindow) {
        return clients.openWindow('/');
      }
    })
  );
});
