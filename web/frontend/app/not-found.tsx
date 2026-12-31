import Link from 'next/link';

export default function NotFound() {
  return (
    <main className="min-h-[60vh] flex items-center justify-center px-4 py-16">
      <div className="max-w-lg text-center">
        <p className="text-xs uppercase tracking-[0.16em] text-indigo-300 mb-3">404</p>
        <h1 className="text-3xl font-semibold text-white mb-3">Page not found</h1>
        <p className="text-gray-400 mb-8">
          That address is not a factory page. The storefront, blog, and product catalogue are still here.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <Link
            href="/"
            className="rounded-xl border border-indigo-400/40 bg-indigo-500/15 px-4 py-2 text-sm text-indigo-100"
          >
            Home
          </Link>
          <Link
            href="/explore"
            className="rounded-xl border border-white/10 bg-white/[0.03] px-4 py-2 text-sm text-gray-200"
          >
            Explore products
          </Link>
          <Link
            href="/blog"
            className="rounded-xl border border-white/10 bg-white/[0.03] px-4 py-2 text-sm text-gray-200"
          >
            Blog
          </Link>
        </div>
      </div>
    </main>
  );
}
