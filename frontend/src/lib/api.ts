// Typed API contracts and credentialed transport for the whole frontend. Zod validates actual
// server JSON at runtime and z.infer derives compile-time types from it. HttpOnly cookies
// authenticate requests; the separate CSRF token exists only in this module's memory.

import { z } from 'zod'
import { getApiBaseUrl } from './env'

// Public request failure carrying optional HTTP status, correlation ID, stable code and retry
// delay. Components can show actionable errors without exposing raw server internals.
export class ApiError extends Error {
  constructor(
    message: string,
    public status?: number,
    public requestId?: string,
    public code?: string,
    public retryAfterSeconds?: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export const healthSchema = z.object({
  status: z.literal('ok'),
  // Accept the previous identifier during rolling upgrades; the API now emits scamguard-api.
  service: z.enum(['scamguard-api', 'scamguard-my-api']),
  version: z.string(),
})
const analysisFields = {
  id: z.uuid(),
  input_type: z.enum(['MESSAGE', 'URL', 'PHONE', 'QR']),
  status: z.enum(['SUBMITTED', 'PROCESSING', 'COMPLETED', 'FAILED']),
  created_at: z.iso.datetime({ offset: true }),
  updated_at: z.iso.datetime({ offset: true }),
}
const evidenceSchema = z.object({
  category: z.string(),
  label: z.string(),
  snippet: z.string(),
  source: z.enum(['DETERMINISTIC_RULE', 'EXTERNAL_AI', 'EMBEDDED_URL', 'EMBEDDED_PHONE']),
})
const structuredEvidenceSchema = z.object({
  category: z.string(),
  label: z.string(),
  snippet: z.string(),
  severity: z.enum(['CONTEXT', 'WEAK', 'MEANINGFUL']),
  explanation: z.string(),
  family: z.string(),
})
export const assessmentBasisSchema = z.object({
  decision: z.string(),
  supporting: z.array(z.string()),
  mitigating: z.array(z.string()),
  uncertainty: z.array(z.string()),
})
// Schemas preserve null scores and component provenance. A missing confidence value must remain
// unavailable rather than becoming zero or a fabricated percentage.
export const messageAssessmentSchema = z.object({
  risk_level: z.enum(['LOW', 'CAUTION', 'ELEVATED', 'HIGH', 'INSUFFICIENT_EVIDENCE']),
  risk_score: z.number().min(0).max(1).nullable(),
  confidence_score: z.number().min(0).max(1).nullable(),
  confidence_level: z.enum(['LOW', 'MEDIUM', 'HIGH']),
  summary: z.string(),
  evidence: z.array(evidenceSchema),
  recommended_actions: z.array(z.string()),
  components: z.object({
    local_model: z.object({
      used: z.literal(true),
      version: z.string(),
      class_estimate: z.enum(['LEGITIMATE', 'SPAM', 'SCAM']),
      class_probabilities: z.record(z.string(), z.number()),
      confidence: z.number().min(0).max(1),
      matched_features: z.number().int().nonnegative().optional(),
    }),
    deterministic_rules: z.object({
      used: z.literal(true),
      version: z.string(),
      score: z.number().min(0).max(1),
      indicator_count: z.number().int().nonnegative(),
      contextual_suppressions: z.number().int().nonnegative(),
      normalization_applied: z.boolean().optional(),
    }),
    external_ai: z.object({
      status: z.enum([
        'DISABLED',
        'UNAVAILABLE',
        'NOT_NEEDED',
        'NOT_REQUESTED',
        'COMPLETED',
        'ERROR',
        'INVALID',
      ]),
      provider: z.string().nullable(),
      model: z.string().nullable(),
      contributed: z.boolean(),
    }),
    fusion: z.object({
      version: z.string(),
      reason: z.string().optional(),
      disagreement: z.boolean().optional(),
    }),
    assessment_basis: assessmentBasisSchema.optional(),
  }),
  limitations: z.array(z.string()),
  completed_at: z.iso.datetime({ offset: true }),
})
export const urlAssessmentSchema = z.object({
  risk_level: z.enum(['LOW', 'CAUTION', 'ELEVATED', 'HIGH', 'INSUFFICIENT_EVIDENCE']),
  risk_score: z.null(),
  confidence_score: z.number().min(0).max(1).nullable(),
  confidence_level: z.enum(['LOW', 'MEDIUM', 'HIGH']),
  summary: z.string(),
  evidence: z.array(
    structuredEvidenceSchema.extend({
      source: z.enum(['DETERMINISTIC_RULE', 'REPUTATION']),
    }),
  ),
  recommended_actions: z.array(z.string()),
  components: z.object({
    url_model: z.object({
      status: z.enum(['COMPLETED', 'UNAVAILABLE']),
      version: z.string().nullable(),
      class_estimate: z.enum(['LEGITIMATE', 'PHISHING']).nullable(),
      confidence: z.number().min(0).max(1).nullable(),
    }),
    url_rules: z.object({
      status: z.literal('COMPLETED'),
      version: z.string(),
      indicator_count: z.number().int().nonnegative(),
    }),
    reputation: z.object({
      status: z.enum(['DISABLED', 'UNAVAILABLE', 'COMPLETED', 'ERROR', 'TIMEOUT', 'INVALID']),
      provider: z.string().nullable(),
      version: z.string().nullable(),
      verdict: z.enum(['UNKNOWN', 'NO_KNOWN_MATCH', 'MALICIOUS']),
    }),
    fusion: z.object({ version: z.string() }),
    url_structure: z.object({
      parser_version: z.string(),
      hostname: z.string(),
      registrable_domain: z.string().nullable(),
      scheme: z.enum(['http', 'https']),
      credentials_removed: z.boolean(),
      fragment_excluded: z.boolean(),
    }),
    assessment_basis: assessmentBasisSchema.optional(),
  }),
  limitations: z.array(z.string()),
  completed_at: z.iso.datetime({ offset: true }),
})
export const phoneAssessmentSchema = z.object({
  risk_level: z.enum(['LOW', 'CAUTION', 'ELEVATED', 'HIGH', 'INSUFFICIENT_EVIDENCE']),
  risk_score: z.null(),
  confidence_score: z.null(),
  confidence_level: z.literal('LOW'),
  summary: z.string(),
  evidence: z.array(structuredEvidenceSchema.extend({ source: z.literal('NUMBERING_METADATA') })),
  recommended_actions: z.array(z.string()),
  components: z.object({
    phone_metadata: z.object({
      engine_version: z.string(),
      parser_version: z.string(),
      library: z.literal('python-phonenumbers'),
      library_version: z.string(),
      normalized_e164: z.string().regex(/^\+[1-9]\d{6,14}$/),
      international_format: z.string(),
      country_calling_code: z.number().int().positive(),
      region_code: z.string().nullable(),
      possible: z.boolean(),
      valid: z.boolean(),
      number_type: z.enum([
        'MOBILE',
        'FIXED_LINE',
        'FIXED_LINE_OR_MOBILE',
        'TOLL_FREE',
        'PREMIUM_RATE',
        'SHARED_COST',
        'VOIP',
        'PERSONAL_NUMBER',
        'PAGER',
        'UAN',
        'VOICEMAIL',
        'UNKNOWN',
      ]),
    }),
    phone_rules: z.object({
      version: z.string(),
      high_cost_indicator: z.boolean(),
    }),
    fusion: z.object({ version: z.string() }),
  }),
  limitations: z.array(z.string()),
  completed_at: z.iso.datetime({ offset: true }),
})
// QR can contain a routed engine's component fields as well as its own provenance. catchall
// preserves these fields for rendering without confusing QR with direct Message/URL/Phone
// output.
export const qrAssessmentSchema = z.object({
  risk_level: z.enum(['LOW', 'CAUTION', 'ELEVATED', 'HIGH', 'INSUFFICIENT_EVIDENCE']),
  risk_score: z.number().min(0).max(1).nullable(),
  confidence_score: z.number().min(0).max(1).nullable(),
  confidence_level: z.enum(['LOW', 'MEDIUM', 'HIGH']),
  summary: z.string(),
  evidence: z.array(
    z.union([
      structuredEvidenceSchema.extend({ source: z.string() }),
      evidenceSchema.extend({ source: z.string() }),
    ]),
  ),
  recommended_actions: z.array(z.string()),
  components: z
    .object({
      qr: z.object({
        engine_version: z.string(),
        source: z.enum(['UPLOAD', 'CAMERA']).default('UPLOAD'),
        decoder_library: z.enum(['zxing-cpp', 'BarcodeDetector', 'zxing-wasm']),
        decoder_version: z.string(),
        classifier_version: z.string(),
        fusion_version: z.string(),
        payload_type: z.enum([
          'URL',
          'PHONE',
          'TEXT',
          'EMAIL',
          'SMS',
          'WIFI',
          'GEO',
          'PAYMENT',
          'OTHER',
        ]),
        routed_engine: z.enum(['MESSAGE', 'URL', 'PHONE']).nullable(),
        payload_bytes: z.number().int().positive(),
        image_format: z.enum(['PNG', 'JPEG', 'WEBP']).nullable(),
        image_width: z.number().int().positive().nullable(),
        image_height: z.number().int().positive().nullable(),
        file_sha256: z
          .string()
          .regex(/^[0-9a-f]{64}$/)
          .nullable(),
        original_image_retained: z.literal(false),
      }),
      payment: z.record(z.string(), z.unknown()).optional(),
    })
    .catchall(z.unknown()),
  limitations: z.array(z.string()),
  completed_at: z.iso.datetime({ offset: true }),
})
export type URLAssessment = z.infer<typeof urlAssessmentSchema>
export type PhoneAssessment = z.infer<typeof phoneAssessmentSchema>
export type QRAssessment = z.infer<typeof qrAssessmentSchema>
export type Assessment = MessageAssessment | URLAssessment | PhoneAssessment | QRAssessment
export const analysisDetailSchema = z.object({
  ...analysisFields,
  content: z.string(),
  assessment: z
    .union([
      qrAssessmentSchema,
      messageAssessmentSchema,
      urlAssessmentSchema,
      phoneAssessmentSchema,
    ])
    .nullable()
    .default(null),
  failure_code: z.string().nullable().default(null),
  // Owner's private opinion of the result (API 0007); absent on older API versions.
  user_feedback: z.enum(['RIGHT', 'TOO_HIGH', 'TOO_LOW', 'UNSURE']).nullable().default(null),
})
export const analysisSummarySchema = z.object({
  ...analysisFields,
  preview: z.string().max(160),
  risk_level: z
    .enum(['LOW', 'CAUTION', 'ELEVATED', 'HIGH', 'INSUFFICIENT_EVIDENCE'])
    .nullable()
    .default(null),
  payload_type: z.string().nullable().default(null),
})
export const analysisListSchema = z.object({
  items: z.array(analysisSummarySchema).max(100),
  total: z.number().int().nonnegative(),
  page: z.number().int().positive(),
  page_size: z.number().int().min(1).max(100),
})
export type AnalysisSummary = z.infer<typeof analysisSummarySchema>
export type MessageAssessment = z.infer<typeof messageAssessmentSchema>
export type SubmissionInput = {
  input_type: 'MESSAGE' | 'URL' | 'PHONE'
  content: string
  external_review?: boolean
}
export type QRSubmissionInput =
  | { input_type: 'QR'; file: File }
  | { input_type: 'QR'; payload: string; decoder: 'BarcodeDetector' | 'zxing-wasm' }
export type SubmissionRequest = SubmissionInput | QRSubmissionInput
export const userSchema = z.object({
  id: z.uuid(),
  full_name: z.string().nullable(),
  username: z.string().nullable(),
  email: z.email(),
  created_at: z.iso.datetime({ offset: true }),
})
export const authResponseSchema = z.object({ user: userSchema, csrf_token: z.string().min(32) })
export type User = z.infer<typeof userSchema>
export type RiskLevel = NonNullable<AnalysisSummary['risk_level']>
export type HistoryFilters = {
  query: string
  input_type: AnalysisSummary['input_type'] | null
  risk_level: RiskLevel | null
  sort: 'newest' | 'oldest' | 'risk'
}
export const dashboardSchema = z.discriminatedUnion('status', [
  z.object({
    status: z.literal('not_configured'),
    total_analyses: z.null(),
    flagged_analyses: z.null(),
    last_analysis_at: z.null(),
    recent_analyses: z.array(z.never()).length(0),
  }),
  z.object({
    status: z.literal('ready'),
    total_analyses: z.number().int().nonnegative(),
    flagged_analyses: z.number().int().nonnegative().nullable(),
    last_analysis_at: z.iso.datetime({ offset: true }).nullable(),
    recent_analyses: z.array(analysisSummarySchema).max(5),
    type_counts: z
      .object({
        MESSAGE: z.number().int().nonnegative(),
        URL: z.number().int().nonnegative(),
        PHONE: z.number().int().nonnegative(),
        QR: z.number().int().nonnegative(),
      })
      .nullable()
      .default(null),
    risk_counts: z
      .object({
        LOW: z.number().int().nonnegative(),
        CAUTION: z.number().int().nonnegative(),
        ELEVATED: z.number().int().nonnegative(),
        HIGH: z.number().int().nonnegative(),
        INSUFFICIENT_EVIDENCE: z.number().int().nonnegative(),
      })
      .nullable()
      .default(null),
    unassessed_analyses: z.number().int().nonnegative().nullable().default(null),
  }),
])
export const capabilitiesSchema = z.object({
  // Older/offline previews never acquire a capability just because the UI exists.
  submission_available: z.boolean().default(false),
  submission_inputs: z.array(z.enum(['MESSAGE', 'URL', 'PHONE', 'QR'])).default([]),
  analysis_available: z.boolean(),
  supported_inputs: z.array(z.enum(['MESSAGE', 'URL', 'PHONE', 'QR'])),
  reason: z.string(),
  // An operator-configured external reviewer still needs per-message consent.
  external_review_available: z.boolean().default(false),
  external_review_provider: z.string().nullable().default(null),
})

// GET helper: return a Promise of schema-validated data, forwarding an optional cancellation
// signal to requestApi.
export async function getApi<T>(
  path: string,
  schema: z.ZodType<T>,
  signal?: AbortSignal,
): Promise<T> {
  return requestApi(path, schema, { signal })
}

// Choose the shared text, image-upload or decoded-camera endpoint from the discriminated input.
// FormData lets the browser generate the multipart boundary; camera requests contain text only.
export async function postSubmission(input: SubmissionRequest) {
  if (input.input_type === 'QR') {
    if ('payload' in input)
      return requestApi('/analyses/qr/payload', analysisDetailSchema, {
        method: 'POST',
        body: { payload: input.payload, decoder: input.decoder },
      })
    const body = new FormData()
    body.append('file', input.file, input.file.name)
    return requestApi('/analyses/qr', analysisDetailSchema, { method: 'POST', body })
  }
  return requestApi('/analyses', analysisDetailSchema, { method: 'POST', body: input })
}

let csrfToken: string | null = null
let sessionRevision = 0

// Replace/clear the in-memory synchronizer token and advance the revision so late 401s from an
// earlier session cannot clear a newer identity.
export function setCsrfToken(value: string | null) {
  sessionRevision++
  csrfToken = value
}

// Hosted API wake-up handling. The free Render instance sleeps when idle and can take about a
// minute to start, so the first reads time out or receive a gateway error from the Vercel
// rewrite. Only those transport-level failures are retried; an application answer such as 503
// readiness, 401 or validation stays explicit and is never retried here.
export const SERVICE_TIMEOUT = 'SERVICE_TIMEOUT'
export const SERVICE_UNREACHABLE = 'SERVICE_UNREACHABLE'

const wakeRetry = { attempts: 6, baseDelayMs: 2_000, maxDelayMs: 10_000 }

// Override the wake-up policy (tests disable it so offline states appear immediately).
export function configureWakeRetry(policy: Partial<typeof wakeRetry>) {
  Object.assign(wakeRetry, policy)
}

// True for failures that look like a sleeping or still-starting host rather than an answer.
export function isWakingServiceError(error: unknown) {
  return (
    error instanceof ApiError &&
    (error.code === SERVICE_TIMEOUT ||
      error.code === SERVICE_UNREACHABLE ||
      error.status === 502 ||
      error.status === 504)
  )
}

// TanStack Query retry predicate for idempotent reads during a cold start.
export function shouldRetryWhileWaking(failureCount: number, error: unknown) {
  return failureCount < wakeRetry.attempts && isWakingServiceError(error)
}

// Exponential delay between wake-up attempts, capped so recovery is noticed promptly.
export function wakeRetryDelay(attempt: number) {
  return Math.min(wakeRetry.baseDelayMs * 2 ** attempt, wakeRetry.maxDelayMs)
}

// Repeat an idempotent read while the host is waking. onRetry lets the UI explain the wait.
export async function retryWhileWaking<T>(
  read: () => Promise<T>,
  onRetry?: (attempt: number) => void,
): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await read()
    } catch (error) {
      if (!shouldRetryWhileWaking(attempt, error)) throw error
      onRetry?.(attempt + 1)
      await new Promise((resolve) => setTimeout(resolve, wakeRetryDelay(attempt)))
    }
  }
}

