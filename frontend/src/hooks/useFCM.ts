import { useEffect, useRef } from 'react';
import { getToken, onMessage } from 'firebase/messaging';
import { messagingPromise } from '../firebase';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';
const VAPID_KEY = import.meta.env.VITE_FIREBASE_VAPID_KEY;

/**
 * useFCM — Custom React hook that:
 * 1. Requests Notification permission from the browser.
 * 2. Registers the Firebase Service Worker.
 * 3. Gets the FCM registration token.
 * 4. POSTs the token to the Django backend to associate it with the logged-in user.
 * 5. Returns a cleanup function to unregister the device on logout.
 *
 * Call this hook inside any authenticated page/layout, passing the access token.
 */
export function useFCM(accessToken: string | null) {
  const registeredToken = useRef<string | null>(null);

  useEffect(() => {
    // Only run if the user is logged in
    if (!accessToken) return;

    // Firebase messaging requires VAPID key to be configured
    if (!VAPID_KEY) {
      console.warn('[FCM] VITE_FIREBASE_VAPID_KEY is not set. Skipping push registration.');
      return;
    }

    let cancelled = false;
    let unsubscribeMessage: (() => void) | null = null;

    const registerFCM = async () => {
      try {
        // Check for browser support
        if (!('serviceWorker' in navigator) || !('Notification' in window)) {
          console.warn('[FCM] Browser does not support Service Workers or Notifications.');
          return;
        }

        // Request permission
        const permission = await Notification.requestPermission();
        if (permission !== 'granted') {
          console.warn('[FCM] Notification permission denied by user.');
          return;
        }

        // Get Firebase messaging instance
        const messaging = await messagingPromise;
        if (!messaging) {
          console.warn('[FCM] Messaging not supported in this environment.');
          return;
        }

        // Set up foreground message handler
        unsubscribeMessage = onMessage(messaging, (payload) => {
          console.log('[FCM] Received foreground message:', payload);
          if (Notification.permission === 'granted') {
            new Notification(payload.notification?.title || 'Muallim Notification', {
              body: payload.notification?.body || '',
              icon: '/favicon.ico',
              tag: payload.data?.booking_id || payload.data?.thread_id,
            });
          }
        });

        if (cancelled) {
          unsubscribeMessage();
        }

        // Register service worker
        const registration = await navigator.serviceWorker.register('/firebase-messaging-sw.js');

        // Wait for the service worker to become active to avoid PushManager race conditions
        if (!registration.active) {
          await new Promise<void>((resolve) => {
            const worker = registration.installing || registration.waiting;
            if (worker) {
              worker.addEventListener('statechange', (e: any) => {
                if (e.target.state === 'activated') {
                  resolve();
                }
              });
            } else {
              resolve();
            }
          });
        }

        // Get FCM token
        const token = await getToken(messaging, {
          vapidKey: VAPID_KEY,
          serviceWorkerRegistration: registration,
        });

        if (!token || cancelled) return;

        // Avoid re-registering the same token in this session
        if (registeredToken.current === token) return;

        // POST token to Django backend
        const response = await fetch(`${API_BASE}/notifications/devices/register/`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({ fcm_token: token }),
        });

        if (response.ok) {
          registeredToken.current = token;
          console.log('[FCM] Device token registered with server successfully.');
        } else {
          console.error('[FCM] Failed to register device token with server:', response.status);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('[FCM] Error during FCM device registration:', error);
        }
      }
    };

    registerFCM();

    return () => {
      cancelled = true;
      if (unsubscribeMessage) {
        unsubscribeMessage();
      }
    };
  }, [accessToken]);

  /**
   * Unregisters the stored FCM token from the backend.
   * Call this when the user logs out.
   */
  const unregisterDevice = async (token?: string | null) => {
    const tokenToRemove = token || registeredToken.current;
    if (!tokenToRemove || !accessToken) return;

    try {
      await fetch(`${API_BASE}/notifications/devices/unregister/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ fcm_token: tokenToRemove }),
      });
      registeredToken.current = null;
      console.log('[FCM] Device token unregistered from server.');
    } catch (error) {
      console.error('[FCM] Failed to unregister device token:', error);
    }
  };

  return { unregisterDevice, fcmToken: registeredToken };
}
