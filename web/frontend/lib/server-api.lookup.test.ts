import { afterEach, describe, expect, it, vi } from 'vitest';

describe('lookupProduct', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  it('treats an API 404 as a missing product', async () => {
    vi.stubEnv('AIFACTORY_SERVER_API_SOURCE', 'api');
    vi.stubEnv('INTERNAL_API_URL', 'http://factory-api.test');
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ detail: 'Product not found' }), { status: 404 })),
    );
    const { lookupProduct } = await import('./server-api');
    await expect(lookupProduct('prod-doesnotexist99')).resolves.toEqual({ kind: 'missing' });
  });

  it('does not treat a backend error as a missing product', async () => {
    vi.stubEnv('AIFACTORY_SERVER_API_SOURCE', 'api');
    vi.stubEnv('INTERNAL_API_URL', 'http://factory-api.test');
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('nope', { status: 503 })),
    );
    const { lookupProduct } = await import('./server-api');
    await expect(lookupProduct('prod-a21a4af8adab')).resolves.toEqual({ kind: 'unavailable' });
  });
});