type RequestOptions = {
  signal?: AbortSignal
  handlesSessionExpiry?: boolean
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  timeoutMs?: number
}

const apiErrorSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    request_id: z.string().optional(),
  }),
})

// Send one bounded credentialed request and return data only after Zod validation. Combine
// caller cancellation with a timeout, translate HTTP/transport failures, and clean up
// timer/listener resources in finally.
export async function requestApi<T>(
  path: string,
  schema: z.ZodType<T>,
  options: RequestOptions = {},
): Promise<T> {
  // Validate inside the query so a bad deployment setting renders a recoverable view,
  // rather than throwing during module initialization and leaving a blank application.
  const apiBaseUrl = getApiBaseUrl()
  const requestRevision = sessionRevision
  const controller = new AbortController()
  const abort = () => controller.abort()
  if (options.signal?.aborted) controller.abort()
  options.signal?.addEventListener('abort', abort, { once: true })
  const isAnalysisWrite =
    options.method === 'POST' &&
    ['/analyses', '/analyses/qr', '/analyses/qr/payload'].includes(path)
  // Optional contextual review can take up to 30s; allow bounded processing overhead.
  const timeout = setTimeout(
    () => controller.abort(),
    options.timeoutMs ?? (isAnalysisWrite ? 45_000 : 8_000),
  )
  try {
    const method = options.method || 'GET'
    // Do not set multipart Content-Type manually: the browser must include its generated
    // boundary. JSON requests set their own type and non-GET requests attach CSRF when
    // available.
    const formData = options.body instanceof FormData
    const requestBody: BodyInit | undefined =
      options.body === undefined
        ? undefined
        : formData
          ? (options.body as FormData)
          : JSON.stringify(options.body)
    const response = await fetch(`${apiBaseUrl}${path}`, {
      ...(method === 'GET' ? {} : { method }),
      ...(requestBody === undefined ? {} : { body: requestBody }),
      headers: {
        Accept: 'application/json',
        ...(options.body !== undefined && !formData ? { 'Content-Type': 'application/json' } : {}),
        ...(method !== 'GET' && csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
      },
      signal: controller.signal,
      credentials: 'include',
      cache: 'no-store',
    })
    if (!response.ok) {
      const parsed = apiErrorSchema.safeParse(await response.json().catch(() => null))
      const message = parsed.success
        ? parsed.data.error.message
        : response.status === 422
          ? 'Check the highlighted fields and try again.'
          : response.status >= 500
            ? 'The service is temporarily unavailable.'
            : 'The request could not be completed.'
      const error = new ApiError(
        message,
        response.status,
        parsed.success
          ? parsed.data.error.request_id
          : response.headers.get('X-Request-ID') || undefined,
        parsed.success ? parsed.data.error.code : undefined,
        /^\d+$/.test(response.headers.get('Retry-After') ?? '')
          ? Math.min(Number(response.headers.get('Retry-After')), 86_400)
          : undefined,
      )
      // Only an expiry belonging to the current session can trigger sign-out. A wrong login
      // password and a late request from a previous identity must not clear an unrelated
      // current session.
      if (
        response.status === 401 &&
        requestRevision === sessionRevision &&
        !options.handlesSessionExpiry &&
        (!path.startsWith('/auth/') ||
          ['INVALID_SESSION', 'AUTHENTICATION_REQUIRED'].includes(error.code ?? ''))
      ) {
        window.dispatchEvent(new Event('scamguard:unauthorized'))
      }
      throw error
    }
    // A static host may return HTML for an API path, or a backend may return an unexpected
    // shape. Validate before treating it as application data; 204 deliberately bypasses JSON
    // parsing.
    const result = schema.safeParse(response.status === 204 ? undefined : await response.json())
    if (!result.success) throw new ApiError('The service returned an unexpected response.')
    return result.data
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (options.signal?.aborted) throw error
    // Transport codes let read paths recognise a sleeping/waking host. An analysis-write timeout
    // deliberately carries no code because its result may already have been committed.
    if (controller.signal.aborted)
      throw isAnalysisWrite
        ? new ApiError(
            'The analysis response took too long. Check your history before submitting again; the result may already be saved.',
          )
        : new ApiError(
            'The service took too long to respond. Please try again.',
            undefined,
            undefined,
            SERVICE_TIMEOUT,
          )
    if (error instanceof SyntaxError)
      throw new ApiError('The service returned an unexpected response.')
    throw new ApiError(
      'We could not reach the service. Check your connection and try again.',
      undefined,
      undefined,
      SERVICE_UNREACHABLE,
    )
  } finally {
    clearTimeout(timeout)
    options.signal?.removeEventListener('abort', abort)
  }
}

// Submit profile/email/password to signup; return the validated user/CSRF envelope for
// AuthProvider to install.
export async function signup(fullName: string, username: string, email: string, password: string) {
  return requestApi('/auth/signup', authResponseSchema, {
    method: 'POST',
    body: { full_name: fullName, username, email, password },
  })
}

// Submit username-or-email credentials; return the new session's user/CSRF envelope or reject
// with a safe ApiError.
export async function login(identifier: string, password: string) {
  return requestApi('/auth/login', authResponseSchema, {
    method: 'POST',
    body: { identifier, password },
  })
}

// Restore the existing cookie session. AuthProvider handles 401/restoration races itself rather
// than the generic expiry event.
export async function currentUser(signal?: AbortSignal) {
  // The provider guards this restoration response against later identity changes.
  return requestApi('/auth/me', authResponseSchema, { signal, handlesSessionExpiry: true })
}

// Ask the backend to revoke the session and expire its cookie. HTTP 204 has no JSON body;
// rejection remains visible to the caller.
export async function logout() {
  return requestApi('/auth/logout', z.unknown(), { method: 'POST' })
}

// Send password reauthentication in a CSRF-protected DELETE body; the server performs owner
// deletion and cascades.
export async function deleteAccount(password: string) {
  return requestApi('/auth/account', z.unknown(), { method: 'DELETE', body: { password } })
}

// PATCH editable name/username only and validate the returned user. Email changes are not part
// of this contract.
export async function updateProfile(fullName: string, username: string) {
  return requestApi('/auth/profile', z.object({ user: userSchema }), {
    method: 'PATCH',
    body: { full_name: fullName, username },
  })
}

// Request recovery with a generic public response and a longer mail-request timeout. A
// successful request does not reveal account existence or prove inbox delivery.
export async function requestPasswordReset(email: string) {
  return requestApi('/auth/password-reset/request', z.object({ message: z.string() }), {
    method: 'POST',
    body: { email },
    timeoutMs: 15_000,
  })
}

// Submit the one-time token and new password; the backend validates/consumes it and revokes
// existing sessions.
export async function confirmPasswordReset(token: string, password: string) {
  return requestApi('/auth/password-reset/confirm', z.unknown(), {
    method: 'POST',
    body: { token, password },
  })
}

// Delete one UUID through the owner-checked backend endpoint; return no response data on HTTP
// 204.
export type FeedbackVerdict = 'RIGHT' | 'TOO_HIGH' | 'TOO_LOW' | 'UNSURE'

// Save the owner's opinion of a completed result. It never changes the stored assessment.
export async function submitFeedback(id: string, verdict: FeedbackVerdict) {
  return requestApi(`/analyses/${id}/feedback`, analysisDetailSchema, {
    method: 'PUT',
    body: { verdict },
  })
}

export async function deleteAnalysis(id: string) {
  return requestApi(`/analyses/${id}`, z.unknown(), { method: 'DELETE' })
}
