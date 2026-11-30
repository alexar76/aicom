/** Resume an admin tab after login without accepting external or nested redirects. */
export function adminReturnPath(candidate: string | null): string {
  if (!candidate) return '/admin?tab=dashboard';
  // Absolute /admin path only — no scheme, host, or backslash tricks.
  if (!candidate.startsWith('/admin')) return '/admin?tab=dashboard';
  if (candidate !== '/admin' && !candidate.startsWith('/admin?') && !candidate.startsWith('/admin#')) {
    return '/admin?tab=dashboard';
  }
  if (/[\\\u0000-\u001f\u007f]/.test(candidate)) return '/admin?tab=dashboard';
  if (/^[a-zA-Z][a-zA-Z+\-.]*:/.test(candidate)) return '/admin?tab=dashboard';
  return candidate;
}

export function adminLoginPath(returnTo: string): string {
  return `/admin/login?next=${encodeURIComponent(adminReturnPath(returnTo))}`;
}
