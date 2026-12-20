/**
 * Central base-URL configuration for the backend services.
 *
 * Defaults match the approved local development ports. Each service URL can be
 * overridden with a Vite environment variable (VITE_<SERVICE>_API_URL) for
 * other deployments; see docs/implementation/local-development.md.
 *
 * API clients must use these base URLs instead of hardcoding service
 * addresses throughout the application.
 */

const localhostUrl = (port: number): string => `http://localhost:${port}`

export interface ServiceApiConfig {
  readonly name: string
  readonly baseUrl: string
}

export const SERVICE_APIS = {
  identityApi: {
    name: 'Identity API',
    baseUrl: import.meta.env.VITE_IDENTITY_API_URL || localhostUrl(8001),
  },
  weddingApi: {
    name: 'Wedding API',
    baseUrl: import.meta.env.VITE_WEDDING_API_URL || localhostUrl(8002),
  },
  planningApi: {
    name: 'Planning API',
    baseUrl: import.meta.env.VITE_PLANNING_API_URL || localhostUrl(8004),
  },
  guestApi: {
    name: 'Guest API',
    baseUrl: import.meta.env.VITE_GUEST_API_URL || localhostUrl(8005),
  },
  vendorExpenseApi: {
    name: 'Vendor & Expense API',
    baseUrl: import.meta.env.VITE_VENDOR_EXPENSE_API_URL || localhostUrl(8005),
  },
  mediaApi: {
    name: 'Media API',
    baseUrl: import.meta.env.VITE_MEDIA_API_URL || localhostUrl(8006),
  },
  notificationApi: {
    name: 'Notification API',
    baseUrl: import.meta.env.VITE_NOTIFICATION_API_URL || localhostUrl(8007),
  },
} as const satisfies Record<string, ServiceApiConfig>

export type ApiServiceKey = keyof typeof SERVICE_APIS
